from pydantic import BaseModel, Field

TEMPLATES = {"business", "portfolio", "shop", "landing"}
ROLES = {"user", "employee", "admin", "super_admin"}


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


class TicketIn(BaseModel):
    subject: str = Field(min_length=3)
    message: str = ""
    category: str = "other"
    priority: str = "normal"


class CheckoutIn(BaseModel):
    plan_id: int
    gateway: str  # sslcommerz|stripe|paddle
    currency: str = "BDT"  # BDT|USD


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


class ContactIn(BaseModel):
    name: str = ""
    email: str = ""
    subject: str = ""
    message: str = ""
    website: str = ""  # honeypot: real users never fill this
