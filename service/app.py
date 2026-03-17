import os
import signal
import time
import random
import threading
import requests
from flask import Flask, jsonify

app = Flask(__name__)

# Configuration injected via environment variables
SERVICE_NAME = os.environ.get("SERVICE_NAME", "order-service")
SERVICE_HOST = os.environ.get("SERVICE_HOST", "localhost")
SERVICE_PORT = int(os.environ.get("SERVICE_PORT", "5000"))
REGISTRY_URL = os.environ.get("REGISTRY_URL", "http://localhost:8500")
INSTANCE_ID  = f"{SERVICE_HOST}:{SERVICE_PORT}"

SAMPLE_RESTAURANTS = ["Burger Palace", "Pizza Planet", "Sushi World", "Taco Hub", "Pasta House"]
SAMPLE_ITEMS       = ["Cheeseburger", "Margherita Pizza", "Spicy Tuna Roll", "Chicken Tacos", "Fettuccine Alfredo"]
ORDER_STATUSES     = ["Confirmed", "Preparing", "Out for Delivery", "Delivered"]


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
            print(f"[ORDER-SERVICE] Registered as {INSTANCE_ID}: {resp.json()}")
            return
        except Exception as exc:
            print(f"[ORDER-SERVICE] Registry not ready ({exc}), retry {attempt+1}/10 …")
            time.sleep(3)
    print("[ORDER-SERVICE] Could not reach registry — running unregistered.")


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
        print(f"[ORDER-SERVICE] Deregistered {INSTANCE_ID}")
    except Exception:
        pass


def handle_shutdown(sig, frame):
    deregister()
    raise SystemExit(0)


signal.signal(signal.SIGTERM, handle_shutdown)
signal.signal(signal.SIGINT,  handle_shutdown)


@app.route("/health")
def health():
    return jsonify({"status": "up", "instance": INSTANCE_ID, "service": SERVICE_NAME})


@app.route("/order")
def place_order():
    """Simulate placing a new food order."""
    restaurant = random.choice(SAMPLE_RESTAURANTS)
    item       = random.choice(SAMPLE_ITEMS)
    order_id   = f"ORD-{random.randint(10000, 99999)}"
    return jsonify({
        "order_id":    order_id,
        "restaurant":  restaurant,
        "item":        item,
        "status":      "Confirmed",
        "instance_id": INSTANCE_ID,
        "service":     SERVICE_NAME,
        "timestamp":   time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    })


@app.route("/status")
def order_status():
    """Simulate checking an existing order's delivery status."""
    order_id = f"ORD-{random.randint(10000, 99999)}"
    status   = random.choice(ORDER_STATUSES)
    eta_mins = random.randint(5, 45)
    return jsonify({
        "order_id":    order_id,
        "status":      status,
        "eta_minutes": eta_mins if status != "Delivered" else 0,
        "driver":      f"Driver-{random.randint(1, 50)}",
        "instance_id": INSTANCE_ID,
        "service":     SERVICE_NAME,
        "timestamp":   time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    })


if __name__ == "__main__":
    register()
    threading.Thread(target=send_heartbeats, daemon=True).start()
    app.run(host="0.0.0.0", port=SERVICE_PORT)
