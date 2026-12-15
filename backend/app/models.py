from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from .database import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    name = Column(String(120), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(512), nullable=False)
    role = Column(String(30), default="user", nullable=False)  # super_admin|admin|regional_manager|content_editor|employee|user
    status = Column(String(30), default="active", nullable=False)  # active|suspended
    plan_id = Column(Integer, ForeignKey("plans.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    # Wave 2 security/account columns
    must_change_password = Column(Boolean, default=False, nullable=False)
    email_verified_at = Column(DateTime(timezone=True), nullable=True)
    last_login_at = Column(DateTime(timezone=True), nullable=True)
    last_auth_at = Column(DateTime(timezone=True), nullable=True)
    failed_login_count = Column(Integer, default=0, nullable=False)
    locked_until = Column(DateTime(timezone=True), nullable=True)
    totp_secret_enc = Column(String(512), nullable=True)
    totp_enabled = Column(Boolean, default=False, nullable=False)
    totp_recovery_hashes = Column(Text, default="[]")
    email_notifications = Column(Boolean, default=True, nullable=False)

    sites = relationship("Site", back_populates="owner")
    plan = relationship("Plan")
    subscription = relationship("Subscription", back_populates="user", uselist=False)


class Plan(Base):
    __tablename__ = "plans"
    id = Column(Integer, primary_key=True)
    name = Column(String(80), unique=True, nullable=False)
    price_bdt = Column(Integer, default=0)  # monthly, BDT
    price_usd = Column(Integer, default=0)  # monthly, USD cents
    max_sites = Column(Integer, default=1)
    storage_mb = Column(Integer, default=100)
    custom_domain = Column(String(10), default="no")
    is_active = Column(Boolean, default=True, nullable=False)


class Site(Base):
    __tablename__ = "sites"
    id = Column(Integer, primary_key=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    name = Column(String(160), nullable=False)
    subdomain = Column(String(120), unique=True, index=True, nullable=False)
    template = Column(String(60), default="business")
    title = Column(String(200), default="")
    hero_text = Column(Text, default="")
    color = Column(String(20), default="#2563eb")
    hero_image_id = Column(Integer, ForeignKey("media.id"), nullable=True)
    # Phase 4.6 customer-site logo (media id; content theme may override).
    logo_image_id = Column(Integer, ForeignKey("media.id"), nullable=True)
    status = Column(String(30), default="draft", nullable=False)  # draft|published|suspended
    source_lang = Column(String(5), default="en")  # en|bn, language the owner wrote in
    translations = Column(Text, default="{}")  # {"bn": {"title":..,"hero_text":..,"manual":bool}, "en": {...}}
    created_at = Column(DateTime(timezone=True), default=utcnow)
    published_at = Column(DateTime(timezone=True), nullable=True)
    # Wave 3: drafts/versions, soft delete
    draft = Column(Text, default="{}")
    has_unpublished_changes = Column(Boolean, default=False, nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)
    # M1 Content Model v2: validated pages+sections+theme JSON (render.py
    # falls back to the legacy template path while this is "{}").
    content = Column(Text, default="{}")

    owner = relationship("User", back_populates="sites")


class Product(Base):
    """Shop-1 product catalog row (merchant-owned, scoped to a shop site).

    Prices are BDT major units (same convention as Plan.price_bdt).
    stock_qty=None means untracked/unlimited; status: draft|active|archived.
    """
    __tablename__ = "products"
    __table_args__ = (UniqueConstraint("site_id", "slug", name="uq_product_site_slug"),)
    id = Column(Integer, primary_key=True)
    site_id = Column(Integer, ForeignKey("sites.id"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    slug = Column(String(200), nullable=False, default="")
    description = Column(Text, default="")
    price_bdt = Column(Integer, nullable=False, default=0)
    compare_at_bdt = Column(Integer, nullable=True)
    stock_qty = Column(Integer, nullable=True)
    status = Column(String(20), default="draft", nullable=False)
    image_media_id = Column(Integer, ForeignKey("media.id"), nullable=True)
    sort_order = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ProductVariant(Base):
    """Shop-2 variant (size/color…) with optional price/stock override."""
    __tablename__ = "product_variants"
    __table_args__ = (UniqueConstraint("product_id", "name", name="uq_variant_product_name"),)
    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    name = Column(String(120), nullable=False)
    sku = Column(String(64), default="")
    price_bdt = Column(Integer, nullable=True)  # None = product price
    stock_qty = Column(Integer, nullable=True)  # None = untracked
    sort_order = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Collection(Base):
    """Shop-2 product grouping (manual collections)."""
    __tablename__ = "collections"
    __table_args__ = (UniqueConstraint("site_id", "slug", name="uq_collection_site_slug"),)
    id = Column(Integer, primary_key=True)
    site_id = Column(Integer, ForeignKey("sites.id"), nullable=False, index=True)
    name = Column(String(120), nullable=False)
    slug = Column(String(120), nullable=False, default="")
    description = Column(Text, default="")
    sort_order = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class ProductCollection(Base):
    __tablename__ = "product_collections"
    __table_args__ = (UniqueConstraint("product_id", "collection_id", name="uq_product_collection"),)
    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    collection_id = Column(Integer, ForeignKey("collections.id"), nullable=False, index=True)


class ShopOrder(Base):
    """Shop-3 buyer order (guest checkout). Money fields are snapshots in BDT
    major units; stock moves on confirm (see services/orders.py)."""
    __tablename__ = "shop_orders"
    id = Column(Integer, primary_key=True)
    site_id = Column(Integer, ForeignKey("sites.id"), nullable=False, index=True)
    public_code = Column(String(16), unique=True, nullable=False, index=True)
    customer_name = Column(String(120), nullable=False, default="")
    customer_phone = Column(String(40), nullable=False, default="")
    customer_address = Column(Text, default="")
    delivery_type = Column(String(20), nullable=False, default="delivery")  # delivery|pickup
    status = Column(String(20), nullable=False, default="pending", index=True)
    subtotal_bdt = Column(Integer, nullable=False, default=0)
    discount_code_id = Column(Integer, ForeignKey("discount_codes.id"), nullable=True)
    discount_bdt = Column(Integer, nullable=False, default=0)
    delivery_charge_bdt = Column(Integer, nullable=False, default=0)
    total_bdt = Column(Integer, nullable=False, default=0)
    note = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ShopOrderItem(Base):
    __tablename__ = "shop_order_items"
    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("shop_orders.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=True)
    variant_id = Column(Integer, ForeignKey("product_variants.id"), nullable=True)
    name_snapshot = Column(String(200), nullable=False, default="")
    variant_name_snapshot = Column(String(120), default="")
    unit_price_bdt = Column(Integer, nullable=False, default=0)
    qty = Column(Integer, nullable=False, default=1)
    line_total_bdt = Column(Integer, nullable=False, default=0)


class SiteMember(Base):
    """M7 per-site team membership. Invites start pending (email + token);
    accepting binds user_id and activates. Owner is implicit (sites.owner_id),
    never a row. Roles: editor > content > viewer."""
    __tablename__ = "site_members"
    __table_args__ = (
        UniqueConstraint("site_id", "user_id", name="uq_site_member_user"),
        UniqueConstraint("site_id", "email", name="uq_site_member_email"),
    )
    id = Column(Integer, primary_key=True)
    site_id = Column(Integer, ForeignKey("sites.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    email = Column(String(254), nullable=False, index=True)
    role = Column(String(20), nullable=False, default="content")
    status = Column(String(20), nullable=False, default="pending", index=True)  # pending|active
    token_hash = Column(String(64), nullable=True)
    invited_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ApiKey(Base):
    """M8a scoped API key (hash only; raw shown once at creation)."""
    __tablename__ = "api_keys"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(80), nullable=False, default="")
    key_prefix = Column(String(16), nullable=False, default="", index=True)
    key_hash = Column(String(64), unique=True, nullable=False)
    scopes = Column(Text, default='["read"]')  # JSON list: read|write
    last_used_at = Column(DateTime(timezone=True), nullable=True)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class WebhookEndpoint(Base):
    __tablename__ = "webhook_endpoints"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    url = Column(String(500), nullable=False)
    events = Column(Text, default="[]")  # JSON list of event types or ["*"]
    secret = Column(String(64), nullable=False, default="")
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class WebhookDelivery(Base):
    __tablename__ = "webhook_deliveries"
    id = Column(Integer, primary_key=True)
    endpoint_id = Column(Integer, ForeignKey("webhook_endpoints.id"), nullable=False, index=True)
    event_type = Column(String(60), nullable=False, default="")
    payload = Column(Text, default="")
    status = Column(String(20), nullable=False, default="failed")  # sent|failed
    response_code = Column(Integer, nullable=True)
    error = Column(String(200), default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)


class CustomDomain(Base):
    """M3 custom domain attached to a site. status: pending|active|failed.
    Activation requires the DNS TXT proof token (_oxy-verify.<domain>)."""
    __tablename__ = "custom_domains"
    id = Column(Integer, primary_key=True)
    site_id = Column(Integer, ForeignKey("sites.id"), nullable=False, index=True)
    domain = Column(String(253), unique=True, nullable=False, index=True)
    status = Column(String(20), nullable=False, default="pending", index=True)
    token = Column(String(64), nullable=False, default="")
    verified_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class BlogPost(Base):
    """CMS-lite blog post. Published posts render as post-<slug>.html pages
    at publish time (served by the existing /site/<sub>/<page> route)."""
    __tablename__ = "blog_posts"
    __table_args__ = (UniqueConstraint("site_id", "slug", name="uq_blog_site_slug"),)
    id = Column(Integer, primary_key=True)
    site_id = Column(Integer, ForeignKey("sites.id"), nullable=False, index=True)
    slug = Column(String(120), nullable=False, default="")
    title = Column(String(200), nullable=False, default="")
    body = Column(Text, default="")
    cover_media_id = Column(Integer, ForeignKey("media.id"), nullable=True)
    status = Column(String(20), nullable=False, default="draft", index=True)  # draft|published
    published_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class DiscountCode(Base):
    """Shop discount: kind percent (value=1..100) or fixed BDT amount."""
    __tablename__ = "discount_codes"
    __table_args__ = (UniqueConstraint("site_id", "code", name="uq_discount_site_code"),)
    id = Column(Integer, primary_key=True)
    site_id = Column(Integer, ForeignKey("sites.id"), nullable=False, index=True)
    code = Column(String(40), nullable=False)
    kind = Column(String(20), nullable=False, default="percent")  # percent|fixed
    value = Column(Integer, nullable=False, default=0)
    min_subtotal_bdt = Column(Integer, nullable=True)
    max_uses = Column(Integer, nullable=True)
    used_count = Column(Integer, nullable=False, default=0)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class PaymentOrder(Base):
    __tablename__ = "payment_orders"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    plan_id = Column(Integer, ForeignKey("plans.id"), nullable=False)
    amount_bdt = Column(Integer, nullable=False)
    method = Column(String(40), default="manual_bkash")
    txn_id = Column(String(120), default="")
    status = Column(String(30), default="pending", nullable=False)  # pending|verified|rejected
    created_at = Column(DateTime(timezone=True), default=utcnow)
    # Wave 3 manual-payment correctness
    reject_reason = Column(Text, default="")
    verified_at = Column(DateTime(timezone=True), nullable=True)
    rejected_at = Column(DateTime(timezone=True), nullable=True)
    period = Column(String(20), default="monthly", nullable=False)  # monthly|yearly (Phase 4.4)


class Ticket(Base):
    __tablename__ = "tickets"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    subject = Column(String(200), nullable=False)
    message = Column(Text, default="")
    status = Column(String(30), default="open", nullable=False)  # open|pending|resolved|closed
    created_at = Column(DateTime(timezone=True), default=utcnow)
    # Wave 3 tickets v2
    category = Column(String(30), default="other")
    priority = Column(String(30), default="normal")
    assignee_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    first_response_at = Column(DateTime(timezone=True), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)


class Media(Base):
    __tablename__ = "media"
    id = Column(Integer, primary_key=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    stored_name = Column(String(255), nullable=False)
    original_name = Column(String(255), default="")
    content_type = Column(String(80), default="application/octet-stream")
    size_bytes = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    # Wave 2 media hardening
    public_id = Column(String(12), unique=True, index=True, nullable=True)
    alt_text = Column(Text, default="")
    thumb_name = Column(String(255), default="")


class TicketReply(Base):
    __tablename__ = "ticket_replies"
    id = Column(Integer, primary_key=True)
    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=False, index=True)
    author_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    author_role = Column(String(30), default="user")
    message = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    is_internal = Column(Boolean, default=False, nullable=False)


class PaymentSession(Base):
    __tablename__ = "payment_sessions"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    plan_id = Column(Integer, ForeignKey("plans.id"), nullable=False)
    gateway = Column(String(20), nullable=False)  # sslcommerz|stripe|paddle
    session_id = Column(String(120), unique=True, index=True, nullable=False)  # gateway's session/transaction id
    amount = Column(Integer, nullable=False)  # BDT major units (499), USD cents (900); normalised per gateway
    currency = Column(String(3), default="BDT")
    period = Column(String(20), default="monthly", nullable=False)  # monthly|yearly (Phase 4.4)
    status = Column(String(30), default="initiated", nullable=False)  # initiated|paid|failed|expired
    gateway_response = Column(Text, default="")  # raw response for debugging
    created_at = Column(DateTime(timezone=True), default=utcnow)
    paid_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)


class WebhookEvent(Base):
    __tablename__ = "webhook_events"
    id = Column(Integer, primary_key=True)
    gateway = Column(String(20), nullable=False)
    event_id = Column(String(120), unique=True, index=True, nullable=False)  # idempotency key
    event_type = Column(String(50), nullable=False)
    payload = Column(Text, nullable=False)
    processed = Column(Boolean, default=False)
    error = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)
    processed_at = Column(DateTime(timezone=True), nullable=True)


class Subscription(Base):
    __tablename__ = "subscriptions"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, unique=True)
    plan_id = Column(Integer, ForeignKey("plans.id"), nullable=False)
    gateway = Column(String(20), nullable=False)
    gateway_subscription_id = Column(String(120), unique=True, index=True, nullable=True)
    status = Column(String(30), default="active", nullable=False)  # active|past_due|canceled|expired
    period = Column(String(20), default="monthly", nullable=False)  # monthly|yearly (Phase 4.4)
    current_period_start = Column(DateTime(timezone=True), default=utcnow)
    current_period_end = Column(DateTime(timezone=True), nullable=False)
    canceled_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="subscription")


class Translation(Base):
    """Cache for auto-translated customer site text (Phase 3)."""
    __tablename__ = "translations"
    __table_args__ = (
        UniqueConstraint("source_hash", "source_lang", "target_lang", name="uq_translation_cache"),
    )
    id = Column(Integer, primary_key=True)
    source_hash = Column(String(64), index=True, nullable=False)
    source_lang = Column(String(5), nullable=False)
    target_lang = Column(String(5), nullable=False)
    text = Column(Text, default="")
    provider = Column(String(40), default="none")
    created_at = Column(DateTime(timezone=True), default=utcnow)


class ContactMessage(Base):
    """Public contact-form submissions (Phase 4) + per-site lead forms.

    Platform contact submissions keep site_id NULL and kind "contact".
    Appointment/waitlist sections on published customer sites post with
    site_id + kind set (migration 0013) and land in the site owner's inbox.
    """
    __tablename__ = "contact_messages"
    id = Column(Integer, primary_key=True)
    site_id = Column(Integer, ForeignKey("sites.id"), nullable=True, index=True)
    kind = Column(String(30), default="contact", nullable=False)  # contact|appointment|waitlist
    name = Column(String(200), default="")
    email = Column(String(255), default="")
    phone = Column(String(60), default="")
    preferred_at = Column(String(120), default="")
    subject = Column(String(300), default="")
    message = Column(Text, default="")
    ip_address = Column(String(64), default="")
    status = Column(String(30), default="new")  # new|read|done
    created_at = Column(DateTime(timezone=True), default=utcnow)


class RefreshSession(Base):
    """Wave 2 (D4): rotating refresh-token families."""
    __tablename__ = "refresh_sessions"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    family_id = Column(String(64), nullable=False, index=True)
    token_hash = Column(String(64), unique=True, index=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    last_used_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    ip_prefix = Column(String(32), default="")
    user_agent = Column(String(200), default="")


class AuthToken(Base):
    """Single-use verify-email / reset-password tokens (hashed)."""
    __tablename__ = "auth_tokens"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    purpose = Column(String(30), nullable=False)
    token_hash = Column(String(64), unique=True, index=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    """Append-only audit log (Wave 2.7). No update/delete endpoints."""
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True)
    actor_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    action = Column(String(120), nullable=False, index=True)
    target_type = Column(String(60), default="")
    target_id = Column(String(120), default="")
    ip_prefix = Column(String(32), default="")
    meta = Column(Text, default="{}")
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True)


class SecurityEvent(Base):
    __tablename__ = "security_events"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    event_type = Column(String(120), nullable=False, index=True)
    ip_prefix = Column(String(32), default="")
    meta = Column(Text, default="{}")
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True)


# ---------- Wave 3 ----------
class Invoice(Base):
    __tablename__ = "invoices"
    id = Column(Integer, primary_key=True)
    number = Column(String(20), unique=True, index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    plan_id = Column(Integer, ForeignKey("plans.id"), nullable=False)
    amount_minor = Column(Integer, nullable=False)
    currency = Column(String(3), default="BDT")
    period = Column(String(20), default="monthly", nullable=False)  # monthly|yearly (Phase 4.4)
    method = Column(String(40), default="manual")
    gateway = Column(String(20), default="")
    status = Column(String(30), default="paid")
    issued_at = Column(DateTime(timezone=True), default=utcnow)
    source_type = Column(String(40), default="")
    source_id = Column(Integer, nullable=True)
    company_snapshot = Column(Text, default="{}")
    created_at = Column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (UniqueConstraint("source_type", "source_id", name="uq_invoice_source"),)


class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    type = Column(String(60), nullable=False)
    params = Column(Text, default="{}")  # keys+params only, never rendered text
    dedupe_key = Column(String(200), unique=True, nullable=True)
    read_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True)


class SiteStatDaily(Base):
    __tablename__ = "site_stats_daily"
    id = Column(Integer, primary_key=True)
    site_id = Column(Integer, ForeignKey("sites.id"), nullable=False, index=True)
    day = Column(Date, nullable=False)
    views = Column(Integer, default=0)
    uniques = Column(Integer, default=0)
    bots = Column(Integer, default=0)
    referrers = Column(Text, default="{}")
    devices = Column(Text, default="{}")
    __table_args__ = (UniqueConstraint("site_id", "day", name="uq_site_stat_day"),)


class VisitorHash(Base):
    __tablename__ = "visitor_hashes"
    id = Column(Integer, primary_key=True)
    site_id = Column(Integer, ForeignKey("sites.id"), nullable=False, index=True)
    day = Column(Date, nullable=False)
    hash = Column(String(64), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (UniqueConstraint("site_id", "day", "hash", name="uq_visitor"),)


class SiteVersion(Base):
    __tablename__ = "site_versions"
    id = Column(Integer, primary_key=True)
    site_id = Column(Integer, ForeignKey("sites.id"), nullable=False, index=True)
    version = Column(Integer, nullable=False)
    snapshot = Column(Text, default="{}")
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class JobRun(Base):
    __tablename__ = "job_runs"
    id = Column(Integer, primary_key=True)
    job_name = Column(String(80), index=True)
    started_at = Column(DateTime(timezone=True), default=utcnow)
    finished_at = Column(DateTime(timezone=True), nullable=True)
    status = Column(String(30), default="running")
    counts = Column(Text, default="{}")
    error = Column(Text, default="")


class JobLock(Base):
    __tablename__ = "job_locks"
    name = Column(String(80), primary_key=True)
    locked_by = Column(String(120), default="")
    locked_until = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow)


class ActivityEvent(Base):
    __tablename__ = "activity_events"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    type = Column(String(60), nullable=False)
    meta = Column(Text, default="{}")
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True)


class Announcement(Base):
    __tablename__ = "announcements"
    id = Column(Integer, primary_key=True)
    text = Column(Text, default="")
    severity = Column(String(20), default="info")
    start_at = Column(DateTime(timezone=True), nullable=True)
    end_at = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class CannedReply(Base):
    __tablename__ = "canned_replies"
    id = Column(Integer, primary_key=True)
    title = Column(String(160), default="")
    body = Column(Text, default="")
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow)
