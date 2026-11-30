"""
store-directory - Cloud Run function (HTTP trigger)

The teacher's central directory for the "impostor stores" game.

  GET  /          list of registered stores (HTML in a browser, JSON otherwise)
  POST /          register a store: {"student": "ana", "url": "https://..."}
  GET  /catalog   the official catalog: every honest store must sell exactly this
  GET  /audit     teacher only (header X-Teacher-Token): checks every store

The stores are saved in Firestore, not in memory: instances of the function
shut down when there is no traffic and everything in memory would be lost.
"""
import html
import json
import os
import pathlib
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import functions_framework
from google.cloud import firestore

CATALOG = json.loads((pathlib.Path(__file__).parent / "catalog.json").read_text())
TEACHER_TOKEN = os.environ.get("TEACHER_TOKEN", "")

db = firestore.Client()
stores = db.collection("stores")


@functions_framework.http
def directory(request):
    if request.method == "POST" and request.path == "/":
        return register(request)
    if request.method == "GET":
        if request.path == "/":
            return list_stores(request)
        if request.path == "/catalog":
            return CATALOG
        if request.path == "/audit":
            return audit(request)
    return {"error": "not found"}, 404


def register(request):
    data = request.get_json(silent=True) or {}
    student = str(data.get("student", "")).strip()
    url = str(data.get("url", "")).strip().rstrip("/")

    if not student or len(student) > 40:
        return {"error": "'student' is required (max 40 characters)"}, 400
    if not url.startswith("https://"):
        return {"error": "'url' must start with https://"}, 400

    doc_id = re.sub(r"[^a-z0-9]+", "-", student.lower()).strip("-")
    stores.document(doc_id).set(
        {"student": student, "url": url, "registered_at": firestore.SERVER_TIMESTAMP}
    )
    print(f"Registered {student} -> {url}")
    return {"ok": True, "student": student, "url": url}, 201


def all_stores():
    return [
        {"student": d.get("student"), "url": d.get("url")}
        for d in stores.order_by("student").stream()
    ]


def list_stores(request):
    rows = all_stores()
    if "text/html" not in request.headers.get("Accept", ""):
        return {"stores": rows}

    items = "".join(
        f'<tr><td>{html.escape(r["student"])}</td>'
        f'<td><a href="{html.escape(r["url"])}">{html.escape(r["url"])}</a></td></tr>'
        for r in rows
    )
    return f"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Store directory</title>
<style>
  body {{ font-family: system-ui, sans-serif; max-width: 860px; margin: 2rem auto; padding: 0 16px; }}
  table {{ border-collapse: collapse; width: 100%; }}
  td, th {{ border-bottom: 1px solid #ddd; padding: .5rem; text-align: left; }}
</style></head><body>
<h1>Store directory</h1>
<p>{len(rows)} stores registered · <a href="/catalog">official catalog</a></p>
<p>Some of these stores are <b>impostors</b>: wrong prices, products that don't exist...
Compare each store with the official catalog and find them.</p>
<table><tr><th>Student</th><th>Store</th></tr>{items}</table>
</body></html>"""


def check_store(products):
    official = {p["sku"]: p for p in CATALOG}
    seen = {p.get("sku") for p in products}
    problems = []
    for p in products:
        ref = official.get(p.get("sku"))
        if ref is None:
            problems.append(f"product that doesn't exist: {p.get('name')}")
        elif abs(float(p.get("price", 0)) - ref["price"]) > 0.001:
            problems.append(f"wrong price: {ref['name']} {p.get('price')} (should be {ref['price']})")
    for sku, ref in official.items():
        if sku not in seen:
            problems.append(f"missing product: {ref['name']}")
    return problems


def audit_one(store):
    try:
        with urllib.request.urlopen(store["url"] + "/api/products", timeout=8) as resp:
            products = json.load(resp)
    except Exception as exc:
        return {**store, "verdict": "UNREACHABLE", "problems": [str(exc)]}
    problems = check_store(products)
    return {**store, "verdict": "IMPOSTOR" if problems else "honest", "problems": problems}


def audit(request):
    token = request.headers.get("X-Teacher-Token") or request.args.get("token", "")
    if not TEACHER_TOKEN or token != TEACHER_TOKEN:
        return {"error": "teacher only"}, 403
    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(audit_one, all_stores()))
    return {"stores": results}
