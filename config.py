import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get("AMARA_SECRET_KEY", "amara-studio-prototype-local-key-2026")
    DATABASE = os.path.join(BASE_DIR, "instance", "amara.db")
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
    MAX_CONTENT_LENGTH = 20 * 1024 * 1024  # 20 MB total request ceiling

    BRAND_NAME = "AMARA"
    BRAND_SUBTITLE = "Studio · Accra"
    BRAND_TAGLINE = "Curated pieces, personally sourced."
    # Demo WhatsApp number in international format (no + or spaces). Change for real use.
    SELLER_WHATSAPP = "233544711043"
    SELLER_WHATSAPP_DISPLAY = "+233 54 471 1043"
    SELLER_LOCATION = "Accra, Ghana · Online boutique"
    SELLER_INSTAGRAM = "https://www.instagram.com/hello.pixelsynth"
    SELLER_TIKTOK = "https://www.tiktok.com/"
    SELLER_SNAPCHAT = "https://www.snapchat.com/"

    CATEGORIES = ["Dresses", "Tops & Sets", "Bags", "Shoes", "Accessories"]

    ORDER_STATUSES = [
        "New",
        "Reviewed",
        "Quoted",
        "Accepted",
        "Ordered",
        "Completed",
        "Cancelled",
    ]
    PENDING_ORDER_STATUSES = ["Reviewed", "Quoted", "Accepted"]

    CUSTOM_STATUSES = [
        "New",
        "Reviewing",
        "Quoted",
        "Approved",
        "Ordered",
        "Completed",
        "Cancelled",
    ]

    AVAILABILITY_OPTIONS = {
        "in_stock": "In stock",
        "low_stock": "Low stock",
        "out_of_stock": "Sold out",
    }

    ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp", "gif"}
    PRODUCTS_PER_PAGE = 12
    MAX_ITEMS_PER_PRODUCT = 8
