from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.models import DeliveryStatus, InvoiceStatus, OrderStatus


class CustomerCreate(BaseModel):
    code: str = Field(min_length=2, max_length=30)
    name: str = Field(min_length=2, max_length=120)
    state: str = Field(min_length=2, max_length=80)
    credit_limit: float = Field(ge=0)
    payment_terms_days: int = Field(ge=1, le=180)
    email: Optional[EmailStr] = None


class CustomerOut(BaseModel):
    id: int
    code: str
    name: str
    state: str
    credit_limit: float
    payment_terms_days: int
    email: Optional[str]
    is_active: bool

    class Config:
        from_attributes = True


class ProductCreate(BaseModel):
    sku: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    unit_price: float = Field(gt=0)
    stock_qty: int = Field(ge=0)
    reorder_level: int = Field(ge=0)


class ProductOut(BaseModel):
    id: int
    sku: str
    name: str
    unit_price: float
    stock_qty: int
    reorder_level: int
    is_active: bool

    class Config:
        from_attributes = True


class OrderItemCreate(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)


class SalesOrderCreate(BaseModel):
    customer_id: int
    discount_pct: float = Field(ge=0, le=60)
    items: List[OrderItemCreate]

    @field_validator("items")
    @classmethod
    def validate_items_not_empty(cls, value):
        if not value:
            raise ValueError("At least one item is required")
        return value


class OrderItemOut(BaseModel):
    id: int
    product_id: int
    quantity: int
    unit_price: float
    line_total: float

    class Config:
        from_attributes = True


class SalesOrderOut(BaseModel):
    id: int
    order_no: str
    customer_id: int
    status: OrderStatus
    subtotal: float
    discount_pct: float
    taxable_amount: float
    tax_amount: float
    total_amount: float
    health_score: float
    blocked_reason: Optional[str]
    items: List[OrderItemOut]
    created_at: datetime

    class Config:
        from_attributes = True


class DeliveryCreate(BaseModel):
    order_id: int


class DeliveryOut(BaseModel):
    id: int
    delivery_no: str
    order_id: int
    status: DeliveryStatus
    created_at: datetime
    pgi_posted_at: Optional[datetime]

    class Config:
        from_attributes = True


class InvoiceCreate(BaseModel):
    order_id: int


class InvoiceOut(BaseModel):
    id: int
    invoice_no: str
    order_id: int
    delivery_id: int
    status: InvoiceStatus
    due_date: datetime
    amount: float
    tax_amount: float
    created_at: datetime

    class Config:
        from_attributes = True


class PaymentCreate(BaseModel):
    invoice_id: int
    amount: float = Field(gt=0)
    payment_mode: str = Field(default="BANK_TRANSFER", min_length=3, max_length=30)


class PaymentOut(BaseModel):
    id: int
    payment_no: str
    invoice_id: int
    amount: float
    payment_mode: str
    payment_date: datetime

    class Config:
        from_attributes = True


class KPIOut(BaseModel):
    order_processing_time_hours: float
    invoice_error_rate_pct: float
    dso_days: float
    on_time_delivery_pct: float
    total_revenue: float


class JournalEntryOut(BaseModel):
    entry_no: str
    ref_type: str
    ref_id: int
    account: str
    dr_amount: float
    cr_amount: float
    narration: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True
