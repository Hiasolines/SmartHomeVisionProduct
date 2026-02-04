import requests
import time
from logger_config import setup_logger

logger = setup_logger(__name__)

# -----------------------------
# Konfiguration
# -----------------------------
OPENHAB_IP = "10.100.91.43"             # IP OpenHAB-Servers
ITEM_NAME = "ShellyLight_Betrieb"       # Item, das das Licht steuert
INTERVAL = 10                            # Sekunden zwischen Schalten
API_TOKEN = "oh.ToggleLight.i994VVCmkKJgzwUanlkAFP1Pi86QpajtliS9OYdETG1vBh1c58DQTnZa0mjXp95MS8KBpYn7Fu5GtYRgbiaQ"  # API-Token von OpenHAB 

BASE_URL = f"http://{OPENHAB_IP}:8080/rest/items/{ITEM_NAME}"

headers = {
    "Authorization": f"Bearer {API_TOKEN}",
    "Content-Type": "text/plain",
    "Accept": "application/json",
    "User-Agent": "PythonRequests"
}

# -----------------------------
# Funktion zum Lichtschalten
# -----------------------------
def switch_light(state):
    try:
        response = requests.post(BASE_URL, data=state.encode('utf-8'), headers=headers)
        if response.status_code == 200:
            logger.info(f"Licht auf {state} geschaltet.")
        else:
            logger.error(f"Fehler beim Schalten: {response.status_code} {response.text}")
    except Exception as e:
        logger.error(f"Fehler bei REST-Aufruf: {e}")

# -----------------------------
# Hauptprogramm: Licht alle 10 Sekunden toggeln
# -----------------------------
def main():
    state = "OFF"
    while True:
        state = "ON" if state == "OFF" else "OFF"
        switch_light(state)
        time.sleep(INTERVAL)

if __name__ == "__main__":
    main()