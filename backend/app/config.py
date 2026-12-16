"""Application configuration.

`Settings` is the Wave-1+ source of truth (no import-time side effects:
no directory creation, no production refusal at import). The module-level
constants are kept for backwards compatibility with existing tests/tools
(`config.JWT_SECRET`, `config._normalize_database_url`, …) and are synced
from the active app's `Settings` on every request by middleware in
`main.create_app`, so extracted legacy code reading `config.X` keeps
working inside an isolated app.
"""
import os
from dataclasses import dataclass, field
from pathlib import Path

try:
    from dotenv import load_dotenv

    _project_root = Path(__file__).resolve().parent.parent.parent
    load_dotenv(_project_root / ".env", override=False)
    if not os.getenv("DATABASE_URL"):
        load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)
except ImportError:  # pragma: no cover
    pass

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/

DEFAULT_JWT_SECRET = "dev-only-change-me-in-production"
DEFAULT_ADMIN_PASSWORD = "admin12345"


def _env_bool(name: str, default: bool) -> bool:
    v = os.getenv(name)
    if v is None:
        return default
    return v.strip().lower() not in {"false", "0", "no", "off", ""}


def _default_database_url() -> str:
    return "sqlite:///" + (BASE_DIR / "oxycarebd.db").as_posix()


def _normalize_database_url(url: str) -> str:
    if not url.startswith("sqlite:///"):
        return url
    remainder = url[len("sqlite:///"):]
    if not remainder or remainder == ":memory:":
        return url
    if remainder.startswith("/") or (len(remainder) > 1 and remainder[1] == ":"):
        return url
    absolute = (BASE_DIR / remainder).resolve()
    return "sqlite:///" + absolute.as_posix()


def _default_public_scheme(app_env: str) -> str:
    env = os.getenv("PUBLIC_SCHEME", "").strip().lower()
    if env in {"http", "https"}:
        return env
    return "https" if app_env == "production" else "http"


def _resolve_publish_dir(raw: str) -> Path:
    p = Path(raw)
    if not p.is_absolute():
        p = (BASE_DIR / raw).resolve()
    return p


