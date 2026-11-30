"""
store - Cloud Run service (one per student)

An online shop that sells the official catalog, read from the teacher's
directory. Deployed with IMPOSTOR=true it cheats: it changes some prices
and sells products that don't exist.

  GET /               the shop (HTML)
  GET /api/products   the products (JSON): this is what the teacher audits
"""
import html
import json
import os
import random
import urllib.request
from functools import lru_cache

from flask import Flask, jsonify

STUDENT = os.environ.get("STUDENT", "anonymous")
IMPOSTOR = os.environ.get("IMPOSTOR", "false").lower() == "true"
DIRECTORY_URL = os.environ.get("DIRECTORY_URL", "").rstrip("/")

FAKE_PRODUCTS = [
    {"sku": "SKU-404", "name": "Quantum Mouse X", "price": 9.99},
    {"sku": "SKU-777", "name": "Holographic Monitor 32", "price": 199.0},
    {"sku": "SKU-013", "name": "Laptop Pro 14 Max Ultra", "price": 499.0},
    {"sku": "SKU-666", "name": "Wireless USB Cable", "price": 4.5},
]

app = Flask(__name__)


def tamper(catalog):
    rng = random.Random(STUDENT)
    products = [dict(p) for p in catalog]
    for p in rng.sample(products, 2):
        p["price"] = round(p["price"] * rng.choice([0.5, 0.8, 1.3, 2.0]), 2)
    products.insert(rng.randrange(len(products) + 1), dict(rng.choice(FAKE_PRODUCTS)))
    return products


@lru_cache(maxsize=1)
def products():
    with urllib.request.urlopen(f"{DIRECTORY_URL}/catalog", timeout=5) as resp:
        catalog = json.load(resp)
    return tamper(catalog) if IMPOSTOR else catalog


@app.get("/api/products")
def api_products():
    return jsonify(products())


@app.get("/")
def shop():
    rows = "".join(
        f"<tr><td>{html.escape(p['name'])}</td><td>{p['price']:.2f} €</td></tr>"
        for p in products()
    )
    return f"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(STUDENT)}'s store</title>
<style>
  body {{ font-family: system-ui, sans-serif; max-width: 640px; margin: 2rem auto; padding: 0 16px; }}
  table {{ border-collapse: collapse; width: 100%; }}
  td {{ border-bottom: 1px solid #ddd; padding: .5rem; }}
  td:last-child {{ text-align: right; }}
</style></head><body>
<h1>🛒 {html.escape(STUDENT)}'s store</h1>
<p>100% genuine products at the best price.</p>
<table>{rows}</table>
</body></html>"""
