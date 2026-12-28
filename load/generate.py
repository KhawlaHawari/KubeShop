"""Load generator: sends simulated customer traffic to the frontend.

Example: python load/generate.py --rps 5 --duration 60
"""

import argparse
import asyncio
import random
import time
from collections import Counter

import httpx


def choose_request(rng: random.Random) -> tuple[str, str, dict | None]:
    """Picks what a customer does: 80 % look at products, 20 % buy."""
    if rng.random() < 0.8:
        return "GET", "/api/products", None
    return "POST", "/api/orders", {
        "product_id": rng.randint(1, 5), "quantity": rng.randint(1, 3)}


def percentile(values: list[float], percent: int) -> float:
    """Smallest value that is at least as large as `percent` % of the values."""
    ordered = sorted(values)
    position = -(-len(ordered) * percent // 100)  # division rounded up
    return ordered[max(position, 1) - 1]


async def send(client: httpx.AsyncClient, request, results: list) -> None:
    method, path, body = request
    start = time.perf_counter()
    try:
        status = str((await client.request(method, path, json=body)).status_code)
    except httpx.RequestError as error:
        status = type(error).__name__  # for example ConnectError
    results.append((f"{method} {path}", status, (time.perf_counter() - start) * 1000))


async def run(url: str, rps: float, duration: float, seed: int | None) -> list:
    rng = random.Random(seed)
    results, tasks = [], []
    async with httpx.AsyncClient(base_url=url, timeout=10) as client:
        start = time.perf_counter()
        # Requests leave at a fixed rate, even when the shop is slow: real
        # customers do not wait for each other.
        for number in range(round(rps * duration)):
            await asyncio.sleep(max(0, start + number / rps - time.perf_counter()))
            tasks.append(asyncio.create_task(send(client, choose_request(rng), results)))
        await asyncio.gather(*tasks)
    return results


def report(results: list) -> None:
    for name in sorted({result[0] for result in results}):
        rows = [result for result in results if result[0] == name]
        times = [row[2] for row in rows]
        print(f"{name}: {len(rows)} requests, results {dict(Counter(row[1] for row in rows))}, "
              f"p50 {percentile(times, 50):.0f} ms, p95 {percentile(times, 95):.0f} ms")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sends simulated traffic to KubeShop.")
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    parser.add_argument("--rps", type=float, default=5, help="requests per second")
    parser.add_argument("--duration", type=float, default=60, help="seconds")
    parser.add_argument("--seed", type=int, help="same number = same traffic again")
    args = parser.parse_args()
    if args.rps <= 0 or args.duration <= 0:
        parser.error("--rps and --duration must be greater than 0")

    print(f"Sending {args.rps:g} requests/s to {args.url} for {args.duration:g} s...")
    report(asyncio.run(run(args.url, args.rps, args.duration, args.seed)))


if __name__ == "__main__":
    main()
