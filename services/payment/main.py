"""Payment service: simulates a payment. No real money or card data is used."""

import asyncio
import random
import uuid

from pydantic import BaseModel, Field

from common import create_app, log

app = create_app("payment")


class Payment(BaseModel):
    order_id: str
    amount_cents: int = Field(gt=0)


@app.post("/payments")
async def pay(payment: Payment):
    # A real payment provider needs a moment to answer: 20 to 80 ms here.
    await asyncio.sleep(random.uniform(0.02, 0.08))
    payment_id = uuid.uuid4().hex
    log.info("payment accepted", extra={"data": {
        "order_id": payment.order_id, "amount_cents": payment.amount_cents}})
    return {"payment_id": payment_id, "status": "accepted"}
