"""Canonical money representation (Wave 1, D5-ready).

`amount_minor` + `currency`: BDT in paisa, USD in cents. Conversions only
at gateway/display edges. Legacy columns (Plan.price_bdt major units,
price_usd cents, PaymentSession.amount) are bridged by `from_plan` /
`to_gateway_amount` until Wave 3 unifies invoices.
"""
from dataclasses import dataclass

GATEWAY_CURRENCY = {"sslcommerz": "BDT", "stripe": "USD", "paddle": "USD"}
CURRENCIES = {"BDT", "USD"}


@dataclass(frozen=True)
class Money:
    amount_minor: int
    currency: str

    def __post_init__(self):
        object.__setattr__(self, "currency", (self.currency or "BDT").upper())
        if self.currency not in CURRENCIES:
            raise ValueError(f"Unsupported currency: {self.currency}")
        object.__setattr__(self, "amount_minor", int(self.amount_minor))

    @classmethod
    def from_plan(cls, plan, currency: str) -> "Money":
        cur = (currency or "BDT").upper()
        if cur == "USD":
            return cls(int(getattr(plan, "price_usd", 0) or 0), "USD")  # already cents
        return cls(int(getattr(plan, "price_bdt", 0) or 0) * 100, "BDT")  # major -> paisa

    @classmethod
    def from_bdt_major(cls, amount_major: int) -> "Money":
        return cls(int(amount_major) * 100, "BDT")

    @classmethod
    def from_usd_cents(cls, cents: int) -> "Money":
        return cls(int(cents), "USD")

    def to_gateway_amount(self, gateway: str) -> int:
        """Amount in the gateway's native unit: SSLCommerz major, Stripe cents."""
        gw = (gateway or "").lower()
        expected = GATEWAY_CURRENCY.get(gw)
        if expected is None:
            raise ValueError(f"Unknown gateway: {gateway}")
        if expected != self.currency:
            raise ValueError(f"{gateway} only supports {expected}; got {self.currency}")
        if self.currency == "BDT":
            return self.amount_minor // 100
        return self.amount_minor

    def format(self, locale: str = "en-US") -> str:
        if self.currency == "USD":
            return f"${self.amount_minor / 100:,.2f}"
        return f"৳{self.amount_minor // 100:,}"

    def __str__(self) -> str:
        return self.format()
