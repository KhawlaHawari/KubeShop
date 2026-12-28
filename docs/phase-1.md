# Phase 1: the shop

## What was done

A small shop made of four Python services, a page to use it, automatic tests and a load generator. It runs in Docker containers, without Kubernetes for now.

```text
customer -> frontend -> catalog
                     -> orders -> payment
```

When a customer buys a product, `frontend` asks `catalog` for the price and sends the order to `orders`, which asks `payment` to charge it.

## Why it was done this way

| Choice | Reason |
|---|---|
| Four small services | A failure in `payment` also affects `orders` and `frontend`. The project needs this to study related alerts. |
| JSON logs | Programs, including the future AI agent, can read them reliably. |
| One request ID across all services | All log lines of one customer request can be found together. |
| Time limits on calls (5 s to `payment`, 7 s to `orders`) | A slow service must not block its callers forever. The outer limit is longer, so `orders` can report the problem first. |
| `/health` does not check other services | Otherwise, one failure would make healthy services look broken, and Kubernetes would restart them for nothing. |
| Data in memory, no database | Less RAM and fewer parts to explain. The cost is that orders are lost on restart. |
| Only the latest 1000 orders are kept | An endless list would look like a memory leak and disturb phase 4. |
| Docker Compose | Tests the containers together before Kubernetes is added. |

## What each file does

| File | Role |
|---|---|
| `services/common.py` | Shared code: JSON logs, `/health`, and calls to other services with clear errors |
| `services/catalog/main.py` | Lists five products and their prices |
| `services/orders/main.py` | Creates an order, calls `payment`, and records `paid` or `payment_failed` |
| `services/payment/main.py` | Simulates a payment that takes 20 to 80 ms |
| `services/frontend/main.py` | Receives customer requests and calls `catalog` and `orders` |
| `services/frontend/index.html` | The shop page |
| `services/*/Dockerfile` | Builds the image of each service, which runs as a normal user, not root |
| `services/requirements.txt` | Libraries used by the services |
| `services/.dockerignore` | Keeps Python cache files out of the images |
| `docker-compose.yml` | Starts the four containers, each limited to 128 MB of RAM |
| `load/generate.py` | Sends simulated traffic: 80 % viewing products, 20 % buying |
| `tests/test_services.py` | Tests each service alone, replacing the others with fakes |
| `tests/test_load.py` | Tests the load generator |
| `pytest.ini`, `requirements-dev.txt` | Test settings and libraries |
| `.gitignore`, `.gitattributes` | Keep secrets out of git, and force Linux line endings |

## How to check it

Run these from the project folder, after the installation in the README (PowerShell):

```powershell
# 1. Automatic tests
.\.venv\Scripts\python -m pytest

# 2. Start the shop, then open http://127.0.0.1:8080 and click Buy
docker compose up -d --build

# 3. Send traffic for 30 seconds
.\.venv\Scripts\python load\generate.py --rps 10 --duration 30

# 4. Read the logs
docker compose logs orders

# 5. Stop payment and try to buy: the order fails, but products still load
docker compose stop payment
docker compose start payment

# 6. Remove the containers
docker compose down
```

## What was measured

One run on 28 December 2026, on the development computer (Intel i5-1235U, 16 GB RAM). These numbers show that the shop works. They are not a performance benchmark.

| Check | Result |
|---|---|
| Automatic tests | 20 passed |
| Traffic: 10 requests/s for 30 s | 300 requests, 0 errors |
| Viewing products | p50 8 ms, p95 14 ms |
| Buying | p50 67 ms, p95 102 ms |
| Memory per service, just after the traffic | 35 to 39 MB |
| `payment` frozen | Order fails with error 502 after 5.0 s |
| `payment` stopped | Order fails with error 502 after 4.0 s; products and frontend health still work |
| `payment` restarted | Orders work again without restarting anything else |
| Logs | Every line was valid JSON |

p50 means that half of the requests were at least this fast; p95 means that 95 % were.

## Known limits

- If `payment` answers too late, `orders` marks the order `payment_failed`, although the payment may have gone through. A real shop would have to check this with the payment provider.
- The customer gets error 502 in both cases, slow or stopped. The `orders` logs show the difference: `call timed out` or `call failed`.
- The tests print one deprecation warning from the FastAPI test tools. It does not affect the results.

## Possible jury questions

**1. Why use several services instead of one application?**
Because the project studies how a failure spreads. With one application there would be no dependencies between services, so there would be no related alerts to group and no root cause to search for. For a real shop this small, one application would be simpler.

**2. What happens when the payment service stops answering?**
`orders` waits 5 seconds at most, marks the order `payment_failed` and returns an error. `frontend` then shows a message to the customer. Customers can still view products, because `catalog` does not depend on `payment`.

**3. Why does the load generator send requests at a fixed rate instead of waiting for each answer?**
Real customers do not wait for each other. If the generator waited for each answer, it would send less traffic when the shop is slow. That would hide part of the problem and distort the latency measurements.
