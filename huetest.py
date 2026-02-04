import requests
import time

# --- Konfiguration ---
BRIDGE_IP = "10.100.91.2"
API_KEY = "YhRe-LTVSjG1AgXWUKV5dqkXijUWzac0CxN2uhb3"
LIGHT_ID = 1  # Lampe ID, ggf. anpassen

# Basis-URL für die Lampe
url = f"http://{BRIDGE_IP}/api/{API_KEY}/lights/{LIGHT_ID}/state"

# --- Funktionen ---
def licht_einschalten(helligkeit=254):
    payload = {"on": True, "bri": helligkeit}
    r = requests.put(url, json=payload)
    print(f"Einschalten: {r.json()}")

def licht_ausschalten():
    payload = {"on": False}
    r = requests.put(url, json=payload)
    print(f"Ausschalten: {r.json()}")

# --- Test ---
licht_einschalten(helligkeit=100)  # Lampe an mit Helligkeit 200
time.sleep(5)
licht_ausschalten()               # Lampe aus