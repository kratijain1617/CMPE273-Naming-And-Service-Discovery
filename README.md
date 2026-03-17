# Microservice with Service Discovery

CMPE-273 – Assignment: Service Mesh Discovery

---

## Demo Video

▶ **[Watch the full demo on Google Drive](https://drive.google.com/file/d/1tUstjD2C-UkX1DDB6avWbV-T_qhvShdb/view?usp=sharing)**

---

## Deliverables

> **Highlighted deliverables for this assignment:**
>
> - ✅ **Custom Service Registry** – Flask-based registry with `POST /register`, `GET /services/<name>`, and `DELETE /deregister` endpoints
> - ✅ **Self-Registration** – Each `order-service` instance registers itself on startup and sends periodic heartbeats every 10 s
> - ✅ **Stale Instance Purge** – Background thread in registry removes instances silent for > 30 s (auto failover)
> - ✅ **Client-Side Discovery** – API Gateway queries the registry for live instances and picks one at random (`random.choice`)
> - ✅ **Load Distribution** – `/call-many` endpoint demonstrates traffic spread across multiple instances
> - ✅ **Dockerized Deployment** – All services orchestrated with `docker-compose` on a shared `food-delivery-mesh` network
> - ✅ **Interactive Dashboard** – Browser UI at `localhost:8080` to visualize registry state and call routing in real time
> - ✅ **Architecture Diagram** – Visual overview of the full service discovery flow (see below)

---

## Architecture

![Service Discovery Architecture](assets/architecture-diagram.png)

```
Browser
  │  HTTP :8080
  ▼
┌─────────────┐       ① discover        ┌──────────────────────┐
│   CLIENT    │ ─────────────────────►  │   SERVICE REGISTRY   │
│  Flask App  │ ◄─────────────────────  │   (Custom Flask)     │
│  Dashboard  │       ② instances       │   :8500              │
└─────────────┘                         └──────────┬───────────┘
       │                                           ▲ register / heartbeat
       │  ③ random call                            │
       ├─────────────────────────────► ┌───────────┴──────────┐
       │                               │   SERVICE — 1        │
       │                               │   hello-service      │
       │                               │   :5001              │
       └─────────────────────────────► └──────────────────────┘
             (alternate pick)          ┌──────────────────────┐
                                       │   SERVICE — 2        │
                                       │   hello-service      │
                                       │   :5002              │
                                       └──────────────────────┘
```

See `architecture.html` for the interactive SVG diagram.

---

## Components

| Component | Port | Description |
|-----------|------|-------------|
| `registry` | 8500 | Custom service registry – register, heartbeat, discover |
| `service-1` | 5001 | hello-service instance 1 |
| `service-2` | 5002 | hello-service instance 2 |
| `client`   | 8080 | Discovery client + browser dashboard |

---

## Quick Start

### Prerequisites
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) installed and running.

### Run everything

```bash
# From the project root
docker compose up --build
```

Wait ~20 seconds for all services to start and register.

### Open the dashboard

```
http://localhost:8080
```

---

## API Reference

### Registry (`localhost:8500`)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Registry health |
| POST | `/register` | Register a service instance |
| POST | `/heartbeat` | Renew a registration |
| POST | `/deregister` | Remove an instance |
| GET | `/services` | List all registered services |
| GET | `/services/<name>` | List instances of a specific service |

### Service Instance (`localhost:5001` or `5002`)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Instance health |
| GET | `/hello` | Greeting with instance info |
| GET | `/data` | Random data from this instance |

### Client (`localhost:8080`)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Dashboard UI |
| GET | `/call?endpoint=hello` | Discover + call a random instance |
| GET | `/call-many?n=6` | 6 sequential calls to show distribution |
| GET | `/registry` | Proxy – show registry contents |
| GET | `/log` | Recent call log |

---

## How Discovery Works

1. **Registration** – Each service instance calls `POST /register` on startup with its `{name, host, port}`.
2. **Heartbeat** – Every 10 seconds each instance posts a heartbeat. The registry marks the `last_heartbeat` timestamp.
3. **Stale Purge** – A background thread in the registry removes instances not seen for 30 seconds.
4. **Discovery** – The client calls `GET /services/hello-service`, receives the list of live instances, and picks one at random (`random.choice`).
5. **Service Call** – The client forwards the HTTP request to the chosen instance and returns the response.

---

## Service Mesh Extension (Istio / Linkerd)

The notes below describe how this demo maps to a production service mesh:

```
App Container
   │
   └─► Sidecar Proxy (Envoy / Linkerd-proxy)
            │
            └─► Service Mesh Control Plane (Istiod / Linkerd Control Plane)
                      │
                      ├─ Traffic routing (VirtualService / TrafficPolicy)
                      ├─ Observability   (Prometheus, Jaeger, Kiali)
                      └─ Security        (mTLS between all services)
```

| Feature | This Demo | Istio/Linkerd |
|---------|-----------|---------------|
| Service registry | Custom Flask app | Built into control plane (xDS) |
| Discovery | REST API call | Transparent via sidecar proxy |
| Load balancing | `random.choice()` | Round-robin / least-conn / weighted |
| Observability | Call log JSON | Distributed traces, metrics dashboards |
| Security | None (HTTP) | Automatic mTLS |

---

## Project Structure

```
service-discovery/
├── docker-compose.yml
├── architecture.html       ← open in browser for SVG diagram
├── README.md
├── registry/
│   ├── app.py
│   ├── requirements.txt
│   └── Dockerfile
├── service/
│   ├── app.py
│   ├── requirements.txt
│   └── Dockerfile
└── client/
    ├── app.py
    ├── requirements.txt
    └── Dockerfile
```

---

## Demo Video Steps

▶ **[Full demo recording](https://drive.google.com/file/d/1tUstjD2C-UkX1DDB6avWbV-T_qhvShdb/view?usp=sharing)**

1. `docker compose up --build` – watch all 4 containers start.
2. Open `http://localhost:8500/services` – show both instances registered.
3. Open `http://localhost:8080` – dashboard.
4. Click **List All Services** – confirm registry shows `service-1` and `service-2`.
5. Click **GET /hello** several times – notice `instance_id` alternates between instances.
6. Click **Run 6 Calls** – see `instance_distribution` showing roughly 3+3 split.
7. Stop one service: `docker stop service-1` – wait 30s for heartbeat timeout.
8. Click again – all calls now route exclusively to `service-2` (auto failover).
9. Restart: `docker start service-1` – it re-registers automatically.
