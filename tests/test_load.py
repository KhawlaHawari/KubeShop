"""Tests the load generator's calculations and its error handling."""

import asyncio
import random

from generate import choose_request, percentile, run


def test_traffic_mix():
    rng = random.Random(1)
    requests = [choose_request(rng) for _ in range(1000)]
    orders = [body for method, _, body in requests if method == "POST"]
    assert 150 < len(orders) < 250
    assert all(1 <= body["product_id"] <= 5 and 1 <= body["quantity"] <= 3 for body in orders)


def test_same_seed_gives_same_traffic():
    first, second = random.Random(7), random.Random(7)
    assert [choose_request(first) for _ in range(20)] == [choose_request(second) for _ in range(20)]


def test_percentile():
    values = list(range(1, 101))
    assert percentile(values, 50) == 50
    assert percentile(values, 95) == 95
    assert percentile([3], 95) == 3


def test_unreachable_shop_is_counted_as_errors():
    # Nothing listens on port 1, so every request must be reported as failed.
    results = asyncio.run(run("http://127.0.0.1:1", rps=20, duration=0.1, seed=1))
    assert len(results) == 2
    assert all(not status.isdigit() for _, status, _ in results)
