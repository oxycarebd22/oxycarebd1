from pydantic import BaseModel, Field

TEMPLATES = {"business", "portfolio", "shop", "landing"}
ROLES = {"user", "employee", "regional_manager", "content_editor", "admin", "super_admin"}


class RegisterIn(BaseModel):
    name: str = Field(min_length=2)
    email: str
    password: str = Field(min_length=8)


class LoginIn(BaseModel):
    email: str
    password: str


class SiteIn(BaseModel):
    name: str = Field(min_length=2)
    subdomain: str = Field(min_length=3, max_length=63)
    template: str = "business"
    title: str = ""
    hero_text: str = ""
    color: str = "#2563eb"
    hero_image_id: int | None = None
    logo_image_id: int | None = None
    source_lang: str = "en"
    title_en: str | None = None
    hero_text_en: str | None = None
    title_bn: str | None = None
    hero_text_bn: str | None = None


class SiteUpdateIn(BaseModel):
    name: str | None = None
    template: str | None = None
    title: str | None = None
    hero_text: str | None = None
    color: str | None = None
    hero_image_id: int | None = None
    logo_image_id: int | None = None
    source_lang: str | None = None
    title_en: str | None = None
    hero_text_en: str | None = None
    title_bn: str | None = None
    hero_text_bn: str | None = None


class UserUpdateIn(BaseModel):
    role: str | None = None
    status: str | None = None
    plan_id: int | None = None


class EmployeeCreateIn(BaseModel):
    name: str = Field(min_length=2)
    email: str
    password: str = Field(min_length=8)


class ReplyIn(BaseModel):
    message: str = Field(min_length=1)
    is_internal: bool = False


class PlanIn(BaseModel):
    name: str
    price_bdt: int = 0
    price_usd: int = 0
    max_sites: int = 1
    storage_mb: int = 100
    custom_domain: str = "no"


class PaymentIn(BaseModel):
    plan_id: int
    txn_id: str = ""
    method: str = "manual_bkash"
    period: str = "monthly"  # monthly|yearly (Phase 4.4; yearly = 10x monthly)


class TicketIn(BaseModel):
    subject: str = Field(min_length=3)
    message: str = ""
    category: str = "other"
    priority: str = "normal"


class CheckoutIn(BaseModel):
    plan_id: int
    gateway: str  # sslcommerz|stripe|paddle
    currency: str = "BDT"  # BDT|USD
    period: str = "monthly"  # monthly|yearly (Phase 4.4; yearly = 10x monthly)


class InvoiceOut(BaseModel):
    id: int
    user_id: int
    plan_name: str
    amount: int
    currency: str
    gateway: str
    status: str
    created_at: str
    paid_at: str | None = None


class ProductIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    slug: str | None = Field(default=None, max_length=200)
    description: str = ""
    price_bdt: int = Field(default=0, ge=0)
    compare_at_bdt: int | None = Field(default=None, ge=0)
    stock_qty: int | None = Field(default=None, ge=0)
    status: str = "draft"  # draft|active|archived
    image_media_id: int | None = None
    sort_order: int = 0


class ProductUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    slug: str | None = Field(default=None, max_length=200)
    description: str | None = None
    price_bdt: int | None = Field(default=None, ge=0)
    compare_at_bdt: int | None = Field(default=None, ge=0)
    stock_qty: int | None = Field(default=None, ge=0)
    status: str | None = None
    image_media_id: int | None = None
    sort_order: int | None = None


class VariantIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    sku: str = Field(default="", max_length=64)
    price_bdt: int | None = Field(default=None, ge=0)
    stock_qty: int | None = Field(default=None, ge=0)
    sort_order: int = 0


class VariantUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    sku: str | None = Field(default=None, max_length=64)
    price_bdt: int | None = Field(default=None, ge=0)
    stock_qty: int | None = Field(default=None, ge=0)
    sort_order: int | None = None


class CollectionIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    slug: str | None = Field(default=None, max_length=120)
    description: str = ""
    sort_order: int = 0


class CollectionUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    slug: str | None = Field(default=None, max_length=120)
    description: str | None = None
    sort_order: int | None = None


class AssignProductIn(BaseModel):
    product_id: int


class OrderItemIn(BaseModel):
    product_id: int
    variant_id: int | None = None
    qty: int = Field(default=1, ge=1, le=99)


class OrderCreateIn(BaseModel):
    customer_name: str = Field(min_length=2, max_length=120)
    customer_phone: str = Field(min_length=6, max_length=25)
    customer_address: str = ""
    delivery_type: str = "delivery"  # delivery|pickup
    items: list[OrderItemIn] = Field(min_length=1, max_length=50)
    discount_code: str = ""
    note: str = ""


class OrderStatusIn(BaseModel):
    status: str  # pending|confirmed|delivered|cancelled


class PostIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    slug: str | None = Field(default=None, max_length=120)
    body: str = ""
    cover_media_id: int | None = None
    status: str = "draft"  # draft|published


class PostUpdateIn(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    slug: str | None = Field(default=None, max_length=120)
    body: str | None = None
    cover_media_id: int | None = None
    status: str | None = None


class DiscountIn(BaseModel):
    code: str = Field(min_length=3, max_length=40)
    kind: str = "percent"  # percent|fixed
    value: int = Field(ge=1)
    min_subtotal_bdt: int | None = Field(default=None, ge=0)
    max_uses: int | None = Field(default=None, ge=1)
    expires_at: str | None = None  # ISO datetime
    is_active: bool = True


class DiscountUpdateIn(BaseModel):
    code: str | None = Field(default=None, min_length=3, max_length=40)
    kind: str | None = None
    value: int | None = Field(default=None, ge=1)
    min_subtotal_bdt: int | None = Field(default=None, ge=0)
    max_uses: int | None = Field(default=None, ge=1)
    expires_at: str | None = None
    is_active: bool | None = None


class ContactIn(BaseModel):
    name: str = ""
    email: str = ""
    subject: str = ""
    message: str = ""
    website: str = ""  # honeypot: real users never fill this


class LeadIn(BaseModel):
    """Published-site appointment/waitlist form submission."""
    kind: str = ""  # appointment|waitlist (must match a visible section)
    name: str = ""
    email: str = ""
    phone: str = ""
    preferred_at: str = ""
    message: str = ""
    website: str = ""  # honeypot: real users never fill this
