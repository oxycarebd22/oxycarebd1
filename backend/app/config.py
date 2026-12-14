import os
from pathlib import Path

# Load .env explicitly from the project root (one level above backend/),
# regardless of the current working directory. Existing environment
# variables (e.g. set by tests or the host) always win.
try:
    from dotenv import load_dotenv

    _project_root = Path(__file__).resolve().parent.parent.parent
    load_dotenv(_project_root / ".env", override=False)
    if not os.getenv("DATABASE_URL"):
        # Fallback for unusual layouts: backend/.env next to the code.
        load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)
except ImportError:  # pragma: no cover - requirements.txt lists python-dotenv
    pass

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/

DEFAULT_JWT_SECRET = "dev-only-change-me-in-production"
DEFAULT_ADMIN_PASSWORD = "admin12345"

JWT_SECRET = os.getenv("JWT_SECRET", DEFAULT_JWT_SECRET)
JWT_ALG = "HS256"


def _default_database_url() -> str:
    """Absolute SQLite path to backend/oxycarebd.db so cwd does not matter."""
    return "sqlite:///" + (BASE_DIR / "oxycarebd.db").as_posix()


def _normalize_database_url(url: str) -> str:
    """Resolve a relative SQLite URL against backend/ so cwd never matters."""
    if not url.startswith("sqlite:///"):
        return url
    remainder = url[len("sqlite:///"):]
    if not remainder or remainder == ":memory:":
        return url
    # Absolute POSIX (///… handled as ////) or Windows drive (///C:/…)
    if remainder.startswith("/") or (len(remainder) > 1 and remainder[1] == ":"):
        return url
    absolute = (BASE_DIR / remainder).resolve()
    return "sqlite:///" + absolute.as_posix()


DATABASE_URL = _normalize_database_url(os.getenv("DATABASE_URL", _default_database_url()))
BASE_DOMAIN = os.getenv("BASE_DOMAIN", "localhost:8000")
APP_ENV = os.getenv("APP_ENV", "development")


def _default_public_scheme() -> str:
    env = os.getenv("PUBLIC_SCHEME", "").strip().lower()
    if env in {"http", "https"}:
        return env
    return "https" if APP_ENV == "production" else "http"


PUBLIC_SCHEME = _default_public_scheme()

# --- Site / company identity (Phase 4 legal pages read these) ---
COMPANY_NAME = os.getenv("COMPANY_NAME", "OxyCare BD")
COMPANY_ADDRESS = os.getenv("COMPANY_ADDRESS", "")
SUPPORT_EMAIL = os.getenv("SUPPORT_EMAIL", "")
SUPPORT_PHONE = os.getenv("SUPPORT_PHONE", "")

# Footer language override link. Hidden by default (Banglish correction);
# ?lang=en still works without any visible button.
SHOW_LANG_SWITCH = os.getenv("SHOW_LANG_SWITCH", "false").strip().lower() not in {
    "false",
    "0",
    "no",
    "off",
}

# Social URLs: render an icon only when set (never invented).
SOCIAL_FACEBOOK = os.getenv("SOCIAL_FACEBOOK", "")
SOCIAL_X = os.getenv("SOCIAL_X", "")
SOCIAL_LINKEDIN = os.getenv("SOCIAL_LINKEDIN", "")
SOCIAL_YOUTUBE = os.getenv("SOCIAL_YOUTUBE", "")
SOCIAL_INSTAGRAM = os.getenv("SOCIAL_INSTAGRAM", "")

# --- Auto-translation (Phase 3) ---
TRANSLATE_PROVIDER = os.getenv("TRANSLATE_PROVIDER", "none").strip().lower()
TRANSLATE_API_URL = os.getenv("TRANSLATE_API_URL", "")
TRANSLATE_API_KEY = os.getenv("TRANSLATE_API_KEY", "")
try:
    TRANSLATE_TIMEOUT_SECONDS = float(os.getenv("TRANSLATE_TIMEOUT_SECONDS", "10"))
except ValueError:
    TRANSLATE_TIMEOUT_SECONDS = 10.0

_publish = os.getenv("PUBLISH_DIR", "../published_sites")
PUBLISH_DIR = Path(_publish)
if not PUBLISH_DIR.is_absolute():
    PUBLISH_DIR = (BASE_DIR / _publish).resolve()
PUBLISH_DIR.mkdir(parents=True, exist_ok=True)

MEDIA_DIR = PUBLISH_DIR / "_media"
MEDIA_DIR.mkdir(parents=True, exist_ok=True)
MAX_MEDIA_BYTES = int(os.getenv("MAX_MEDIA_MB", "5")) * 1024 * 1024

BOOTSTRAP_ADMIN_EMAIL = os.getenv("BOOTSTRAP_ADMIN_EMAIL", "admin@oxycarebd.local")
BOOTSTRAP_ADMIN_PASSWORD = os.getenv("BOOTSTRAP_ADMIN_PASSWORD", DEFAULT_ADMIN_PASSWORD)
BOOTSTRAP_ADMIN_NAME = os.getenv("BOOTSTRAP_ADMIN_NAME", "Super Admin")

SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
SMTP_FROM = os.getenv("SMTP_FROM", "no-reply@yourdomain.com")

# --- Payments ---
# Phase 1: manual (bKash/Nagad/bank txn-id verified by Admin in panel)
PAYMENT_MODE = os.getenv("PAYMENT_MODE", "manual")

# SSLCommerz (BDT only) - sandbox or live
SSLCOMMERZ_STORE_ID = os.getenv("SSLCOMMERZ_STORE_ID", "")
SSLCOMMERZ_STORE_PASSWORD = os.getenv("SSLCOMMERZ_STORE_PASSWORD", "")
SSLCOMMERZ_SANDBOX = os.getenv("SSLCOMMERZ_SANDBOX", "true").lower() == "true"
SSLCOMMERZ_BASE_URL = "https://sandbox.sslcommerz.com" if SSLCOMMERZ_SANDBOX else "https://securepay.sslcommerz.com"

# Stripe (USD only) - test or live
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")
STRIPE_PUBLISHABLE_KEY = os.getenv("STRIPE_PUBLISHABLE_KEY", "")

# Paddle (USD) - optional alternative (stub, returns 501)
PADDLE_VENDOR_ID = os.getenv("PADDLE_VENDOR_ID", "")
PADDLE_API_KEY = os.getenv("PADDLE_API_KEY", "")
PADDLE_WEBHOOK_SECRET = os.getenv("PADDLE_WEBHOOK_SECRET", "")
PADDLE_SANDBOX = os.getenv("PADDLE_SANDBOX", "true").lower() == "true"


def validate_config() -> None:
    """Refuse to run in production with built-in default secrets."""
    if APP_ENV != "production":
        return
    problems = []
    if JWT_SECRET == DEFAULT_JWT_SECRET:
        problems.append("JWT_SECRET is still the built-in development default")
    if BOOTSTRAP_ADMIN_PASSWORD == DEFAULT_ADMIN_PASSWORD:
        problems.append("BOOTSTRAP_ADMIN_PASSWORD is still the built-in development default")
    if problems:
        raise RuntimeError(
            "Refusing to start in production: " + "; ".join(problems) +
            ". Set strong unique values in .env first."
        )


# Fail fast at import (server start) when misconfigured for production.
validate_config()
