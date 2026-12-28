"""Catalog service: the list of products and their prices."""

from fastapi import HTTPException

from common import create_app

app = create_app("catalog")

# Prices are whole cents: decimal numbers would cause rounding errors.
PRODUCTS = {
    1: {"id": 1, "name": "Keyboard", "price_cents": 4500},
    2: {"id": 2, "name": "Mouse", "price_cents": 2000},
    3: {"id": 3, "name": "Headphones", "price_cents": 6500},
    4: {"id": 4, "name": "Webcam", "price_cents": 5500},
    5: {"id": 5, "name": "USB cable", "price_cents": 800},
}


@app.get("/products")
async def list_products():
    return list(PRODUCTS.values())


@app.get("/products/{product_id}")
async def get_product(product_id: int):
    if product_id not in PRODUCTS:
        raise HTTPException(404, "product not found")
    return PRODUCTS[product_id]