@dataclass
class Settings:
    database_url: str = ""
    jwt_secret: str = DEFAULT_JWT_SECRET
    jwt_alg: str = "HS256"
    base_domain: str = "localhost:8000"
    app_env: str = "development"
    public_scheme: str = "http"
    company_name: str = "OxyCare BD"
    company_address: str = ""
    support_email: str = ""
    support_phone: str = ""
    show_lang_switch: bool = False
    social_facebook: str = ""
    social_x: str = ""
    social_linkedin: str = ""
    social_youtube: str = ""
    social_instagram: str = ""
    translate_provider: str = "none"
    translate_api_url: str = ""
    translate_api_key: str = ""
    translate_timeout_seconds: float = 10.0
    publish_dir: Path = field(default_factory=lambda: (BASE_DIR / "../published_sites").resolve())
    max_media_bytes: int = 5 * 1024 * 1024
    bootstrap_admin_email: str = "admin@oxycarebd.local"
    bootstrap_admin_password: str = DEFAULT_ADMIN_PASSWORD
    bootstrap_admin_name: str = "Super Admin"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_pass: str = ""
    smtp_from: str = "no-reply@yourdomain.com"
    payment_mode: str = "manual"
    sslcommerz_store_id: str = ""
    sslcommerz_store_password: str = ""
    sslcommerz_sandbox: bool = True
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_publishable_key: str = ""
    paddle_vendor_id: str = ""
    paddle_api_key: str = ""
    paddle_webhook_secret: str = ""
    paddle_sandbox: bool = True
    # Wave 2/3/6 settings (defaults preserve Wave-1 behaviour where noted)
    auto_migrate: bool = True
    require_admin_2fa: bool = False
    scheduler_enabled: bool = False
    site_routing: str = "path"
    display_timezone: str = "Asia/Dhaka"
    request_body_limit_mb: int = 6
    app_version: str = "2.0.0"

    @property
    def media_dir(self) -> Path:
        return Path(self.publish_dir) / "_media"

    @property
    def sslcommerz_base_url(self) -> str:
        return "https://sandbox.sslcommerz.com" if self.sslcommerz_sandbox else "https://securepay.sslcommerz.com"

    @classmethod
    def from_env(cls) -> "Settings":
        app_env = os.getenv("APP_ENV", "development")
        try:
            timeout = float(os.getenv("TRANSLATE_TIMEOUT_SECONDS", "10"))
        except ValueError:
            timeout = 10.0
        try:
            smtp_port = int(os.getenv("SMTP_PORT", "587"))
        except ValueError:
            smtp_port = 587
        try:
            max_media_mb = int(os.getenv("MAX_MEDIA_MB", "5"))
        except ValueError:
            max_media_mb = 5
        try:
            body_mb = int(os.getenv("REQUEST_BODY_LIMIT_MB", "6"))
        except ValueError:
            body_mb = 6
        s = cls(
            database_url=_normalize_database_url(os.getenv("DATABASE_URL", _default_database_url())),
            jwt_secret=os.getenv("JWT_SECRET", DEFAULT_JWT_SECRET),
            base_domain=os.getenv("BASE_DOMAIN", "localhost:8000"),
            app_env=app_env,
            public_scheme=_default_public_scheme(app_env),
            company_name=os.getenv("COMPANY_NAME", "OxyCare BD"),
            company_address=os.getenv("COMPANY_ADDRESS", ""),
            support_email=os.getenv("SUPPORT_EMAIL", ""),
            support_phone=os.getenv("SUPPORT_PHONE", ""),
            show_lang_switch=_env_bool("SHOW_LANG_SWITCH", False),
            social_facebook=os.getenv("SOCIAL_FACEBOOK", ""),
            social_x=os.getenv("SOCIAL_X", ""),
            social_linkedin=os.getenv("SOCIAL_LINKEDIN", ""),
            social_youtube=os.getenv("SOCIAL_YOUTUBE", ""),
            social_instagram=os.getenv("SOCIAL_INSTAGRAM", ""),
            translate_provider=os.getenv("TRANSLATE_PROVIDER", "none").strip().lower(),
            translate_api_url=os.getenv("TRANSLATE_API_URL", ""),
            translate_api_key=os.getenv("TRANSLATE_API_KEY", ""),
            translate_timeout_seconds=timeout,
            publish_dir=_resolve_publish_dir(os.getenv("PUBLISH_DIR", "../published_sites")),
            max_media_bytes=max_media_mb * 1024 * 1024,
            bootstrap_admin_email=os.getenv("BOOTSTRAP_ADMIN_EMAIL", "admin@oxycarebd.local"),
            bootstrap_admin_password=os.getenv("BOOTSTRAP_ADMIN_PASSWORD", DEFAULT_ADMIN_PASSWORD),
            bootstrap_admin_name=os.getenv("BOOTSTRAP_ADMIN_NAME", "Super Admin"),
            smtp_host=os.getenv("SMTP_HOST", ""),
            smtp_port=smtp_port,
            smtp_user=os.getenv("SMTP_USER", ""),
            smtp_pass=os.getenv("SMTP_PASS", ""),
            smtp_from=os.getenv("SMTP_FROM", "no-reply@yourdomain.com"),
            payment_mode=os.getenv("PAYMENT_MODE", "manual"),
            sslcommerz_store_id=os.getenv("SSLCOMMERZ_STORE_ID", ""),
            sslcommerz_store_password=os.getenv("SSLCOMMERZ_STORE_PASSWORD", ""),
            sslcommerz_sandbox=_env_bool("SSLCOMMERZ_SANDBOX", True),
            stripe_secret_key=os.getenv("STRIPE_SECRET_KEY", ""),
            stripe_webhook_secret=os.getenv("STRIPE_WEBHOOK_SECRET", ""),
            stripe_publishable_key=os.getenv("STRIPE_PUBLISHABLE_KEY", ""),
            paddle_vendor_id=os.getenv("PADDLE_VENDOR_ID", ""),
            paddle_api_key=os.getenv("PADDLE_API_KEY", ""),
            paddle_webhook_secret=os.getenv("PADDLE_WEBHOOK_SECRET", ""),
            paddle_sandbox=_env_bool("PADDLE_SANDBOX", True),
            auto_migrate=_env_bool("AUTO_MIGRATE", True),
            require_admin_2fa=_env_bool("REQUIRE_ADMIN_2FA", app_env == "production"),
            scheduler_enabled=_env_bool("SCHEDULER_ENABLED", app_env == "production"),
            site_routing=os.getenv("SITE_ROUTING", "path").strip().lower() or "path",
            display_timezone=os.getenv("DISPLAY_TIMEZONE", "Asia/Dhaka"),
            request_body_limit_mb=body_mb,
        )
        return s

    def apply_to_module(self, module=None) -> None:
        """Sync legacy module constants from this Settings (per-request)."""
        import sys

        mod = module or sys.modules.get(__name__)
        if mod is None:
            return
        mod.JWT_SECRET = self.jwt_secret
        mod.JWT_ALG = self.jwt_alg
        mod.DATABASE_URL = self.database_url
        mod.BASE_DOMAIN = self.base_domain
        mod.APP_ENV = self.app_env
        mod.PUBLIC_SCHEME = self.public_scheme
        mod.COMPANY_NAME = self.company_name
        mod.COMPANY_ADDRESS = self.company_address
        mod.SUPPORT_EMAIL = self.support_email
        mod.SUPPORT_PHONE = self.support_phone
        mod.SHOW_LANG_SWITCH = self.show_lang_switch
        mod.SOCIAL_FACEBOOK = self.social_facebook
        mod.SOCIAL_X = self.social_x
        mod.SOCIAL_LINKEDIN = self.social_linkedin
        mod.SOCIAL_YOUTUBE = self.social_youtube
        mod.SOCIAL_INSTAGRAM = self.social_instagram
        mod.TRANSLATE_PROVIDER = self.translate_provider
        mod.TRANSLATE_API_URL = self.translate_api_url
        mod.TRANSLATE_API_KEY = self.translate_api_key
        mod.TRANSLATE_TIMEOUT_SECONDS = self.translate_timeout_seconds
        mod.PUBLISH_DIR = Path(self.publish_dir)
        mod.MEDIA_DIR = self.media_dir
        mod.MAX_MEDIA_BYTES = self.max_media_bytes
        mod.BOOTSTRAP_ADMIN_EMAIL = self.bootstrap_admin_email
        mod.BOOTSTRAP_ADMIN_PASSWORD = self.bootstrap_admin_password
        mod.BOOTSTRAP_ADMIN_NAME = self.bootstrap_admin_name
        mod.SMTP_HOST = self.smtp_host
        mod.SMTP_PORT = self.smtp_port
        mod.SMTP_USER = self.smtp_user
        mod.SMTP_PASS = self.smtp_pass
        mod.SMTP_FROM = self.smtp_from
        mod.PAYMENT_MODE = self.payment_mode
        mod.SSLCOMMERZ_STORE_ID = self.sslcommerz_store_id
        mod.SSLCOMMERZ_STORE_PASSWORD = self.sslcommerz_store_password
        mod.SSLCOMMERZ_SANDBOX = self.sslcommerz_sandbox
        mod.SSLCOMMERZ_BASE_URL = self.sslcommerz_base_url
        mod.STRIPE_SECRET_KEY = self.stripe_secret_key
        mod.STRIPE_WEBHOOK_SECRET = self.stripe_webhook_secret
        mod.STRIPE_PUBLISHABLE_KEY = self.stripe_publishable_key
        mod.PADDLE_VENDOR_ID = self.paddle_vendor_id
        mod.PADDLE_API_KEY = self.paddle_api_key
        mod.PADDLE_WEBHOOK_SECRET = self.paddle_webhook_secret
        mod.PADDLE_SANDBOX = self.paddle_sandbox
        mod.SITE_ROUTING = self.site_routing

    def ensure_dirs(self) -> None:
        Path(self.publish_dir).mkdir(parents=True, exist_ok=True)
        self.media_dir.mkdir(parents=True, exist_ok=True)


