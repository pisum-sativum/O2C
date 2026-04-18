from datetime import datetime, timedelta
from typing import List, Tuple
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import (
    Customer,
    Delivery,
    DeliveryStatus,
    Invoice,
    InvoiceStatus,
    JournalEntry,
    OrderItem,
    OrderStatus,
    Payment,
    Product,
    SalesOrder,
)
from app.settings import settings
from app.utils import generate_doc_no, round2


def _sum_open_order_amount_for_customer(db: Session, customer_id: int) -> float:
    amount = (
        db.query(func.coalesce(func.sum(SalesOrder.total_amount), 0.0))
        .filter(
            SalesOrder.customer_id == customer_id,
            SalesOrder.status.in_(
                [OrderStatus.CREATED, OrderStatus.CONFIRMED, OrderStatus.SHIPPED, OrderStatus.INVOICED]
            ),
        )
        .scalar()
    )
    return float(amount or 0.0)


def perform_credit_check(db: Session, customer: Customer, candidate_amount: float) -> Tuple[bool, str]:
    open_exposure = _sum_open_order_amount_for_customer(db, customer.id)
    projected = open_exposure + candidate_amount
    if projected > customer.credit_limit:
        return False, (
            f"Credit limit exceeded. Limit={customer.credit_limit}, "
            f"OpenExposure={round2(open_exposure)}, Projected={round2(projected)}"
        )
    return True, "OK"


def atp_check(products_and_qty: List[Tuple[Product, int]]) -> Tuple[bool, str]:
    insuff = []
    for product, qty in products_and_qty:
        if product.stock_qty < qty:
            insuff.append(f"{product.sku} requested={qty}, available={product.stock_qty}")
    if insuff:
        return False, " ; ".join(insuff)
    return True, "OK"


def tax_breakup(customer_state: str):
    if settings.tax_type == "inter_state":
        return 0.0, 0.0, settings.igst_rate
    return settings.cgst_rate, settings.sgst_rate, 0.0


def compute_order_totals(subtotal: float, discount_pct: float, customer_state: str):
    discount_amt = subtotal * (discount_pct / 100)
    taxable = subtotal - discount_amt
    cgst, sgst, igst = tax_breakup(customer_state)
    tax_amt = taxable * (cgst + sgst + igst)
    total = taxable + tax_amt
    return round2(taxable), round2(tax_amt), round2(total), cgst, sgst, igst


def compute_order_health_score(customer: Customer, total_amount: float, atp_ok: bool) -> float:
    score = 100.0
    utilization = 0 if customer.credit_limit == 0 else min(total_amount / customer.credit_limit, 1.5)
    score -= utilization * 35
    if customer.payment_terms_days > 45:
        score -= 15
    if not atp_ok:
        score -= 40
    return round2(max(0, min(100, score)))


def predictive_payment_delay_risk(order: SalesOrder, customer: Customer) -> str:
    if customer.payment_terms_days > 45 or order.total_amount > (0.5 * customer.credit_limit):
        return "HIGH"
    if customer.payment_terms_days > 30:
        return "MEDIUM"
    return "LOW"


def _next_seq(db: Session, model, id_col) -> int:
    max_id = db.query(func.max(id_col)).select_from(model).scalar()
    return int(max_id or 0) + 1


def create_journal_entry(db: Session, ref_type: str, ref_id: int, account: str, dr: float, cr: float, narration: str):
    entry = JournalEntry(
        ref_type=ref_type,
        ref_id=ref_id,
        entry_no=f"JE-{datetime.utcnow().strftime('%Y%m%d')}-{uuid4().hex[:8].upper()}",
        account=account,
        dr_amount=round2(dr),
        cr_amount=round2(cr),
        narration=narration,
    )
    db.add(entry)


def post_pgi_entries(db: Session, order: SalesOrder):
    estimated_cogs = round2(order.taxable_amount * 0.65)
    create_journal_entry(db, "PGI", order.id, "COGS", estimated_cogs, 0.0, f"COGS for order {order.order_no}")
    create_journal_entry(
        db,
        "PGI",
        order.id,
        "Inventory",
        0.0,
        estimated_cogs,
        f"Inventory reduction for order {order.order_no}",
    )


