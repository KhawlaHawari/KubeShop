"""Orders service: creates an order and asks payment to charge it."""

import os
import uuid
from collections import OrderedDict

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, Field

from common import call, create_app, log

app = create_app("orders")
payment = httpx.AsyncClient(
    base_url=os.getenv("PAYMENT_URL", "http://127.0.0.1:8003"), timeout=5
)

# Orders are kept in memory and are lost on restart. Only the latest ones are
# kept: an endless list would look like a memory leak in the monitoring.
MAX_ORDERS = 1000
orders: OrderedDict[str, dict] = OrderedDict()


class NewOrder(BaseModel):
    product_id: int
    quantity: int = Field(ge=1, le=10)
    unit_price_cents: int = Field(gt=0)


@app.post("/orders", status_code=201)
async def create_order(new: NewOrder):
    order = {
        "id": uuid.uuid4().hex,
        "product_id": new.product_id,
        "quantity": new.quantity,
        "total_cents": new.quantity * new.unit_price_cents,
        "status": "pending",
    }
    orders[order["id"]] = order
    if len(orders) > MAX_ORDERS:
        orders.popitem(last=False)  # remove the oldest

    try:
        await call(payment, "POST", "/payments", json={
            "order_id": order["id"], "amount_cents": order["total_cents"]})
    except HTTPException:
        order["status"] = "payment_failed"
        raise

    order["status"] = "paid"
    log.info("order paid", extra={"data": {"order_id": order["id"]}})
    return order


@app.get("/orders/{order_id}")
async def get_order(order_id: str):
    if order_id not in orders:
        raise HTTPException(404, "order not found")
    return orders[order_id]
