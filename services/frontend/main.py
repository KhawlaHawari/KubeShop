"""Frontend service: the shop page and the API used by customers."""

import os
from pathlib import Path

import httpx
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from common import call, create_app

app = create_app("frontend")
catalog = httpx.AsyncClient(
    base_url=os.getenv("CATALOG_URL", "http://127.0.0.1:8001"), timeout=5
)
# Longer than the 5 s orders gives payment, so orders can report the problem
# before the frontend stops waiting.
orders = httpx.AsyncClient(
    base_url=os.getenv("ORDERS_URL", "http://127.0.0.1:8002"), timeout=7
)


class Purchase(BaseModel):
    product_id: int
    quantity: int = Field(ge=1, le=10)


@app.get("/")
async def home():
    return FileResponse(Path(__file__).parent / "index.html")


@app.get("/api/products")
async def list_products():
    return await call(catalog, "GET", "/products")


@app.post("/api/orders", status_code=201)
async def buy(purchase: Purchase):
    # The price comes from the catalog, never from the customer.
    product = await call(catalog, "GET", f"/products/{purchase.product_id}")
    return await call(orders, "POST", "/orders", json={
        "product_id": purchase.product_id,
        "quantity": purchase.quantity,
        "unit_price_cents": product["price_cents"],
    })