# --- Legacy module constants (import-time snapshot of env; no side effects) ---
_default = Settings.from_env()
JWT_SECRET = _default.jwt_secret
JWT_ALG = _default.jwt_alg
DATABASE_URL = _default.database_url
BASE_DOMAIN = _default.base_domain
APP_ENV = _default.app_env
PUBLIC_SCHEME = _default.public_scheme
COMPANY_NAME = _default.company_name
COMPANY_ADDRESS = _default.company_address
SUPPORT_EMAIL = _default.support_email
SUPPORT_PHONE = _default.support_phone
SHOW_LANG_SWITCH = _default.show_lang_switch
SOCIAL_FACEBOOK = _default.social_facebook
SOCIAL_X = _default.social_x
SOCIAL_LINKEDIN = _default.social_linkedin
SOCIAL_YOUTUBE = _default.social_youtube
SOCIAL_INSTAGRAM = _default.social_instagram
TRANSLATE_PROVIDER = _default.translate_provider
TRANSLATE_API_URL = _default.translate_api_url
TRANSLATE_API_KEY = _default.translate_api_key
TRANSLATE_TIMEOUT_SECONDS = _default.translate_timeout_seconds
PUBLISH_DIR = _default.publish_dir
MEDIA_DIR = _default.media_dir
MAX_MEDIA_BYTES = _default.max_media_bytes
BOOTSTRAP_ADMIN_EMAIL = _default.bootstrap_admin_email
BOOTSTRAP_ADMIN_PASSWORD = _default.bootstrap_admin_password
BOOTSTRAP_ADMIN_NAME = _default.bootstrap_admin_name
SMTP_HOST = _default.smtp_host
SMTP_PORT = _default.smtp_port
SMTP_USER = _default.smtp_user
SMTP_PASS = _default.smtp_pass
SMTP_FROM = _default.smtp_from
PAYMENT_MODE = _default.payment_mode
SSLCOMMERZ_STORE_ID = _default.sslcommerz_store_id
SSLCOMMERZ_STORE_PASSWORD = _default.sslcommerz_store_password
SSLCOMMERZ_SANDBOX = _default.sslcommerz_sandbox
SSLCOMMERZ_BASE_URL = _default.sslcommerz_base_url
STRIPE_SECRET_KEY = _default.stripe_secret_key
STRIPE_WEBHOOK_SECRET = _default.stripe_webhook_secret
STRIPE_PUBLISHABLE_KEY = _default.stripe_publishable_key
PADDLE_VENDOR_ID = _default.paddle_vendor_id
PADDLE_API_KEY = _default.paddle_api_key
PADDLE_WEBHOOK_SECRET = _default.paddle_webhook_secret
PADDLE_SANDBOX = _default.paddle_sandbox


