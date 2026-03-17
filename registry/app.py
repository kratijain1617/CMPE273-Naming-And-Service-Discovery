import time
import threading
from flask import Flask, request, jsonify

app = Flask(__name__)

# In-memory registry: { service_name: [ {id, host, port, last_heartbeat} ] }
registry: dict[str, list[dict]] = {}
lock = threading.Lock()

HEARTBEAT_TIMEOUT = 30  # seconds


def purge_stale():
    """Background thread: remove instances that missed heartbeats."""
    while True:
        time.sleep(10)
        now = time.time()
        with lock:
            for name in list(registry.keys()):
                registry[name] = [
                    inst for inst in registry[name]
                    if now - inst["last_heartbeat"] < HEARTBEAT_TIMEOUT
                ]
                if not registry[name]:
                    del registry[name]


threading.Thread(target=purge_stale, daemon=True).start()


@app.route("/health")
def health():
    return jsonify({"status": "registry-up"})


@app.route("/register", methods=["POST"])
def register():
    data = request.get_json()
    name = data["name"]
    host = data["host"]
    port = int(data["port"])
    instance_id = data.get("id", f"{host}:{port}")

    with lock:
        instances = registry.setdefault(name, [])
        # Update existing or append new
        for inst in instances:
            if inst["id"] == instance_id:
                inst["last_heartbeat"] = time.time()
                return jsonify({"status": "updated", "id": instance_id}), 200
        instances.append({
            "id": instance_id,
            "host": host,
            "port": port,
            "last_heartbeat": time.time(),
        })

    print(f"[REGISTRY] Registered  {name} -> {instance_id}")
    return jsonify({"status": "registered", "id": instance_id}), 201


@app.route("/heartbeat", methods=["POST"])
def heartbeat():
    data = request.get_json()
    name = data["name"]
    instance_id = data["id"]

    with lock:
        for inst in registry.get(name, []):
            if inst["id"] == instance_id:
                inst["last_heartbeat"] = time.time()
                return jsonify({"status": "ok"}), 200

    return jsonify({"error": "not found"}), 404


@app.route("/deregister", methods=["POST"])
def deregister():
    data = request.get_json()
    name = data["name"]
    instance_id = data["id"]

    with lock:
        if name in registry:
            registry[name] = [i for i in registry[name] if i["id"] != instance_id]
            if not registry[name]:
                del registry[name]

    print(f"[REGISTRY] Deregistered {name} -> {instance_id}")
    return jsonify({"status": "deregistered"}), 200


@app.route("/services", methods=["GET"])
def list_services():
    with lock:
        snapshot = {
            name: [
                {"id": i["id"], "host": i["host"], "port": i["port"]}
                for i in instances
            ]
            for name, instances in registry.items()
        }
    return jsonify(snapshot)


@app.route("/services/<name>", methods=["GET"])
def get_service(name):
    with lock:
        instances = registry.get(name, [])
        result = [
            {"id": i["id"], "host": i["host"], "port": i["port"]}
            for i in instances
        ]
    if not result:
        return jsonify({"error": f"No instances for '{name}'"}), 404
    return jsonify(result)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8500)
