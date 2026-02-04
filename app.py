from flask import Flask, render_template, request, redirect, session, jsonify
from functools import wraps
import json
import os
import requests
import time
import logging
from logger_config import setup_logger
import numpy as np


logger = setup_logger("APP")
app = Flask(__name__)
app.secret_key = "supersecretkey"

# Disable Flask/Werkzeug access logs
log = logging.getLogger('werkzeug')
log.setLevel(logging.ERROR)

USERNAME = "smv"
PASSWORD = "smv"
DEVICE_FILE = "devices.json"

# ===============================
# KI & Cooldown
# ===============================
ki_running = True
last_trigger_time = 0
COOLDOWN_SECONDS = 0.1
last_gesture = "None"
fineTuning = False
tuneTime = 0


# ===============================
# Datenstrukturen
# ===============================
devices = []
device_gestures = {}
ip_devices = {}

if os.path.exists(DEVICE_FILE):
    with open(DEVICE_FILE, "r") as f:
        data = json.load(f)
        devices = data.get("devices", [])
        ip_devices = data.get("ip_devices", {})
        device_gestures = data.get("device_gestures", {})

def save_devices():
    """Speichert nur Name, IP und Gesten ohne unnötige Felder"""
    with open(DEVICE_FILE, "w") as f:
        json.dump({
            "devices": devices,
            "ip_devices": {d: {"ip": ip_devices[d]["ip"]} for d in ip_devices},
            "device_gestures": device_gestures
        }, f, indent=4)

# ===============================
# Login
# ===============================
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user" not in session:
            return redirect("/login")
        return f(*args, **kwargs)
    return decorated

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        if request.form.get("username") == USERNAME and request.form.get("password") == PASSWORD:
            session["user"] = USERNAME
            return redirect("/")
        return render_template("login.html", error="Ungültiger Login")
    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    session.pop("user", None)
    return redirect("/login")

# ===============================
# Shelly Steuerung
# ===============================
def control_shelly(device, state="on"):
    ip = ip_devices.get(device, {}).get("ip")
    if not ip:
        logger.warning(f"{device}: Keine IP angegeben, Shelly wird nicht geschaltet")
        return
    url = f"http://{ip}/relay/0?turn={state}"
    try:
        response = requests.post(url, timeout=5)
        if response.status_code == 200:
            logger.info(f"{device} ({ip}) → {state}")
        else:
            logger.warning(f"{device} ({ip}) Antwort: {response.status_code}")
        return response
    except requests.exceptions.RequestException as e:
        logger.error(f"{device} ({ip}) Fehler: {e}")
        return None

# ===============================
# Lichtschaltung anhand von Gesten
# ===============================
def switch_lights(predicted_label, distance, angle):
    global last_trigger_time, fineTuning, tuneTime

    if not ki_running:
        logger.info("KI läuft nicht, nichts zu tun.")
        return

    if fineTuning and time.time() - tuneTime > 10:
        fineTuning = False

    if predicted_label == "Sch":
        fineTuning = True
        tuneTime = time.time()

    if fineTuning == True:
        tuneLight(distance, angle)
        return
    else:
        logger.info(f"Switch Lights: Predicted label = {predicted_label}")

    now = time.time()
    if now - last_trigger_time < COOLDOWN_SECONDS:
        logger.info("Cooldown aktiv, warte...")
        return

    triggered_any = False
    
    for device, gestures in device_gestures.items():
        if not isinstance(gestures, dict):
            gestures = {"on": "", "off": ""}

        # ON prüfen
        if predicted_label == gestures.get("on"):
            control_shelly(device, "on")
            triggered_any = True

        # OFF prüfen
        elif predicted_label == gestures.get("off"):
            control_shelly(device, "off")
            triggered_any = True

    if triggered_any:
        last_trigger_time = now


def tuneLight(distance, angle):
    # --- Konfiguration ---
    BRIDGE_IP = "10.100.91.2"
    API_KEY = "YhRe-LTVSjG1AgXWUKV5dqkXijUWzac0CxN2uhb3"
    LIGHT_ID = 1  # Lampe ID, ggf. anpassen

    # Basis-URL für die Lampe
    url = f"http://{BRIDGE_IP}/api/{API_KEY}/lights/{LIGHT_ID}/state"

    # Handle None values with defaults
    if distance is None:
        distance = 0  # Default distance
    if angle is None:
        angle = 0  # Default angle

    helligkeit = int(distance * 254)
    logger.info(f"Feinabstimmung: Distance={distance}, Helligkeit={helligkeit}")

    if helligkeit < 10:
        payload = {"on": False}
    else:
        payload = {"on": True, "bri": helligkeit}
    r = requests.put(url, json=payload)
    logger.info(f"Feinabstimmung Antwort: {r.status_code}, {r.text}")

