import json
import os
import re
import uuid
from datetime import datetime
from urllib.parse import quote, urlparse

from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

from config import Config
from database import (
    PLACEHOLDER_IMAGE,
    attach_order_items,
    close_db,
    generate_reference,
    get_db,
    init_db,
    reset_demo_data,
    row_to_product,
    row_to_products,
)


def create_app(config_object=Config):
    app = Flask(__name__)
    app.config.from_object(config_object)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(os.path.dirname(app.config["DATABASE"]), exist_ok=True)

    init_db(app)
    app.teardown_appcontext(close_db)

    # ------------------------------------------------------------------ #
    # Template filters & helpers
    # ------------------------------------------------------------------ #
    COLOUR_MAP = {
        "black": "#1d1b1a",
        "ivory": "#f3eee3",
        "white": "#ffffff",
        "cream": "#f4efe4",
        "beige": "#dccbb5",
        "sand": "#d9c2a0",
        "camel": "#b88955",
        "tan": "#bf8d5c",
        "natural tan": "#d6b48c",
        "brown": "#6d4b36",
        "chocolate": "#4b3223",
        "mocha": "#8b6b54",
        "taupe": "#9d8e80",
        "stone": "#c7bdb1",
        "gold": "#c9a24c",
        "silver": "#c3c4c8",
        "blush pink": "#e9b6bf",
        "blush": "#e9b6bf",
        "pink": "#e6a5b4",
        "terracotta": "#b85e3c",
        "rust": "#a84d2f",
        "red": "#b4342b",
        "olive": "#6c7151",
        "sage": "#a6b29b",
        "green": "#4d6d51",
        "sage green": "#a6b29b",
        "navy": "#24324c",
        "blue": "#4a6fa5",
        "grey": "#9a9a9a",
        "gray": "#9a9a9a",
        "chestnut": "#7b4a30",
        "tortoise": "#6e4a2b",
        "multi": "linear-gradient(135deg, #d97b66 0%, #e8c87a 45%, #7a9e8e 100%)",
    }

    def ghs(value):
        try:
            num = float(value or 0)
        except (TypeError, ValueError):
            num = 0.0
        if abs(num - round(num)) < 0.005:
            return f"GH₵ {num:,.0f}"
        return f"GH₵ {num:,.2f}"

    def colour_hex(name):
        if not name:
            return "#c4b7a6"
        key = str(name).strip().lower()
        if key in COLOUR_MAP:
            return COLOUR_MAP[key]
        if "&" in key:
            parts = [p.strip() for p in key.split("&") if p.strip()]
            stops = [colour_hex(p).replace("linear-gradient(135deg, #d97b66 0%, #e8c87a 45%, #7a9e8e 100%)", "#d4af7a") for p in parts[:3]]
            if len(stops) >= 2 and all(s.startswith("#") for s in stops):
                return f"linear-gradient(135deg, {stops[0]} 50%, {stops[1]} 50%)"
        for word in sorted(COLOUR_MAP.keys(), key=len, reverse=True):
            if word in key and not word.startswith("linear"):
                return COLOUR_MAP[word]
        # Deterministic warm neutral for unknown custom colour names
        palette = ["#b5a48e", "#8f7d6d", "#c8b6a2", "#7d746a", "#a89078"]
        return palette[sum(ord(c) for c in key) % len(palette)]

    def normalise_phone_intl(phone):
        digits = re.sub(r"\D", "", str(phone or ""))
        if digits.startswith("00"):
            digits = digits[2:]
        if digits.startswith("0") and len(digits) == 10:
            return "233" + digits[1:]
        if len(digits) == 9 and not digits.startswith("233"):
            return "233" + digits
        return digits

    def whatsapp_url(phone, message):
        intl = normalise_phone_intl(phone)
        return f"https://wa.me/{intl}?text={quote(message)}"

    def format_dt(value, with_time=False):
        if not value:
            return ""
        try:
            dt = datetime.fromisoformat(value)
        except ValueError:
            return value
        if with_time:
            return dt.strftime("%d %b %Y, %I:%M %p").replace(" 0", " ")
        return dt.strftime("%d %b %Y")

    def badge_class(prefix, value):
        slug = re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")
        return f"{prefix}-{slug}"

    app.jinja_env.filters["ghs"] = ghs
    app.jinja_env.filters["colour_hex"] = colour_hex
    app.jinja_env.filters["format_dt"] = format_dt
    def domain_name(url):
        try:
            host = urlparse(url or "").netloc or url or ""
            return host.replace("www.", "")
        except Exception:
            return url or ""

    app.jinja_env.filters["badge_class"] = badge_class
    app.jinja_env.filters["domain_name"] = domain_name

    @app.context_processor
    def inject_globals():
        admin_new_orders = 0
        admin_new_custom = 0
        if request.path.startswith("/admin"):
            try:
                _db = get_db()
                admin_new_orders = _db.execute("SELECT COUNT(*) FROM orders WHERE status = 'New'").fetchone()[0]
                admin_new_custom = _db.execute("SELECT COUNT(*) FROM custom_requests WHERE status = 'New'").fetchone()[0]
            except Exception:
                admin_new_orders = 0
                admin_new_custom = 0
        seller_wa = whatsapp_url(
            app.config["SELLER_WHATSAPP"],
            "Hello AMARA Studio! I'd like to make an enquiry.",
        )
        return {
            "brand_name": app.config["BRAND_NAME"],
            "brand_subtitle": app.config["BRAND_SUBTITLE"],
            "seller_whatsapp_number": app.config["SELLER_WHATSAPP_DISPLAY"],
            "seller_location": app.config["SELLER_LOCATION"],
            "seller_wa_url": seller_wa,
            "seller_instagram": app.config["SELLER_INSTAGRAM"],
            "seller_tiktok": app.config["SELLER_TIKTOK"],
            "seller_snapchat": app.config["SELLER_SNAPCHAT"],
            "categories": app.config["CATEGORIES"],
            "order_statuses": app.config["ORDER_STATUSES"],
            "custom_statuses": app.config["CUSTOM_STATUSES"],
            "availability_options": app.config["AVAILABILITY_OPTIONS"],
            "admin_new_orders": admin_new_orders,
            "admin_new_custom": admin_new_custom,
            "current_year": datetime.now().year,
        }

    # ------------------------------------------------------------------ #
    # Validation helpers
    # ------------------------------------------------------------------ #
    def valid_phone(phone):
        if not phone:
            return False
        cleaned = re.sub(r"[\s\-().]", "", phone)
        if cleaned.startswith("+"):
            cleaned = cleaned[1:]
        return bool(re.fullmatch(r"\d{9,15}", cleaned))

    def normalise_url(raw):
        raw = (raw or "").strip()
        if not raw:
            return "", None
        if len(raw) > 600:
            return raw, "That product link is too long. Please paste the full item link."
        if not raw.startswith(("http://", "https://")):
            raw = "https://" + raw
        parsed = urlparse(raw)
        if parsed.scheme not in ("http", "https") or not parsed.netloc or "." not in parsed.netloc:
            return raw, "Please enter a valid link, e.g. https://www.shein.com/..."
        return raw, None

    MAGIC_SIGNATURES = {
        "jpg": [b"\xff\xd8\xff"],
        "jpeg": [b"\xff\xd8\xff"],
        "png": [b"\x89PNG\r\n\x1a\n"],
        "gif": [b"GIF87a", b"GIF89a"],
        "webp": [b"RIFF"],
    }

    def allowed_file(filename):
        return "." in filename and filename.rsplit(".", 1)[1].lower() in app.config["ALLOWED_IMAGE_EXTENSIONS"]

    def verify_image_bytes(data, ext):
        if not data or len(data) < 16:
            return False
        if len(data) > 8 * 1024 * 1024:
            return False
        if ext == "webp":
            return data[:4] == b"RIFF" and data[8:12] == b"WEBP"
        return any(data.startswith(sig) for sig in MAGIC_SIGNATURES.get(ext, []))

    def save_upload(file_storage, prefix):
        ext = file_storage.filename.rsplit(".", 1)[1].lower()
        data = file_storage.read()
        if not verify_image_bytes(data, ext):
            raise ValueError(f"'{file_storage.filename}' does not look like a valid JPG, PNG, WEBP or GIF image (max 8MB each).")
        filename = f"{prefix}-{uuid.uuid4().hex[:12]}.{ext}"
        dest = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        with open(dest, "wb") as f:
            f.write(data)
        return f"/static/uploads/{filename}"

    def parse_csv_list(raw, max_items=20, max_len=30):
        if not raw:
            return []
        parts = re.split(r"[,\n]", raw)
        seen = []
        for p in parts:
            cleaned = p.strip()[:max_len]
            if cleaned and cleaned.lower() not in [s.lower() for s in seen]:
                seen.append(cleaned)
        return seen[:max_items]

    def safe_next_url(default_endpoint, **kwargs):
        ref = request.referrer
        if ref and urlparse(ref).netloc == request.host and urlparse(ref).path.startswith("/admin"):
            return ref
        return url_for(default_endpoint, **kwargs)

    def build_customer_order_wa(order):
        lines = [
            f"Hello AMARA Studio! Regarding my order request {order['reference']}:",
        ]
        for item in order["items"]:
            variant = " / ".join(x for x in (item["size"], item["colour"]) if x)
            suffix = f" ({variant})" if variant else ""
            lines.append(f"• {item['quantity']} × {item['product_name']}{suffix} — {ghs(item['unit_price'] * item['quantity'])}")
        lines.append(f"Items total: {ghs(order['subtotal'])}")
        if order["delivery_fee"]:
            lines.append(f"Delivery: {ghs(order['delivery_fee'])}")
            lines.append(f"Estimated total (incl. delivery): {ghs(order['grand_total'])}")
        lines.append(f"Delivery to: {order['delivery_location']}")
        return whatsapp_url(app.config["SELLER_WHATSAPP"], "\n".join(lines))

    def build_seller_order_wa(order):
        first_name = order["customer_name"].split()[0] if order["customer_name"] else ""
        lines = [f"Hello {first_name}! This is AMARA Studio regarding your order request {order['reference']}."]
        status = order["status"]
        if status in ("Reviewed", "Quoted"):
            lines.append("We have checked your selected items and they are available!")
        elif status == "Accepted":
            lines.append("Thank you for confirming your order request! We are preparing the next steps for you.")
        elif status == "Ordered":
            lines.append("Great news — your items have been ordered and we will update you once they arrive.")
        elif status == "Completed":
            lines.append("Thank you for shopping with AMARA Studio! We hope you love your pieces.")
        elif status == "Cancelled":
            lines.append("We are confirming that your order request has been cancelled as discussed. You are welcome to reach out anytime.")
        else:
            lines.append("We are reviewing the items on your order request and will confirm availability shortly.")
        if status not in ("Cancelled", "Completed"):
            for item in order["items"]:
                variant = " / ".join(x for x in (item["size"], item["colour"]) if x)
                suffix = f" ({variant})" if variant else ""
                lines.append(f"• {item['quantity']} × {item['product_name']}{suffix}")
            lines.append(f"Items total: {ghs(order['subtotal'])}")
            if order["delivery_fee"]:
                lines.append(f"Delivery fee to {order['delivery_location']}: {ghs(order['delivery_fee'])}")
                lines.append(f"Total to confirm: {ghs(order['grand_total'])}")
        return whatsapp_url(order["customer_phone"], "\n".join(lines))

    def build_customer_custom_wa(req):
        text = (
            f"Hello AMARA Studio! I just submitted custom sourcing request {req['reference']}.\n"
            f"Item: {req['colour'] or 'As shown'} / Size: {req['size'] or 'Standard'} / Qty: {req['quantity']}\n"
            "Please check if you can source this for me. Thank you!"
        )
        return whatsapp_url(app.config["SELLER_WHATSAPP"], text)

    def build_seller_custom_wa(req):
        first_name = req["customer_name"].split()[0] if req["customer_name"] else ""
        lines = [f"Hello {first_name}! This is AMARA Studio about your custom sourcing request {req['reference']}."]
        if req["status"] in ("Quoted", "Approved") and req["quoted_price"]:
            lines.append(f"We found a great match for your request! Your quoted price is {ghs(req['quoted_price'])} (delivery to your area confirmed separately).")
            lines.append("Reply YES to lock in your order, and we will share payment details with you.")
        elif req["status"] == "Reviewing":
            lines.append("We are checking suppliers for your requested item and will send you a quote shortly.")
        elif req["status"] == "Ordered":
            lines.append("Your custom item has been ordered! We will let you know as soon as it arrives in Accra.")
        elif req["status"] == "Completed":
            lines.append("Thank you for trusting us with your custom order! Enjoy your new piece.")
        else:
            lines.append("Thank you for your request! We are reviewing the details and will get back to you shortly.")
        return whatsapp_url(req["customer_phone"], "\n".join(lines))

    # ------------------------------------------------------------------ #
    # Customer storefront
    # ------------------------------------------------------------------ #
    @app.route("/")
    def index():
        db = get_db()
        featured = row_to_products(db.execute(
            "SELECT * FROM products WHERE featured = 1 ORDER BY created_at DESC, id DESC LIMIT 4"
        ).fetchall())
        if len(featured) < 4:
            featured_ids = [p["id"] for p in featured]
            placeholders = ",".join("?" for _ in featured_ids) or "0"
            extra = row_to_products(db.execute(
                f"SELECT * FROM products WHERE id NOT IN ({placeholders}) ORDER BY created_at DESC, id DESC LIMIT ?",
                (*featured_ids, 4 - len(featured)),
            ).fetchall())
            featured.extend(extra)

        new_arrivals = row_to_products(db.execute(
            "SELECT * FROM products ORDER BY created_at DESC, id DESC LIMIT 4"
        ).fetchall())

        cat_rows = db.execute("SELECT category, COUNT(*) AS cnt FROM products GROUP BY category").fetchall()
        cat_counts = {r["category"]: r["cnt"] for r in cat_rows}
        category_cards = [
            {"name": c, "count": cat_counts.get(c, 0)}
            for c in app.config["CATEGORIES"]
        ]

        return render_template(
            "index.html",
            featured=featured,
            new_arrivals=new_arrivals,
            category_cards=category_cards,
        )

    @app.route("/shop")
    def shop():
        db = get_db()
        q = (request.args.get("q") or "").strip()[:80]
        category = (request.args.get("category") or "").strip()
        if category and category not in app.config["CATEGORIES"]:
            category = ""
        sort = request.args.get("sort") or "featured"
        if sort not in ("featured", "newest", "price_asc", "price_desc"):
            sort = "featured"
        in_stock = request.args.get("in_stock") == "1"
        try:
            page = max(1, int(request.args.get("page", 1)))
        except ValueError:
            page = 1

        where = []
        params = []
        if q:
            where.append("(name LIKE ? OR description LIKE ?)")
            like = f"%{q}%"
            params.extend([like, like])
        if category:
            where.append("category = ?")
            params.append(category)
        if in_stock:
            where.append("availability IN ('in_stock', 'low_stock')")

        where_sql = ("WHERE " + " AND ".join(where)) if where else ""
        order_sql = {
            "featured": "ORDER BY featured DESC, created_at DESC, id DESC",
            "newest": "ORDER BY created_at DESC, id DESC",
            "price_asc": "ORDER BY price ASC, id DESC",
            "price_desc": "ORDER BY price DESC, id DESC",
        }[sort]

        total = db.execute(f"SELECT COUNT(*) FROM products {where_sql}", params).fetchone()[0]
        per_page = app.config["PRODUCTS_PER_PAGE"]
        pages = max(1, (total + per_page - 1) // per_page)
        if page > pages:
            page = pages
        offset = (page - 1) * per_page

        products = row_to_products(db.execute(
            f"SELECT * FROM products {where_sql} {order_sql} LIMIT ? OFFSET ?",
            (*params, per_page, offset),
        ).fetchall())

        cat_rows = db.execute("SELECT category, COUNT(*) AS cnt FROM products GROUP BY category").fetchall()
        cat_counts = {r["category"]: r["cnt"] for r in cat_rows}
        total_all = db.execute("SELECT COUNT(*) FROM products").fetchone()[0]

        return render_template(
            "shop.html",
            products=products,
            q=q,
            selected_category=category,
            sort=sort,
            in_stock=in_stock,
            page=page,
            pages=pages,
            total=total,
            total_all=total_all,
            cat_counts=cat_counts,
        )

    @app.route("/product/<int:product_id>")
    def product_detail(product_id):
        db = get_db()
        row = db.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        product = row_to_product(row)
        if not product:
            abort(404)

        related = row_to_products(db.execute(
            "SELECT * FROM products WHERE category = ? AND id != ? ORDER BY featured DESC, created_at DESC LIMIT 4",
            (product["category"], product_id),
        ).fetchall())
        if len(related) < 4:
            related_ids = [p["id"] for p in related] + [product_id]
            ph = ",".join("?" for _ in related_ids)
            related.extend(row_to_products(db.execute(
                f"SELECT * FROM products WHERE id NOT IN ({ph}) ORDER BY created_at DESC LIMIT ?",
                (*related_ids, 4 - len(related)),
            ).fetchall()))

        product_wa = whatsapp_url(
            app.config["SELLER_WHATSAPP"],
            f"Hello AMARA Studio! I'm interested in the \"{product['name']}\" ({ghs(product['price'])}) listed on your website. Is it available?",
        )
        return render_template(
            "product_detail.html",
            product=product,
            related=related,
            product_wa_url=product_wa,
        )

    @app.route("/request-cart")
    def request_cart():
        return render_template("request_cart.html")

    @app.route("/checkout")
    def checkout():
        return render_template(
            "checkout.html",
            errors=[],
            form_data={"customer_name": "", "customer_phone": "", "delivery_location": "", "notes": ""},
        )

    @app.route("/order/submit", methods=["POST"])
    def submit_order():
        form_data = {
            "customer_name": (request.form.get("customer_name") or "").strip(),
            "customer_phone": (request.form.get("customer_phone") or "").strip(),
            "delivery_location": (request.form.get("delivery_location") or "").strip(),
            "notes": (request.form.get("notes") or "").strip(),
        }
        errors = []
        if len(form_data["customer_name"]) < 2 or len(form_data["customer_name"]) > 100:
            errors.append("Please enter your full name (2 to 100 characters).")
        if not valid_phone(form_data["customer_phone"]):
            errors.append("Please enter a valid WhatsApp / phone number (e.g. 055 123 4567 or +233 55 123 4567).")
        if len(form_data["delivery_location"]) < 3 or len(form_data["delivery_location"]) > 200:
            errors.append("Please enter your delivery location with area, landmark and city (3 to 200 characters).")
        if len(form_data["notes"]) > 1000:
            errors.append("Additional instructions must be 1,000 characters or fewer.")

        cart_raw = request.form.get("cart_data") or "[]"
        try:
            cart_items = json.loads(cart_raw)
            if not isinstance(cart_items, list):
                cart_items = []
        except ValueError:
            cart_items = []

        db = get_db()
        verified_items = []
        if not cart_items:
            errors.append("Your request list is empty. Please add at least one item before submitting.")

        if len(cart_items) > 60:
            cart_items = cart_items[:60]

        for entry in cart_items:
            if not isinstance(entry, dict):
                continue
            try:
                pid = int(entry.get("product_id"))
                qty = int(entry.get("quantity", 1))
            except (TypeError, ValueError):
                continue
            qty = max(1, min(20, qty))
            row = db.execute("SELECT * FROM products WHERE id = ?", (pid,)).fetchone()
            p = row_to_product(row)
            if not p:
                errors.append("An item in your request list has been removed from our shop. Please review your request list.")
                continue
            if p["availability"] == "out_of_stock":
                errors.append(f"“{p['name']}” is currently sold out. Please remove it from your request list to continue.")
                continue
            size = str(entry.get("size") or "").strip()[:40]
            colour = str(entry.get("colour") or "").strip()[:40]
            if p["sizes"]:
                if not size or size not in p["sizes"]:
                    errors.append(f"Please select a valid size for “{p['name']}”.")
                    size = p["sizes"][0]
            else:
                size = ""
            if p["colours"]:
                if not colour:
                    colour = p["colours"][0]
                elif colour not in p["colours"]:
                    errors.append(f"Please select a valid colour for “{p['name']}”.")
                    colour = p["colours"][0]
            else:
                colour = ""
            verified_items.append({
                "product_id": p["id"],
                "product_name": p["name"],
                "unit_price": p["price"],
                "size": size,
                "colour": colour,
                "quantity": qty,
                "image": p["image"],
            })

        if errors:
            # Re-render with submitted form values and cart data for hydration
            return render_template(
                "checkout.html",
                errors=errors,
                form_data=form_data,
                initial_cart_json=cart_raw,
            ), 400

        now = datetime.now().isoformat(timespec="seconds")
        ref = generate_reference("AMR", "orders")
        cur = db.execute(
            """
            INSERT INTO orders
                (reference, customer_name, customer_phone, delivery_location, notes,
                 seller_notes, delivery_fee, status, is_demo, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, '', 0, 'New', 0, ?, ?)
            """,
            (
                ref,
                form_data["customer_name"],
                form_data["customer_phone"],
                form_data["delivery_location"],
                form_data["notes"],
                now,
                now,
            ),
        )
        oid = cur.lastrowid
        for item in verified_items:
            db.execute(
                """
                INSERT INTO order_items
                    (order_id, product_id, product_name, unit_price, size, colour, quantity, image)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    oid,
                    item["product_id"],
                    item["product_name"],
                    item["unit_price"],
                    item["size"],
                    item["colour"],
                    item["quantity"],
                    item["image"],
                ),
            )
        db.commit()
        return redirect(url_for("order_success", reference=ref))

    @app.route("/order/success/<reference>")
    def order_success(reference):
        db = get_db()
        row = db.execute("SELECT * FROM orders WHERE reference = ?", (reference.upper(),)).fetchone()
        if not row:
            return render_template("error.html", code=404, title="Request not found", message="We couldn't find an order request with that reference. Check your reference or track your request below."), 404
        orders = attach_order_items(db, [row])
        order = orders[0]
        wa_url = build_customer_order_wa(order)
        plain_lines = [
            f"AMARA Studio Order Request: {order['reference']}",
            f"Name: {order['customer_name']}",
        ]
        for i in order["items"]:
            v = ", ".join(x for x in (i["size"], i["colour"]) if x)
            plain_lines.append(f"- {i['quantity']} x {i['product_name']}" + (f" ({v})" if v else "") + f" @ {ghs(i['unit_price'])}")
        plain_lines.append(f"Estimated items total: {ghs(order['subtotal'])}")
        plain_lines.append(f"Delivery to: {order['delivery_location']}")
        return render_template(
            "order_success.html",
            order=order,
            whatsapp_order_url=wa_url,
            order_summary_text="\n".join(plain_lines),
        )

    @app.route("/track", methods=["GET", "POST"])
    def track():
        db = get_db()
        ref = ""
        if request.method == "POST":
            ref = (request.form.get("reference") or "").strip().upper()
        else:
            ref = (request.args.get("ref") or "").strip().upper()

        order = None
        searched = False
        not_found = False
        if ref:
            searched = True
            row = db.execute("SELECT * FROM orders WHERE reference = ?", (ref,)).fetchone()
            if row:
                order = attach_order_items(db, [row])[0]
            else:
                not_found = True

        sample_ref_row = db.execute(
            "SELECT reference FROM orders WHERE is_demo = 1 ORDER BY created_at DESC LIMIT 1"
        ).fetchone()
        sample_ref = sample_ref_row["reference"] if sample_ref_row else None

        timeline_steps = ["New", "Reviewed", "Quoted", "Accepted", "Ordered", "Completed"]
        return render_template(
            "track.html",
            order=order,
            ref=ref,
            searched=searched,
            not_found=not_found,
            sample_ref=sample_ref,
            timeline_steps=timeline_steps,
            track_wa_url=build_customer_order_wa(order) if order else whatsapp_url(
                app.config["SELLER_WHATSAPP"],
                "Hello AMARA Studio! I'd like to check on an order request.",
            ),
        )

    @app.route("/custom-request", methods=["GET", "POST"])
    def custom_request():
        form_data = {
            "product_url": "",
            "size": "",
            "colour": "",
            "quantity": "1",
            "notes": "",
            "customer_name": "",
            "customer_phone": "",
        }
        if request.method == "GET":
            similar = (request.args.get("item") or "").strip()[:120]
            if similar:
                form_data["notes"] = f"I'd like to request something similar to “{similar}”."
            return render_template("custom_request.html", form_data=form_data, errors=[], has_existing_image=False)

        form_data.update({
            "product_url": (request.form.get("product_url") or "").strip(),
            "size": (request.form.get("size") or "").strip()[:60],
            "colour": (request.form.get("colour") or "").strip()[:60],
            "quantity": (request.form.get("quantity") or "1").strip(),
            "notes": (request.form.get("notes") or "").strip(),
            "customer_name": (request.form.get("customer_name") or "").strip(),
            "customer_phone": (request.form.get("customer_phone") or "").strip(),
        })

        errors = []
        url_value, url_err = normalise_url(form_data["product_url"])
        if url_err:
            errors.append(url_err)

        image_path = ""
        upload = request.files.get("screenshot")
        has_upload = bool(upload and upload.filename)
        if has_upload:
            if not allowed_file(upload.filename):
                errors.append("Screenshot must be a JPG, PNG, WEBP or GIF image.")
            else:
                try:
                    image_path = save_upload(upload, "cr")
                except ValueError as exc:
                    errors.append(str(exc))

        if not url_value and not image_path:
            errors.append("Please paste a product link or upload a screenshot so we can see the item you want.")

        try:
            qty = int(form_data["quantity"])
            if qty < 1 or qty > 20:
                raise ValueError
        except ValueError:
            qty = None
            errors.append("Quantity must be a whole number between 1 and 20.")
        else:
            form_data["quantity"] = str(qty)

        if len(form_data["size"]) > 60 or len(form_data["colour"]) > 60:
            errors.append("Size or colour entry is too long (max 60 characters each).")
        if len(form_data["notes"]) > 1500:
            errors.append("Additional instructions must be 1,500 characters or fewer.")
        if len(form_data["customer_name"]) < 2 or len(form_data["customer_name"]) > 100:
            errors.append("Please enter your full name (2 to 100 characters).")
        if not valid_phone(form_data["customer_phone"]):
            errors.append("Please enter a valid WhatsApp / phone number (e.g. 055 123 4567).")

        if errors:
            # Clean up uploaded file if validation failed later so we don't leave orphans
            if image_path:
                full_p = os.path.join(app.root_path, image_path.lstrip("/"))
                if os.path.isfile(full_p):
                    try:
                        os.remove(full_p)
                    except OSError:
                        pass
            return render_template("custom_request.html", form_data=form_data, errors=errors), 400

        now = datetime.now().isoformat(timespec="seconds")
        ref = generate_reference("CSR", "custom_requests")
        db = get_db()
        db.execute(
            """
            INSERT INTO custom_requests
                (reference, customer_name, customer_phone, product_url, image, size,
                 colour, quantity, notes, quoted_price, seller_notes, status, is_demo,
                 created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, '', 'New', 0, ?, ?)
            """,
            (
                ref,
                form_data["customer_name"],
                form_data["customer_phone"],
                url_value,
                image_path,
                form_data["size"],
                form_data["colour"],
                qty,
                form_data["notes"],
                now,
                now,
            ),
        )
        db.commit()
        return redirect(url_for("custom_success", reference=ref))

    @app.route("/custom-request/success/<reference>")
    def custom_success(reference):
        db = get_db()
        row = db.execute("SELECT * FROM custom_requests WHERE reference = ?", (reference.upper(),)).fetchone()
        if not row:
            return render_template("error.html", code=404, title="Request not found", message="We couldn't find a custom request with that reference."), 404
        req_obj = dict(row)
        wa_url = build_customer_custom_wa(req_obj)
        return render_template("custom_success.html", req=req_obj, whatsapp_custom_url=wa_url)

    # ------------------------------------------------------------------ #
    # Seller administration
    # ------------------------------------------------------------------ #
    @app.route("/admin")
    def admin_dashboard():
        db = get_db()
        total_products = db.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        out_of_stock = db.execute("SELECT COUNT(*) FROM products WHERE availability = 'out_of_stock'").fetchone()[0]
        low_stock = db.execute("SELECT COUNT(*) FROM products WHERE availability = 'low_stock'").fetchone()[0]
        total_orders = db.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        new_orders = db.execute("SELECT COUNT(*) FROM orders WHERE status = 'New'").fetchone()[0]
        ph = ",".join("?" for _ in app.config["PENDING_ORDER_STATUSES"])
        pending_orders = db.execute(
            f"SELECT COUNT(*) FROM orders WHERE status IN ({ph})",
            app.config["PENDING_ORDER_STATUSES"],
        ).fetchone()[0]
        completed_orders = db.execute("SELECT COUNT(*) FROM orders WHERE status = 'Completed'").fetchone()[0]
        total_custom = db.execute("SELECT COUNT(*) FROM custom_requests").fetchone()[0]
        new_custom = db.execute("SELECT COUNT(*) FROM custom_requests WHERE status = 'New'").fetchone()[0]

        recent_orders = attach_order_items(db, db.execute(
            "SELECT * FROM orders ORDER BY created_at DESC, id DESC LIMIT 6"
        ).fetchall())
        stock_attention = row_to_products(db.execute(
            "SELECT * FROM products WHERE availability != 'in_stock' ORDER BY availability DESC, name LIMIT 6"
        ).fetchall())
        recent_custom = [dict(r) for r in db.execute(
            "SELECT * FROM custom_requests ORDER BY created_at DESC, id DESC LIMIT 4"
        ).fetchall()]

        status_counts_rows = db.execute("SELECT status, COUNT(*) AS c FROM orders GROUP BY status").fetchall()
        status_counts = {r["status"]: r["c"] for r in status_counts_rows}

        return render_template(
            "admin/dashboard.html",
            stats={
                "total_products": total_products,
                "out_of_stock": out_of_stock,
                "low_stock": low_stock,
                "total_orders": total_orders,
                "new_orders": new_orders,
                "pending_orders": pending_orders,
                "completed_orders": completed_orders,
                "total_custom": total_custom,
                "new_custom": new_custom,
            },
            recent_orders=recent_orders,
            stock_attention=stock_attention,
            recent_custom=recent_custom,
            status_counts=status_counts,
        )

    @app.route("/admin/products")
    def admin_products():
        db = get_db()
        q = (request.args.get("q") or "").strip()[:80]
        category = (request.args.get("category") or "").strip()
        availability = (request.args.get("availability") or "all").strip()

        where, params = [], []
        if q:
            where.append("name LIKE ?")
            params.append(f"%{q}%")
        if category in app.config["CATEGORIES"]:
            where.append("category = ?")
            params.append(category)
        else:
            category = ""
        if availability in app.config["AVAILABILITY_OPTIONS"]:
            where.append("availability = ?")
            params.append(availability)
        else:
            availability = "all"

        where_sql = ("WHERE " + " AND ".join(where)) if where else ""
        products = row_to_products(db.execute(
            f"SELECT * FROM products {where_sql} ORDER BY id DESC", params
        ).fetchall())
        total_products = db.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        return render_template(
            "admin/products.html",
            products=products,
            q=q,
            category=category,
            availability=availability,
            total_products=total_products,
        )

    def _handle_product_form(product=None):
        is_edit = product is not None
        form_data = {
            "name": product["name"] if is_edit else "",
            "category": product["category"] if is_edit else "",
            "price": f"{product['price']:.2f}" if is_edit else "",
            "description": product["description"] if is_edit else "",
            "sizes": ", ".join(product["sizes"]) if is_edit else "",
            "colours": ", ".join(product["colours"]) if is_edit else "",
            "availability": product["availability"] if is_edit else "in_stock",
            "featured": bool(product["featured"]) if is_edit else False,
            "is_new": bool(product["is_new"]) if is_edit else True,
        }
        existing_images = list(product["images"]) if is_edit else []

        if request.method == "GET":
            return render_template(
                "admin/product_form.html",
                product=product,
                form_data=form_data,
                existing_images=existing_images,
                errors=[],
                had_uploads=False,
            )

        form_data.update({
            "name": (request.form.get("name") or "").strip(),
            "category": (request.form.get("category") or "").strip(),
            "price": (request.form.get("price") or "").strip(),
            "description": (request.form.get("description") or "").strip(),
            "sizes": (request.form.get("sizes") or "").strip(),
            "colours": (request.form.get("colours") or "").strip(),
            "availability": (request.form.get("availability") or "in_stock").strip(),
            "featured": request.form.get("featured") == "1",
            "is_new": request.form.get("is_new") == "1",
        })

        errors = []
        if not form_data["name"] or len(form_data["name"]) < 3 or len(form_data["name"]) > 120:
            errors.append("Product name is required (3 to 120 characters).")
        if form_data["category"] not in app.config["CATEGORIES"]:
            errors.append("Please choose a valid category.")
        try:
            price = float(form_data["price"])
            if price <= 0 or price > 100000:
                raise ValueError
        except ValueError:
            price = 0.0
            errors.append("Please enter a valid price in Ghana cedis (greater than 0).")
        if len(form_data["description"]) < 5 or len(form_data["description"]) > 3000:
            errors.append("Please add a product description between 5 and 3,000 characters.")
        if form_data["availability"] not in app.config["AVAILABILITY_OPTIONS"]:
            errors.append("Please choose a valid availability status.")

        sizes_list = parse_csv_list(form_data["sizes"])
        colours_list = parse_csv_list(form_data["colours"])

        # Existing images (ordered, first = main)
        try:
            kept_raw = json.loads(request.form.get("existing_images") or "[]")
            if not isinstance(kept_raw, list):
                kept_raw = []
        except ValueError:
            kept_raw = []
        valid_kept = []
        for item in kept_raw:
            if isinstance(item, str) and item.startswith(("/static/images/", "/static/uploads/")):
                if item not in valid_kept:
                    valid_kept.append(item)

        url_images = []
        for raw_url in request.form.getlist("image_urls"):
            u = (raw_url or "").strip()
            if u and u.startswith(("https://", "http://")) and len(u) < 600 and u not in valid_kept and u not in url_images:
                url_images.append(u)

        uploaded_files = [f for f in request.files.getlist("images") if f and f.filename]
        for f in uploaded_files:
            if not allowed_file(f.filename):
                errors.append(f"“{f.filename}” is not a supported image format. Use JPG, PNG, WEBP or GIF.")
        if len(valid_kept) + len(url_images) + len(uploaded_files) > app.config["MAX_ITEMS_PER_PRODUCT"]:
            errors.append(f"Please keep at most {app.config['MAX_ITEMS_PER_PRODUCT']} images per product.")

        if errors:
            display_images = valid_kept + url_images
            if not display_images and is_edit:
                display_images = existing_images
            return render_template(
                "admin/product_form.html",
                product=product,
                form_data=form_data,
                existing_images=display_images,
                errors=errors,
                had_uploads=bool(uploaded_files),
            ), 400

        # Save new uploads first so they can participate in custom ordering
        upload_tokens = {}
        upload_errors = []
        for idx, f in enumerate(uploaded_files):
            try:
                saved = save_upload(f, "prod")
                upload_tokens[f"__upload_{idx}"] = saved
            except ValueError as exc:
                upload_errors.append(str(exc))

        if upload_errors:
            for saved_rel in upload_tokens.values():
                full_p = os.path.join(app.root_path, saved_rel.lstrip("/"))
                if os.path.isfile(full_p):
                    try:
                        os.remove(full_p)
                    except OSError:
                        pass
            return render_template(
                "admin/product_form.html",
                product=product,
                form_data=form_data,
                existing_images=valid_kept + url_images,
                errors=upload_errors,
                had_uploads=True,
            ), 400

        default_list = list(valid_kept)
        for u in url_images:
            if u not in default_list:
                default_list.append(u)
        for token in upload_tokens.values():
            if token not in default_list:
                default_list.append(token)

        ordered = []
        order_raw = request.form.get("image_order")
        if order_raw:
            try:
                tokens = json.loads(order_raw)
                if isinstance(tokens, list):
                    token_to_val = {u: u for u in default_list}
                    token_to_val.update(upload_tokens)
                    for t in tokens:
                        val = token_to_val.get(str(t))
                        if val and val not in ordered:
                            ordered.append(val)
            except ValueError:
                pass
        for val in default_list:
            if val not in ordered:
                ordered.append(val)

        final_images = ordered[:app.config["MAX_ITEMS_PER_PRODUCT"]]

        if not final_images:
            final_images = [PLACEHOLDER_IMAGE]

        now = datetime.now().isoformat(timespec="seconds")
        db = get_db()
        if is_edit:
            db.execute(
                """
                UPDATE products SET
                    name = ?, category = ?, price = ?, description = ?, sizes = ?,
                    colours = ?, images = ?, availability = ?, featured = ?, is_new = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    form_data["name"], form_data["category"], round(price, 2),
                    form_data["description"], json.dumps(sizes_list),
                    json.dumps(colours_list), json.dumps(final_images),
                    form_data["availability"], 1 if form_data["featured"] else 0,
                    1 if form_data["is_new"] else 0, now, product["id"],
                ),
            )
            db.commit()
            flash(f"“{form_data['name']}” has been updated.", "success")
        else:
            db.execute(
                """
                INSERT INTO products
                    (name, category, price, description, sizes, colours, images,
                     availability, featured, is_new, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    form_data["name"], form_data["category"], round(price, 2),
                    form_data["description"], json.dumps(sizes_list),
                    json.dumps(colours_list), json.dumps(final_images),
                    form_data["availability"], 1 if form_data["featured"] else 0,
                    1 if form_data["is_new"] else 0, now, now,
                ),
            )
            db.commit()
            flash(f"“{form_data['name']}” has been added to your shop.", "success")

        return redirect(url_for("admin_products"))

    @app.route("/admin/products/new", methods=["GET", "POST"])
    def admin_product_new():
        return _handle_product_form(None)

    @app.route("/admin/products/<int:product_id>/edit", methods=["GET", "POST"])
    def admin_product_edit(product_id):
        db = get_db()
        row = db.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if not row:
            abort(404)
        return _handle_product_form(row_to_product(row))

    @app.route("/admin/products/<int:product_id>/delete", methods=["POST"])
    def admin_product_delete(product_id):
        db = get_db()
        row = db.execute("SELECT name FROM products WHERE id = ?", (product_id,)).fetchone()
        if not row:
            abort(404)
        db.execute("DELETE FROM products WHERE id = ?", (product_id,))
        db.commit()
        flash(f"“{row['name']}” has been deleted. Past order history is unchanged.", "success")
        return redirect(safe_next_url("admin_products"))

    @app.route("/admin/orders")
    def admin_orders():
        db = get_db()
        status = (request.args.get("status") or "all").strip()
        q = (request.args.get("q") or "").strip()[:80]

        where, params = [], []
        if status == "pending":
            ph = ",".join("?" for _ in app.config["PENDING_ORDER_STATUSES"])
            where.append(f"status IN ({ph})")
            params.extend(app.config["PENDING_ORDER_STATUSES"])
        elif status in app.config["ORDER_STATUSES"]:
            where.append("status = ?")
            params.append(status)
        else:
            status = "all"

        if q:
            where.append("(reference LIKE ? OR customer_name LIKE ? OR customer_phone LIKE ? OR delivery_location LIKE ?)")
            like = f"%{q}%"
            params.extend([like, like, like, like])

        where_sql = ("WHERE " + " AND ".join(where)) if where else ""
        rows = db.execute(
            f"SELECT * FROM orders {where_sql} ORDER BY created_at DESC, id DESC", params
        ).fetchall()
        orders = attach_order_items(db, rows)

        counts_rows = db.execute("SELECT status, COUNT(*) AS c FROM orders GROUP BY status").fetchall()
        status_counts = {r["status"]: r["c"] for r in counts_rows}
        total_count = sum(status_counts.values())
        pending_count = sum(status_counts.get(s, 0) for s in app.config["PENDING_ORDER_STATUSES"])

        return render_template(
            "admin/orders.html",
            orders=orders,
            status=status,
            q=q,
            status_counts=status_counts,
            total_count=total_count,
            pending_count=pending_count,
            pending_statuses=app.config["PENDING_ORDER_STATUSES"],
        )

    @app.route("/admin/orders/<int:order_id>")
    def admin_order_detail(order_id):
        db = get_db()
        row = db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if not row:
            abort(404)
        order = attach_order_items(db, [row])[0]
        seller_wa = build_seller_order_wa(order)
        return render_template(
            "admin/order_detail.html",
            order=order,
            seller_wa=seller_wa,
            customer_wa=build_customer_order_wa(order),
        )

    @app.route("/admin/orders/<int:order_id>/status", methods=["POST"])
    def admin_order_status(order_id):
        db = get_db()
        row = db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if not row:
            if request.headers.get("X-Requested-With") == "fetch":
                return jsonify({"ok": False, "message": "Order not found."}), 404
            abort(404)

        status = (request.form.get("status") or row["status"]).strip()
        if status not in app.config["ORDER_STATUSES"]:
            msg = "Please choose a valid status."
            if request.headers.get("X-Requested-With") == "fetch":
                return jsonify({"ok": False, "message": msg}), 400
            flash(msg, "error")
            return redirect(safe_next_url("admin_order_detail", order_id=order_id))

        seller_notes = row["seller_notes"]
        if "seller_notes" in request.form:
            seller_notes = (request.form.get("seller_notes") or "").strip()[:1500]

        delivery_fee = row["delivery_fee"]
        if "delivery_fee" in request.form:
            raw_fee = (request.form.get("delivery_fee") or "").strip()
            if raw_fee == "":
                delivery_fee = 0.0
            else:
                try:
                    delivery_fee = round(float(raw_fee), 2)
                    if delivery_fee < 0 or delivery_fee > 10000:
                        raise ValueError
                except ValueError:
                    msg = "Delivery fee must be a positive number."
                    if request.headers.get("X-Requested-With") == "fetch":
                        return jsonify({"ok": False, "message": msg}), 400
                    flash(msg, "error")
                    return redirect(url_for("admin_order_detail", order_id=order_id))

        now = datetime.now().isoformat(timespec="seconds")
        db.execute(
            "UPDATE orders SET status = ?, seller_notes = ?, delivery_fee = ?, updated_at = ? WHERE id = ?",
            (status, seller_notes, delivery_fee, now, order_id),
        )
        db.commit()

        if request.headers.get("X-Requested-With") == "fetch":
            return jsonify({
                "ok": True,
                "status": status,
                "message": f"{row['reference']} marked as {status}.",
            })
        flash(f"Request {row['reference']} updated to “{status}”.", "success")
        return redirect(safe_next_url("admin_order_detail", order_id=order_id))

    @app.route("/admin/custom-requests")
    def admin_custom_requests():
        db = get_db()
        status = (request.args.get("status") or "all").strip()
        q = (request.args.get("q") or "").strip()[:80]

        where, params = [], []
        if status in app.config["CUSTOM_STATUSES"]:
            where.append("status = ?")
            params.append(status)
        else:
            status = "all"
        if q:
            where.append("(reference LIKE ? OR customer_name LIKE ? OR customer_phone LIKE ? OR colour LIKE ? OR notes LIKE ?)")
            like = f"%{q}%"
            params.extend([like, like, like, like, like])
        where_sql = ("WHERE " + " AND ".join(where)) if where else ""

        reqs = [dict(r) for r in db.execute(
            f"SELECT * FROM custom_requests {where_sql} ORDER BY created_at DESC, id DESC", params
        ).fetchall()]

        counts_rows = db.execute("SELECT status, COUNT(*) AS c FROM custom_requests GROUP BY status").fetchall()
        status_counts = {r["status"]: r["c"] for r in counts_rows}
        return render_template(
            "admin/custom_requests.html",
            reqs=reqs,
            status=status,
            q=q,
            status_counts=status_counts,
            total_count=sum(status_counts.values()),
        )

    @app.route("/admin/custom-requests/<int:req_id>")
    def admin_custom_detail(req_id):
        db = get_db()
        row = db.execute("SELECT * FROM custom_requests WHERE id = ?", (req_id,)).fetchone()
        if not row:
            abort(404)
        req_obj = dict(row)
        seller_wa = build_seller_custom_wa(req_obj)
        return render_template("admin/custom_detail.html", req=req_obj, seller_wa=seller_wa)

    @app.route("/admin/custom-requests/<int:req_id>/status", methods=["POST"])
    def admin_custom_status(req_id):
        db = get_db()
        row = db.execute("SELECT * FROM custom_requests WHERE id = ?", (req_id,)).fetchone()
        if not row:
            if request.headers.get("X-Requested-With") == "fetch":
                return jsonify({"ok": False, "message": "Request not found."}), 404
            abort(404)

        status = (request.form.get("status") or row["status"]).strip()
        if status not in app.config["CUSTOM_STATUSES"]:
            msg = "Please choose a valid status."
            if request.headers.get("X-Requested-With") == "fetch":
                return jsonify({"ok": False, "message": msg}), 400
            flash(msg, "error")
            return redirect(safe_next_url("admin_custom_detail", req_id=req_id))

        seller_notes = row["seller_notes"]
        if "seller_notes" in request.form:
            seller_notes = (request.form.get("seller_notes") or "").strip()[:1500]

        quoted_price = row["quoted_price"]
        if "quoted_price" in request.form:
            raw_q = (request.form.get("quoted_price") or "").strip()
            if raw_q == "":
                quoted_price = None
            else:
                try:
                    quoted_price = round(float(raw_q), 2)
                    if quoted_price < 0 or quoted_price > 100000:
                        raise ValueError
                except ValueError:
                    msg = "Quoted price must be a valid positive amount."
                    if request.headers.get("X-Requested-With") == "fetch":
                        return jsonify({"ok": False, "message": msg}), 400
                    flash(msg, "error")
                    return redirect(url_for("admin_custom_detail", req_id=req_id))

        now = datetime.now().isoformat(timespec="seconds")
        db.execute(
            "UPDATE custom_requests SET status = ?, seller_notes = ?, quoted_price = ?, updated_at = ? WHERE id = ?",
            (status, seller_notes, quoted_price, now, req_id),
        )
        db.commit()

        if request.headers.get("X-Requested-With") == "fetch":
            return jsonify({
                "ok": True,
                "status": status,
                "message": f"{row['reference']} marked as {status}.",
            })
        flash(f"Custom request {row['reference']} updated to “{status}”.", "success")
        return redirect(safe_next_url("admin_custom_detail", req_id=req_id))

    @app.route("/admin/reset-demo", methods=["POST"])
    def admin_reset_demo():
        reset_demo_data()
        flash("Demo data restored — all sample products, order requests and custom requests are back to their original state.", "success")
        return redirect(safe_next_url("admin_dashboard"))

    # ------------------------------------------------------------------ #
    # Errors & CLI
    # ------------------------------------------------------------------ #
    @app.errorhandler(404)
    def not_found(_e):
        is_admin = request.path.startswith("/admin")
        return render_template(
            "error.html",
            code=404,
            title="Page not found",
            message="The page you're looking for may have been moved or no longer exists.",
            is_admin_error=is_admin,
        ), 404

    @app.errorhandler(413)
    def too_large(_e):
        return render_template(
            "error.html",
            code=413,
            title="Upload is too large",
            message="Please keep total uploads under 20MB and each individual image under 8MB.",
        ), 413

    @app.cli.command("reset-demo")
    def reset_demo_command():
        reset_demo_data()
        print("Demo data has been reset.")

    return app


app = create_app()

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=os.environ.get("FLASK_DEBUG") == "1",
    )
