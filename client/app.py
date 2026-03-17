import os
import random
import time
import requests
from flask import Flask, jsonify, request

app = Flask(__name__)

REGISTRY_URL  = os.environ.get("REGISTRY_URL", "http://localhost:8500")
SERVICE_NAME  = os.environ.get("TARGET_SERVICE", "hello-service")

call_log: list[dict] = []   # lightweight in-memory log for demo UI


def discover(service_name: str) -> list[dict]:
    """Fetch live instances from the registry."""
    resp = requests.get(f"{REGISTRY_URL}/services/{service_name}", timeout=3)
    resp.raise_for_status()
    return resp.json()


def pick_random(instances: list[dict]) -> dict:
    return random.choice(instances)


@app.route("/health")
def health():
    return jsonify({"status": "client-up"})


@app.route("/call")
def call_service():
    endpoint = request.args.get("endpoint", "hello")
    service  = request.args.get("service", SERVICE_NAME)

    try:
        instances = discover(service)
    except Exception as exc:
        return jsonify({"error": f"Discovery failed: {exc}"}), 503

    if not instances:
        return jsonify({"error": "No instances available"}), 503

    instance = pick_random(instances)
    url = f"http://{instance['host']}:{instance['port']}/{endpoint}"

    try:
        svc_resp = requests.get(url, timeout=5)
        result = svc_resp.json()
    except Exception as exc:
        return jsonify({"error": f"Service call failed: {exc}", "tried": url}), 502

    entry = {
        "timestamp":   time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "service":     service,
        "instance":    instance["id"],
        "url":         url,
        "status_code": svc_resp.status_code,
        "response":    result,
    }
    call_log.append(entry)
    if len(call_log) > 100:
        call_log.pop(0)

    return jsonify(entry)


@app.route("/call-many")
def call_many():
    """Call the service N times to demonstrate load is spread across instances."""
    n        = int(request.args.get("n", 6))
    endpoint = request.args.get("endpoint", "hello")
    service  = request.args.get("service", SERVICE_NAME)
    results  = []

    for _ in range(n):
        try:
            instances = discover(service)
            instance  = pick_random(instances)
            url       = f"http://{instance['host']}:{instance['port']}/{endpoint}"
            svc_resp  = requests.get(url, timeout=5)
            results.append({
                "instance": instance["id"],
                "response": svc_resp.json(),
            })
        except Exception as exc:
            results.append({"error": str(exc)})

    return jsonify({
        "total_calls": n,
        "results": results,
        "instance_distribution": {
            r["instance"]: sum(1 for x in results if x.get("instance") == r["instance"])
            for r in results if "instance" in r
        },
    })


@app.route("/registry")
def show_registry():
    """Proxy — show everything currently in the registry."""
    try:
        resp = requests.get(f"{REGISTRY_URL}/services", timeout=3)
        return jsonify(resp.json())
    except Exception as exc:
        return jsonify({"error": str(exc)}), 503


@app.route("/log")
def show_log():
    return jsonify(call_log[-20:])


@app.route("/")
def dashboard():
    html = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Service Discovery Demo</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: 'Segoe UI', sans-serif; background: #0f172a; color: #e2e8f0; min-height: 100vh; }
  header { background: linear-gradient(135deg,#1e3a5f,#0ea5e9); padding: 24px 32px; }
  header h1 { font-size: 1.8rem; font-weight: 700; }
  header p { opacity: .75; margin-top: 4px; }
  .container { max-width: 960px; margin: 32px auto; padding: 0 16px; }
  .card { background: #1e293b; border-radius: 12px; padding: 24px; margin-bottom: 24px; border: 1px solid #334155; }
  .card h2 { font-size: 1rem; font-weight: 600; text-transform: uppercase; letter-spacing: .08em; color: #94a3b8; margin-bottom: 16px; }
  .btn-row { display: flex; flex-wrap: wrap; gap: 10px; }
  button { padding: 10px 20px; border-radius: 8px; border: none; font-size: .9rem; cursor: pointer; font-weight: 600; transition: opacity .15s; }
  button:hover { opacity: .85; }
  .btn-primary  { background: #0ea5e9; color: #fff; }
  .btn-success  { background: #22c55e; color: #fff; }
  .btn-warning  { background: #f59e0b; color: #fff; }
  .btn-danger   { background: #ef4444; color: #fff; }
  pre { background: #0f172a; border-radius: 8px; padding: 16px; font-size: .82rem; overflow-x: auto; white-space: pre-wrap; border: 1px solid #334155; margin-top: 16px; max-height: 380px; overflow-y: auto; }
  .badge { display:inline-block; padding:2px 8px; border-radius:999px; font-size:.75rem; font-weight:600; }
  .badge-blue   { background:#0ea5e920; color:#38bdf8; }
  .badge-green  { background:#22c55e20; color:#4ade80; }
  #status-bar   { position:fixed; bottom:16px; right:16px; background:#1e293b; border:1px solid #334155;
                  border-radius:8px; padding:10px 16px; font-size:.82rem; color:#94a3b8; min-width:200px; text-align:center; }
</style>
</head>
<body>
<header>
  <h1>&#127760; Service Discovery Demo</h1>
  <p>Client &rarr; Registry &rarr; Random Instance</p>
</header>
<div class="container">

  <div class="card">
    <h2>Registry</h2>
    <div class="btn-row">
      <button class="btn-primary"  onclick="fetchJSON('/registry','#out-registry')">List All Services</button>
    </div>
    <pre id="out-registry">Click button to fetch…</pre>
  </div>

  <div class="card">
    <h2>Single Discovery Call</h2>
    <div class="btn-row">
      <button class="btn-success" onclick="fetchJSON('/call?endpoint=hello','#out-single')">GET /hello</button>
      <button class="btn-success" onclick="fetchJSON('/call?endpoint=data','#out-single')">GET /data</button>
      <button class="btn-success" onclick="fetchJSON('/call?endpoint=health','#out-single')">GET /health</button>
    </div>
    <pre id="out-single">Click a button — a random instance will be chosen…</pre>
  </div>

  <div class="card">
    <h2>Load Distribution (6 calls)</h2>
    <div class="btn-row">
      <button class="btn-warning" onclick="fetchJSON('/call-many?n=6&endpoint=hello','#out-many')">Run 6 Calls</button>
      <button class="btn-warning" onclick="fetchJSON('/call-many?n=12&endpoint=hello','#out-many')">Run 12 Calls</button>
    </div>
    <pre id="out-many">Click to see how calls spread across instances…</pre>
  </div>

  <div class="card">
    <h2>Recent Call Log</h2>
    <div class="btn-row">
      <button class="btn-danger" onclick="fetchJSON('/log','#out-log')">Refresh Log</button>
    </div>
    <pre id="out-log">Click to load log…</pre>
  </div>

</div>

<div id="status-bar">Ready</div>

<script>
async function fetchJSON(url, targetSel) {
  const el = document.querySelector(targetSel);
  const sb = document.querySelector('#status-bar');
  el.textContent = 'Loading…';
  sb.textContent = 'Calling ' + url + ' …';
  try {
    const r = await fetch(url);
    const j = await r.json();
    el.textContent = JSON.stringify(j, null, 2);
    sb.textContent = r.ok ? '✓ ' + r.status + ' OK' : '✗ ' + r.status;
  } catch(e) {
    el.textContent = 'Error: ' + e;
    sb.textContent = '✗ Network error';
  }
}
</script>
</body>
</html>"""
    return html


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
