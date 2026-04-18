import enum
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database import Base


class OrderStatus(str, enum.Enum):
    CREATED = "CREATED"
    CONFIRMED = "CONFIRMED"
    SHIPPED = "SHIPPED"
    INVOICED = "INVOICED"
    PAID = "PAID"
    BLOCKED_CREDIT = "BLOCKED_CREDIT"


class DeliveryStatus(str, enum.Enum):
    CREATED = "CREATED"
    PGI_POSTED = "PGI_POSTED"


class InvoiceStatus(str, enum.Enum):
    CREATED = "CREATED"
    POSTED = "POSTED"
    CLEARED = "CLEARED"


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(30), unique=True, index=True, nullable=False)
    name = Column(String(120), nullable=False)
    state = Column(String(80), nullable=False)
    credit_limit = Column(Float, nullable=False, default=0.0)
    payment_terms_days = Column(Integer, nullable=False, default=30)
    email = Column(String(120), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    orders = relationship("SalesOrder", back_populates="customer")


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    sku = Column(String(40), unique=True, index=True, nullable=False)
    name = Column(String(120), nullable=False)
    unit_price = Column(Float, nullable=False)
    stock_qty = Column(Integer, nullable=False, default=0)
    reorder_level = Column(Integer, nullable=False, default=10)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class SalesOrder(Base):
    __tablename__ = "sales_orders"

    id = Column(Integer, primary_key=True, index=True)
    order_no = Column(String(40), unique=True, index=True, nullable=False)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    status = Column(Enum(OrderStatus), default=OrderStatus.CREATED, nullable=False)
    subtotal = Column(Float, nullable=False, default=0.0)
    discount_pct = Column(Float, nullable=False, default=0.0)
    taxable_amount = Column(Float, nullable=False, default=0.0)
    tax_amount = Column(Float, nullable=False, default=0.0)
    total_amount = Column(Float, nullable=False, default=0.0)
    health_score = Column(Float, nullable=False, default=100.0)
    blocked_reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    confirmed_at = Column(DateTime, nullable=True)
    shipped_at = Column(DateTime, nullable=True)
    invoiced_at = Column(DateTime, nullable=True)
    paid_at = Column(DateTime, nullable=True)

    customer = relationship("Customer", back_populates="orders")
    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")
    delivery = relationship("Delivery", back_populates="order", uselist=False)
    invoice = relationship("Invoice", back_populates="order", uselist=False)


class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("sales_orders.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Float, nullable=False)
    line_total = Column(Float, nullable=False)

    order = relationship("SalesOrder", back_populates="items")
    product = relationship("Product")


class Delivery(Base):
    __tablename__ = "deliveries"

    id = Column(Integer, primary_key=True, index=True)
    delivery_no = Column(String(40), unique=True, index=True, nullable=False)
    order_id = Column(Integer, ForeignKey("sales_orders.id"), nullable=False)
    status = Column(Enum(DeliveryStatus), default=DeliveryStatus.CREATED, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    pgi_posted_at = Column(DateTime, nullable=True)

    order = relationship("SalesOrder", back_populates="delivery")


class Invoice(Base):
    __tablename__ = "invoices"

    id = Column(Integer, primary_key=True, index=True)
    invoice_no = Column(String(40), unique=True, index=True, nullable=False)
    order_id = Column(Integer, ForeignKey("sales_orders.id"), nullable=False)
    delivery_id = Column(Integer, ForeignKey("deliveries.id"), nullable=False)
    status = Column(Enum(InvoiceStatus), default=InvoiceStatus.CREATED, nullable=False)
    due_date = Column(DateTime, nullable=False)
    amount = Column(Float, nullable=False)
    tax_amount = Column(Float, nullable=False, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)
    posted_at = Column(DateTime, nullable=True)
    cleared_at = Column(DateTime, nullable=True)

    order = relationship("SalesOrder", back_populates="invoice")
    delivery = relationship("Delivery")
    payments = relationship("Payment", back_populates="invoice")


class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True)
    payment_no = Column(String(40), unique=True, index=True, nullable=False)
    invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=False)
    amount = Column(Float, nullable=False)
    payment_mode = Column(String(30), nullable=False, default="BANK_TRANSFER")
    payment_date = Column(DateTime, default=datetime.utcnow)
    is_clearing_entry = Column(Boolean, default=True)

    invoice = relationship("Invoice", back_populates="payments")


class JournalEntry(Base):
    __tablename__ = "journal_entries"

    id = Column(Integer, primary_key=True, index=True)
    ref_type = Column(String(30), nullable=False)  # INVOICE / PGI / PAYMENT
    ref_id = Column(Integer, nullable=False)
    entry_no = Column(String(40), unique=True, index=True, nullable=False)
    account = Column(String(80), nullable=False)
    dr_amount = Column(Float, nullable=False, default=0.0)
    cr_amount = Column(Float, nullable=False, default=0.0)
    narration = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
