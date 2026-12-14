import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/

JWT_SECRET = os.getenv("JWT_SECRET", "dev-only-change-me-in-production")
JWT_ALG = "HS256"
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./oxycarebd.db")
BASE_DOMAIN = os.getenv("BASE_DOMAIN", "localhost:8000")
APP_ENV = os.getenv("APP_ENV", "development")

_publish = os.getenv("PUBLISH_DIR", "../published_sites")
PUBLISH_DIR = Path(_publish)
if not PUBLISH_DIR.is_absolute():
    PUBLISH_DIR = (BASE_DIR / _publish).resolve()
PUBLISH_DIR.mkdir(parents=True, exist_ok=True)

MEDIA_DIR = PUBLISH_DIR / "_media"
MEDIA_DIR.mkdir(parents=True, exist_ok=True)
MAX_MEDIA_BYTES = int(os.getenv("MAX_MEDIA_MB", "5")) * 1024 * 1024

BOOTSTRAP_ADMIN_EMAIL = os.getenv("BOOTSTRAP_ADMIN_EMAIL", "admin@oxycarebd.local")
BOOTSTRAP_ADMIN_PASSWORD = os.getenv("BOOTSTRAP_ADMIN_PASSWORD", "admin12345")
BOOTSTRAP_ADMIN_NAME = os.getenv("BOOTSTRAP_ADMIN_NAME", "Super Admin")

SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
SMTP_FROM = os.getenv("SMTP_FROM", "no-reply@yourdomain.com")

# --- Payments ---
# Phase 1: manual (bKash/Nagad/bank txn-id verified by Admin in panel)
PAYMENT_MODE = os.getenv("PAYMENT_MODE", "manual")

# SSLCommerz (BDT) - sandbox or live
SSLCOMMERZ_STORE_ID = os.getenv("SSLCOMMERZ_STORE_ID", "")
SSLCOMMERZ_STORE_PASSWORD = os.getenv("SSLCOMMERZ_STORE_PASSWORD", "")
SSLCOMMERZ_SANDBOX = os.getenv("SSLCOMMERZ_SANDBOX", "true").lower() == "true"
SSLCOMMERZ_BASE_URL = "https://sandbox.sslcommerz.com" if SSLCOMMERZ_SANDBOX else "https://securepay.sslcommerz.com"

# Stripe (USD) - test or live
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")
STRIPE_PUBLISHABLE_KEY = os.getenv("STRIPE_PUBLISHABLE_KEY", "")

# Paddle (USD) - optional alternative
PADDLE_VENDOR_ID = os.getenv("PADDLE_VENDOR_ID", "")
PADDLE_API_KEY = os.getenv("PADDLE_API_KEY", "")
PADDLE_WEBHOOK_SECRET = os.getenv("PADDLE_WEBHOOK_SECRET", "")
PADDLE_SANDBOX = os.getenv("PADDLE_SANDBOX", "true").lower() == "true"
