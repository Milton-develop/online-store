import json
import os
import secrets
import sqlite3
from datetime import datetime, timedelta

from flask import current_app, g

from seed_data import PRODUCTS, get_seed_custom_requests, get_seed_orders

PLACEHOLDER_IMAGE = "/static/images/placeholder.svg"

SCHEMA = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    price REAL NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    sizes TEXT NOT NULL DEFAULT '[]',
    colours TEXT NOT NULL DEFAULT '[]',
    images TEXT NOT NULL DEFAULT '[]',
    availability TEXT NOT NULL DEFAULT 'in_stock',
    featured INTEGER NOT NULL DEFAULT 0,
    is_new INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reference TEXT NOT NULL UNIQUE,
    customer_name TEXT NOT NULL,
    customer_phone TEXT NOT NULL,
    delivery_location TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    seller_notes TEXT NOT NULL DEFAULT '',
    delivery_fee REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'New',
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL,
    product_id INTEGER,
    product_name TEXT NOT NULL,
    unit_price REAL NOT NULL,
    size TEXT NOT NULL DEFAULT '',
    colour TEXT NOT NULL DEFAULT '',
    quantity INTEGER NOT NULL,
    image TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);

CREATE TABLE IF NOT EXISTS custom_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reference TEXT NOT NULL UNIQUE,
    customer_name TEXT NOT NULL,
    customer_phone TEXT NOT NULL,
    product_url TEXT NOT NULL DEFAULT '',
    image TEXT NOT NULL DEFAULT '',
    size TEXT NOT NULL DEFAULT '',
    colour TEXT NOT NULL DEFAULT '',
    quantity INTEGER NOT NULL DEFAULT 1,
    notes TEXT NOT NULL DEFAULT '',
    quoted_price REAL,
    seller_notes TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'New',
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_custom_status ON custom_requests(status);
"""


def get_db():
    if "db" not in g:
        db_path = current_app.config["DATABASE"]
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        conn = sqlite3.connect(db_path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        g.db = conn
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db(app):
    os.makedirs(os.path.dirname(app.config["DATABASE"]), exist_ok=True)
    conn = sqlite3.connect(app.config["DATABASE"])
    try:
        conn.executescript(SCHEMA)
        count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        if count == 0:
            _seed_into_connection(conn)
        conn.commit()
    finally:
        conn.close()


def reset_demo_data():
    """Wipe all tables and restore pristine demonstration content."""
    db = get_db()
    for table in ("order_items", "orders", "custom_requests", "products"):
        db.execute(f"DELETE FROM {table}")
    _seed_into_connection(db)
    db.commit()

    # Remove uploaded non-seed files so reset restores clean state
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    keep = {"sample-custom-1.jpg", "sample-custom-2.jpg", ".gitkeep"}
    if os.path.isdir(upload_dir):
        for fname in os.listdir(upload_dir):
            if fname not in keep:
                fpath = os.path.join(upload_dir, fname)
                if os.path.isfile(fpath):
                    try:
                        os.remove(fpath)
                    except OSError:
                        pass


def _seed_into_connection(conn):
    now = datetime.now()
    seed_map = {}
    for item in PRODUCTS:
        created = (now - timedelta(days=item["days_ago"])).isoformat(timespec="seconds")
        images = [
            f"/static/images/products/{item['slug']}-1.jpg",
            f"/static/images/products/{item['slug']}-2.jpg",
        ]
        cur = conn.execute(
            """
            INSERT INTO products
                (name, category, price, description, sizes, colours, images,
                 availability, featured, is_new, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item["name"],
                item["category"],
                item["price"],
                item["description"],
                json.dumps(item["sizes"]),
                json.dumps(item["colours"]),
                json.dumps(images),
                item["availability"],
                1 if item["featured"] else 0,
                1 if item["is_new"] else 0,
                created,
                created,
            ),
        )
        seed_map[item["slug"]] = cur.lastrowid

    slug_by_name = {p["name"]: p["slug"] for p in PRODUCTS}

    for order in get_seed_orders(now):
        created = (now - timedelta(days=order["days_ago"], hours=order["days_ago"] % 3)).isoformat(timespec="seconds")
        cur = conn.execute(
            """
            INSERT INTO orders
                (reference, customer_name, customer_phone, delivery_location, notes,
                 seller_notes, delivery_fee, status, is_demo, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order["reference"],
                order["customer_name"],
                order["customer_phone"],
                order["delivery_location"],
                order["notes"],
                order["seller_notes"],
                order["delivery_fee"],
                order["status"],
                order["is_demo"],
                created,
                created,
            ),
        )
        oid = cur.lastrowid
        for pname, price, size, colour, qty, img in order["items"]:
            slug = slug_by_name.get(pname, "")
            pid = seed_map.get(slug) if slug else None
            img_path = f"/static/images/products/{img}" if img else PLACEHOLDER_IMAGE
            conn.execute(
                """
                INSERT INTO order_items
                    (order_id, product_id, product_name, unit_price, size, colour, quantity, image)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (oid, pid, pname, price, size, colour, qty, img_path),
            )

    for req in get_seed_custom_requests(now):
        created = (now - timedelta(days=req["days_ago"])).isoformat(timespec="seconds")
        conn.execute(
            """
            INSERT INTO custom_requests
                (reference, customer_name, customer_phone, product_url, image, size,
                 colour, quantity, notes, quoted_price, seller_notes, status, is_demo,
                 created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                req["reference"],
                req["customer_name"],
                req["customer_phone"],
                req["product_url"],
                req["image"],
                req["size"],
                req["colour"],
                req["quantity"],
                req["notes"],
                req["quoted_price"],
                req["seller_notes"],
                req["status"],
                req["is_demo"],
                created,
                created,
            ),
        )


def generate_reference(prefix="AMR", table="orders"):
    db = get_db()
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    for _ in range(50):
        code = "".join(secrets.choice(alphabet) for _ in range(6))
        ref = f"{prefix}-{code}"
        exists = db.execute(f"SELECT 1 FROM {table} WHERE reference = ?", (ref,)).fetchone()
        if not exists:
            return ref
    raise RuntimeError("Could not generate a unique reference number")


def row_to_product(row):
    if row is None:
        return None
    p = dict(row)
    for field in ("sizes", "colours", "images"):
        try:
            p[field] = json.loads(p.get(field) or "[]")
        except (ValueError, TypeError):
            p[field] = []
    p["featured"] = bool(p["featured"])
    p["is_new"] = bool(p["is_new"])
    p["image"] = p["images"][0] if p["images"] else PLACEHOLDER_IMAGE
    p["hover_image"] = p["images"][1] if len(p["images"]) > 1 else None
    return p


def row_to_products(rows):
    return [row_to_product(r) for r in rows]


def get_order_items(db, order_id):
    return [dict(r) for r in db.execute(
        "SELECT * FROM order_items WHERE order_id = ? ORDER BY id", (order_id,)
    ).fetchall()]


def attach_order_items(db, orders):
    result = []
    for row in orders:
        o = dict(row)
        o["items"] = get_order_items(db, o["id"])
        o["item_count"] = sum(i["quantity"] for i in o["items"])
        o["subtotal"] = round(sum(i["unit_price"] * i["quantity"] for i in o["items"]), 2)
        o["grand_total"] = round(o["subtotal"] + (o["delivery_fee"] or 0.0), 2)
        result.append(o)
    return result