def post_invoice_entries(db: Session, invoice: Invoice, order: SalesOrder, customer: Customer):
    cgst, sgst, igst = tax_breakup(customer.state)
    taxable = order.taxable_amount
    cgst_amt = round2(taxable * cgst)
    sgst_amt = round2(taxable * sgst)
    igst_amt = round2(taxable * igst)

    create_journal_entry(
        db,
        "INVOICE",
        invoice.id,
        "Accounts Receivable",
        invoice.amount,
        0.0,
        f"AR for invoice {invoice.invoice_no}",
    )
    create_journal_entry(
        db,
        "INVOICE",
        invoice.id,
        "Revenue",
        0.0,
        taxable,
        f"Revenue for invoice {invoice.invoice_no}",
    )
    if cgst_amt > 0:
        create_journal_entry(db, "INVOICE", invoice.id, "Output CGST", 0.0, cgst_amt, "GST liability")
    if sgst_amt > 0:
        create_journal_entry(db, "INVOICE", invoice.id, "Output SGST", 0.0, sgst_amt, "GST liability")
    if igst_amt > 0:
        create_journal_entry(db, "INVOICE", invoice.id, "Output IGST", 0.0, igst_amt, "GST liability")


def post_payment_entries(db: Session, payment: Payment, invoice: Invoice):
    create_journal_entry(
        db,
        "PAYMENT",
        payment.id,
        "Bank",
        payment.amount,
        0.0,
        f"Payment receipt {payment.payment_no}",
    )
    create_journal_entry(
        db,
        "PAYMENT",
        payment.id,
        "Accounts Receivable",
        0.0,
        payment.amount,
        f"AR cleared for invoice {invoice.invoice_no}",
    )


def validate_status_transition(current: OrderStatus, target: OrderStatus):
    valid = {
        OrderStatus.CREATED: [OrderStatus.CONFIRMED, OrderStatus.BLOCKED_CREDIT],
        OrderStatus.CONFIRMED: [OrderStatus.SHIPPED],
        OrderStatus.SHIPPED: [OrderStatus.INVOICED],
        OrderStatus.INVOICED: [OrderStatus.PAID],
        OrderStatus.PAID: [],
        OrderStatus.BLOCKED_CREDIT: [],
    }
    if target not in valid[current]:
        raise HTTPException(
            status_code=409,
            detail=f"Invalid status transition: {current} -> {target}",
        )


def compute_kpis(db: Session):
    orders = db.query(SalesOrder).all()
    invoices = db.query(Invoice).all()
    deliveries = db.query(Delivery).all()

    if orders:
        processing_hours = []
        for o in orders:
            if o.paid_at:
                processing_hours.append((o.paid_at - o.created_at).total_seconds() / 3600)
        order_processing_time = round2(sum(processing_hours) / len(processing_hours)) if processing_hours else 0.0
    else:
        order_processing_time = 0.0

    invoice_error_rate = round2((len([i for i in invoices if i.amount <= 0]) / len(invoices)) * 100) if invoices else 0.0

    cleared_days = []
    for inv in invoices:
        if inv.cleared_at and inv.posted_at:
            cleared_days.append((inv.cleared_at - inv.posted_at).days)
    dso_days = round2(sum(cleared_days) / len(cleared_days)) if cleared_days else 0.0

    on_time = 0
    for d in deliveries:
        if d.pgi_posted_at and (d.pgi_posted_at - d.created_at) <= timedelta(days=2):
            on_time += 1
    on_time_delivery = round2((on_time / len(deliveries)) * 100) if deliveries else 0.0

    revenue = round2(sum(inv.amount for inv in invoices if inv.status in [InvoiceStatus.POSTED, InvoiceStatus.CLEARED]))

    return {
        "order_processing_time_hours": order_processing_time,
        "invoice_error_rate_pct": invoice_error_rate,
        "dso_days": dso_days,
        "on_time_delivery_pct": on_time_delivery,
        "total_revenue": revenue,
    }
