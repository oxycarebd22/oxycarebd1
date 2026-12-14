from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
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
    role = Column(String(30), default="user", nullable=False)  # super_admin|admin|employee|user
    status = Column(String(30), default="active", nullable=False)  # active|suspended
    plan_id = Column(Integer, ForeignKey("plans.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    sites = relationship("Site", back_populates="owner")
    plan = relationship("Plan")


class Plan(Base):
    __tablename__ = "plans"
    id = Column(Integer, primary_key=True)
    name = Column(String(80), unique=True, nullable=False)
    price_bdt = Column(Integer, default=0)  # monthly, BDT
    max_sites = Column(Integer, default=1)
    storage_mb = Column(Integer, default=100)
    custom_domain = Column(String(10), default="no")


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
    status = Column(String(30), default="draft", nullable=False)  # draft|published|suspended
    created_at = Column(DateTime(timezone=True), default=utcnow)
    published_at = Column(DateTime(timezone=True), nullable=True)

    owner = relationship("User", back_populates="sites")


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


class Ticket(Base):
    __tablename__ = "tickets"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    subject = Column(String(200), nullable=False)
    message = Column(Text, default="")
    status = Column(String(30), default="open", nullable=False)  # open|closed
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Media(Base):
    __tablename__ = "media"
    id = Column(Integer, primary_key=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    stored_name = Column(String(255), nullable=False)
    original_name = Column(String(255), default="")
    content_type = Column(String(80), default="application/octet-stream")
    size_bytes = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class TicketReply(Base):
    __tablename__ = "ticket_replies"
    id = Column(Integer, primary_key=True)
    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=False, index=True)
    author_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    author_role = Column(String(30), default="user")
    message = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)