def get_hue_lights():
    BRIDGE_IP = "10.100.91.2"
    API_KEY = "YhRe-LTVSjG1AgXWUKV5dqkXijUWzac0CxN2uhb3"
    LIGHT_ID = 1  # Lampe ID, ggf. anpassen
    url = f"http://{BRIDGE_IP}/api/{API_KEY}/lights"
    try:
        r = requests.get(url, timeout=5)
        r.raise_for_status()
        data = r.json()
        lights = []
        for id, light in data.items():
            lights.append({
                "id": id,
                "name": light.get("name", f"Lampe {id}"),
                "on": light["state"]["on"],
                "bri": light["state"]["bri"],
                "hue": light["state"]["hue"],
                "sat": light["state"]["sat"]
            })
        return lights
    except requests.exceptions.RequestException as e:
        logger.error(f"Hue API Fehler: {e}")
        return []


# ===============================
# Routes
# ===============================
@app.route("/")
@login_required
def index():
    return render_template(
        "index.html",
        devices=devices,
        ip_devices=ip_devices,
        device_gestures=device_gestures,
        ki_running=ki_running
    )

@app.route("/start_ki", methods=["POST"])
@login_required
def start_ki():
    global ki_running
    ki_running = True
    return jsonify({"status":"gestartet"})

@app.route("/stop_ki", methods=["POST"])
@login_required
def stop_ki():
    global ki_running
    ki_running = False
    return jsonify({"status":"gestoppt"})

@app.route("/hue_data", methods=["GET"])
@login_required
def hue_data():
    lights = get_hue_lights()
    if not lights:
        return jsonify({"error": "Fehler beim Abrufen der Hue-Daten"}), 500
    return jsonify(lights)

@app.route("/assign_gesture", methods=["POST"])
@login_required
def assign_gesture():
    device = request.form.get("device")
    gesture = request.form.get("gesture")
    action = request.form.get("action")  # "on" oder "off"

    if device not in devices:
        return jsonify({"error":"Device nicht gefunden"}), 400
    if device not in device_gestures or not isinstance(device_gestures[device], dict):
        device_gestures[device] = {"on": "", "off": ""}

    device_gestures[device][action] = gesture
    save_devices()
    return jsonify({"gesture": gesture, "action": action})

@app.route("/add_ip_device", methods=["POST"])
@login_required
def add_ip_device():
    data = request.get_json()
    name = data.get("name")
    ip = data.get("ip","")
    if not name or not ip or name in ip_devices:
        return jsonify({"error":"Name oder IP fehlt bzw. Gerät existiert bereits"}), 400
    ip_devices[name] = {"ip": ip}
    devices.append(name)
    if name not in device_gestures:
        device_gestures[name] = {"on": "", "off": ""}
    save_devices()
    return jsonify({"devices": devices, "ip_devices": ip_devices})

@app.route("/update_ip_device", methods=["POST"])
@login_required
def update_ip_device():
    data = request.get_json()
    old_name = data.get("old_name")
    name = data.get("name")
    ip = data.get("ip","")
    if old_name not in ip_devices:
        return jsonify({"error":"Altes Gerät nicht gefunden"}), 400
    if old_name != name:
        ip_devices[name] = ip_devices.pop(old_name)
        devices[:] = [name if d == old_name else d for d in devices]
        if old_name in device_gestures:
            device_gestures[name] = device_gestures.pop(old_name)
    ip_devices[name].update({"ip": ip})
    if name not in device_gestures:
        device_gestures[name] = {"on": "", "off": ""}
    save_devices()
    return jsonify({"devices": devices, "ip_devices": ip_devices})

@app.route("/remove_device", methods=["POST"])
@login_required
def remove_device():
    device = request.form.get("device")
    if device in devices:
        devices.remove(device)
    ip_devices.pop(device, None)
    device_gestures.pop(device, None)
    save_devices()
    return jsonify({"devices": devices, "ip_devices": ip_devices})

@app.route("/ki_input", methods=["POST"])
def ki_input():
    global last_gesture, fineTuning
    data = request.get_json()
    predicted_label = data.get("label")
    distance = data.get("distance")
    angle = data.get("angle")

    last_gesture = predicted_label
    
    switch_lights(predicted_label, distance, angle)
    return jsonify({"status": "received"})

@app.route("/get_last_gesture", methods=["GET"])
def get_last_gesture():
    return jsonify({"gesture": last_gesture})

# ===============================
# Start Flask
# ===============================
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True, use_reloader=False)