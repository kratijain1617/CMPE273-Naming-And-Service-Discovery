import os
import signal
import time
import threading
import requests
from flask import Flask, jsonify

app = Flask(__name__)

# Configuration injected via environment variables
SERVICE_NAME = os.environ.get("SERVICE_NAME", "hello-service")
SERVICE_HOST = os.environ.get("SERVICE_HOST", "localhost")
SERVICE_PORT = int(os.environ.get("SERVICE_PORT", "5000"))
REGISTRY_URL = os.environ.get("REGISTRY_URL", "http://localhost:8500")
INSTANCE_ID  = f"{SERVICE_HOST}:{SERVICE_PORT}"


def register():
    payload = {
        "name": SERVICE_NAME,
        "host": SERVICE_HOST,
        "port": SERVICE_PORT,
        "id":   INSTANCE_ID,
    }
    for attempt in range(10):
        try:
            resp = requests.post(f"{REGISTRY_URL}/register", json=payload, timeout=3)
            print(f"[SERVICE] Registered as {INSTANCE_ID}: {resp.json()}")
            return
        except Exception as exc:
            print(f"[SERVICE] Registry not ready ({exc}), retry {attempt+1}/10 …")
            time.sleep(3)
    print("[SERVICE] Could not reach registry — running unregistered.")


def send_heartbeats():
    payload = {"name": SERVICE_NAME, "id": INSTANCE_ID}
    while True:
        time.sleep(10)
        try:
            requests.post(f"{REGISTRY_URL}/heartbeat", json=payload, timeout=3)
        except Exception:
            pass


def deregister():
    try:
        requests.post(
            f"{REGISTRY_URL}/deregister",
            json={"name": SERVICE_NAME, "id": INSTANCE_ID},
            timeout=3,
        )
        print(f"[SERVICE] Deregistered {INSTANCE_ID}")
    except Exception:
        pass


def handle_shutdown(sig, frame):
    deregister()
    raise SystemExit(0)


signal.signal(signal.SIGTERM, handle_shutdown)
signal.signal(signal.SIGINT,  handle_shutdown)


@app.route("/health")
def health():
    return jsonify({"status": "up", "instance": INSTANCE_ID})


@app.route("/hello")
def hello():
    return jsonify({
        "message": f"Hello from {SERVICE_NAME}!",
        "instance_id": INSTANCE_ID,
        "host": SERVICE_HOST,
        "port": SERVICE_PORT,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    })


@app.route("/data")
def data():
    import random
    return jsonify({
        "instance_id": INSTANCE_ID,
        "random_value": random.randint(1, 1000),
        "service": SERVICE_NAME,
    })


if __name__ == "__main__":
    register()
    threading.Thread(target=send_heartbeats, daemon=True).start()
    app.run(host="0.0.0.0", port=SERVICE_PORT)
