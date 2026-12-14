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
PAYMENT_MODE = os.getenv("PAYMENT_MODE", "manual")
