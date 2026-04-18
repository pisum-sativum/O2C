from datetime import datetime

from app.celery_app import celery_app
from app.database import SessionLocal
from app.business import post_invoice_entries, post_pgi_entries, validate_status_transition
from app.models import (
    Delivery,
    DeliveryStatus,
    Invoice,
    InvoiceStatus,
    OrderStatus,
    Product,
    SalesOrder,
)
from app.utils import generate_doc_no


@celery_app.task
def mark_analytics_refresh(order_id: int):
    db = SessionLocal()
    try:
        order = db.query(SalesOrder).filter(SalesOrder.id == order_id).first()
        if order:
            order.blocked_reason = (order.blocked_reason or "") + f" | AnalyticsRefreshed@{datetime.utcnow().isoformat()}"
            db.commit()
    finally:
        db.close()


@celery_app.task
def auto_process_order(order_id: int):
    db = SessionLocal()
    try:
        order = db.query(SalesOrder).filter(SalesOrder.id == order_id).first()
        if not order or order.status != OrderStatus.CONFIRMED:
            return {"status": "skipped", "reason": "order_not_confirmed_or_missing"}

        if not order.delivery:
            seq_d = (db.query(Delivery.id).count() or 0) + 1
            delivery = Delivery(delivery_no=generate_doc_no("DL", seq_d), order_id=order.id, status=DeliveryStatus.CREATED)
            db.add(delivery)
            db.flush()
        else:
            delivery = order.delivery

        if delivery.status != DeliveryStatus.PGI_POSTED:
            for item in order.items:
                product = db.query(Product).filter(Product.id == item.product_id).first()
                if not product or product.stock_qty < item.quantity:
                    return {"status": "failed", "reason": "insufficient_stock"}
                product.stock_qty -= item.quantity

            delivery.status = DeliveryStatus.PGI_POSTED
            delivery.pgi_posted_at = datetime.utcnow()
            validate_status_transition(order.status, OrderStatus.SHIPPED)
            order.status = OrderStatus.SHIPPED
            order.shipped_at = datetime.utcnow()
            post_pgi_entries(db, order)

        if not order.invoice:
            seq_i = (db.query(Invoice.id).count() or 0) + 1
            invoice = Invoice(
                invoice_no=generate_doc_no("INV", seq_i),
                order_id=order.id,
                delivery_id=delivery.id,
                status=InvoiceStatus.POSTED,
                due_date=datetime.utcnow(),
                amount=order.total_amount,
                tax_amount=order.tax_amount,
                posted_at=datetime.utcnow(),
            )
            db.add(invoice)
            db.flush()
            validate_status_transition(order.status, OrderStatus.INVOICED)
            order.status = OrderStatus.INVOICED
            order.invoiced_at = datetime.utcnow()
            post_invoice_entries(db, invoice, order, order.customer)

        db.commit()
        return {"status": "success", "order_id": order_id}
    finally:
        db.close()