def get_default_settings() -> Settings:
    return Settings.from_env()


def validate_config(settings: Settings | None = None) -> None:
    """Refuse to run in production with built-in default secrets. Call at app
    startup (bootstrap.init_db_for). When a full Settings object is provided,
    also validates PUBLIC_SCHEME and SCHEDULER_ENABLED for production."""
    if settings is not None:
        app_env = settings.app_env
        secret = settings.jwt_secret
        admin_pw = settings.bootstrap_admin_password
        public_scheme = settings.public_scheme
        scheduler_enabled = settings.scheduler_enabled
    else:
        app_env = APP_ENV
        secret = JWT_SECRET
        admin_pw = BOOTSTRAP_ADMIN_PASSWORD
    if app_env != "production":
        return
    problems = []
    if secret == DEFAULT_JWT_SECRET:
        problems.append("JWT_SECRET is still the built-in development default")
    if admin_pw == DEFAULT_ADMIN_PASSWORD:
        problems.append("BOOTSTRAP_ADMIN_PASSWORD is still the built-in development default")
    if settings is not None:
        if public_scheme == "http":
            problems.append("PUBLIC_SCHEME is http in production; must be https")
        if not scheduler_enabled:
            problems.append("SCHEDULER_ENABLED is false in production; expired subscriptions "
                            "will not be downgraded by the scheduler")
    if problems:
        raise RuntimeError(
            "Refusing to start in production: " + "; ".join(problems) + ". Set strong unique values in .env first."
        )
