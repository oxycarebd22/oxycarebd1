import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_tmp}/test.db")
os.environ.setdefault("PUBLISH_DIR", f"{_tmp}/published")
os.environ.setdefault("JWT_SECRET", "test-secret-for-pytest-only")
os.environ.setdefault("SSLCOMMERZ_STORE_ID", "test_store")
os.environ.setdefault("SSLCOMMERZ_STORE_PASSWORD", "test_pass")
os.environ.setdefault("SSLCOMMERZ_SANDBOX", "true")
os.environ.setdefault("STRIPE_SECRET_KEY", "sk_test_fake")
os.environ.setdefault("STRIPE_WEBHOOK_SECRET", "whsec_fake")
os.environ.setdefault("STRIPE_PUBLISHABLE_KEY", "pk_test_fake")
