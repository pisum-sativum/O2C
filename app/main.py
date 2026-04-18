from datetime import datetime, timedelta
from typing import List

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import tasks
from app.business import (
    atp_check,
    compute_kpis,
    compute_order_health_score,
    compute_order_totals,
    perform_credit_check,
    post_invoice_entries,
    post_payment_entries,
    post_pgi_entries,
    predictive_payment_delay_risk,
    validate_status_transition,
)
from app.database import Base, engine, get_db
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
from app.schemas import (
    CustomerCreate,
    CustomerOut,
    DeliveryCreate,
    DeliveryOut,
    InvoiceCreate,
    InvoiceOut,
    JournalEntryOut,
    KPIOut,
    PaymentCreate,
    PaymentOut,
    ProductCreate,
    ProductOut,
    SalesOrderCreate,
    SalesOrderOut,
)
from app.utils import generate_doc_no


Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="O2C ERP Simulator (SAP SD/FI + FastAPI)",
    description="End-to-end Order-to-Cash workflow with SD and FI simulation.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {
        "project": "Order-to-Cash ERP Simulator",
        "modules": ["Customer", "Product", "SalesOrder", "Delivery", "Invoice", "Payment", "Analytics"],
        "sap_mapping": {
            "XD01": "POST /customers",
            "VA01": "POST /orders",
            "VL01N": "POST /deliveries",
            "VL02N": "POST /deliveries/{delivery_id}/post-goods-issue",
            "VF01": "POST /invoices",
            "F-28": "POST /payments",
        },
    }


@app.post("/customers", response_model=CustomerOut, tags=["Customer"])
def create_customer(payload: CustomerCreate, db: Session = Depends(get_db)):
    existing = db.query(Customer).filter(Customer.code == payload.code).first()
    if existing:
        raise HTTPException(status_code=409, detail="Customer code already exists")
    customer = Customer(**payload.model_dump())
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


@app.get("/customers", response_model=List[CustomerOut], tags=["Customer"])
def list_customers(db: Session = Depends(get_db)):
    return db.query(Customer).order_by(Customer.id.desc()).all()


@app.post("/products", response_model=ProductOut, tags=["Product"])
def create_product(payload: ProductCreate, db: Session = Depends(get_db)):
    existing = db.query(Product).filter(Product.sku == payload.sku).first()
    if existing:
        raise HTTPException(status_code=409, detail="Product SKU already exists")
    product = Product(**payload.model_dump())
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@app.get("/products", response_model=List[ProductOut], tags=["Product"])
def list_products(db: Session = Depends(get_db)):
    return db.query(Product).order_by(Product.id.desc()).all()


@app.post("/orders", response_model=SalesOrderOut, tags=["SalesOrder"])
def create_order(payload: SalesOrderCreate, db: Session = Depends(get_db)):
    customer = db.query(Customer).filter(Customer.id == payload.customer_id, Customer.is_active.is_(True)).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found or inactive")

    products_and_qty = []
    subtotal = 0.0
    for item in payload.items:
        product = db.query(Product).filter(Product.id == item.product_id, Product.is_active.is_(True)).first()
        if not product:
            raise HTTPException(status_code=404, detail=f"Product {item.product_id} not found or inactive")
        products_and_qty.append((product, item.quantity))
        subtotal += product.unit_price * item.quantity

    atp_ok, atp_msg = atp_check(products_and_qty)

    taxable, tax_amount, total, _, _, _ = compute_order_totals(subtotal, payload.discount_pct, customer.state)
    credit_ok, credit_msg = perform_credit_check(db, customer, total)
    status = OrderStatus.CREATED
    blocked_reason = None
    if not credit_ok:
        status = OrderStatus.BLOCKED_CREDIT
        blocked_reason = credit_msg

    seq = (db.query(func.max(SalesOrder.id)).scalar() or 0) + 1
    order = SalesOrder(
        order_no=generate_doc_no("SO", seq),
        customer_id=customer.id,
        status=status,
        subtotal=round(subtotal, 2),
        discount_pct=payload.discount_pct,
        taxable_amount=taxable,
        tax_amount=tax_amount,
        total_amount=total,
        health_score=compute_order_health_score(customer, total, atp_ok),
        blocked_reason=blocked_reason if blocked_reason else (None if atp_ok else f"ATP: {atp_msg}"),
    )
    db.add(order)
    db.flush()

    for product, qty in products_and_qty:
        db.add(
            OrderItem(
                order_id=order.id,
                product_id=product.id,
                quantity=qty,
                unit_price=product.unit_price,
                line_total=round(product.unit_price * qty, 2),
            )
        )

    if credit_ok and atp_ok:
        validate_status_transition(order.status, OrderStatus.CONFIRMED) if order.status == OrderStatus.CREATED else None
        order.status = OrderStatus.CONFIRMED
        order.confirmed_at = datetime.utcnow()
    elif order.status == OrderStatus.CREATED and not atp_ok:
        order.blocked_reason = f"ATP failed: {atp_msg}"

    db.commit()
    db.refresh(order)

    try:
        tasks.celery_app.send_task("app.tasks.mark_analytics_refresh", args=[order.id])
    except Exception:
        pass
    return order


@app.get("/orders", response_model=List[SalesOrderOut], tags=["SalesOrder"])
def list_orders(db: Session = Depends(get_db)):
    return db.query(SalesOrder).order_by(SalesOrder.id.desc()).all()


@app.get("/orders/{order_id}/risk", tags=["SalesOrder"])
def order_payment_risk(order_id: int, db: Session = Depends(get_db)):
    order = db.query(SalesOrder).filter(SalesOrder.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    customer = order.customer
    return {
        "order_no": order.order_no,
        "customer": customer.code,
        "risk_level": predictive_payment_delay_risk(order, customer),
        "health_score": order.health_score,
    }


@app.post("/workflows/auto-process/{order_id}", tags=["Automation"])
def auto_process_workflow(order_id: int):
    try:
        task = tasks.celery_app.send_task("app.tasks.auto_process_order", args=[order_id])
        return {"message": "Auto-process workflow queued", "task_id": task.id, "order_id": order_id}
    except Exception:
        return {
            "message": "Queue unavailable, run worker/redis for async automation",
            "order_id": order_id,
            "status": "not_queued",
        }


@app.post("/deliveries", response_model=DeliveryOut, tags=["Delivery"])
def create_delivery(payload: DeliveryCreate, db: Session = Depends(get_db)):
    order = db.query(SalesOrder).filter(SalesOrder.id == payload.order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Sales order not found")
    if order.status != OrderStatus.CONFIRMED:
        raise HTTPException(status_code=409, detail="Order must be CONFIRMED before delivery")
    if order.delivery:
        raise HTTPException(status_code=409, detail="Delivery already exists for this order")

    for item in order.items:
        product = db.query(Product).filter(Product.id == item.product_id).first()
        if product.stock_qty < item.quantity:
            raise HTTPException(status_code=409, detail=f"Insufficient stock for SKU={product.sku}")

    seq = (db.query(func.max(Delivery.id)).scalar() or 0) + 1
    delivery = Delivery(delivery_no=generate_doc_no("DL", seq), order_id=order.id, status=DeliveryStatus.CREATED)
    db.add(delivery)
    db.commit()
    db.refresh(delivery)
    return delivery


@app.get("/deliveries", response_model=List[DeliveryOut], tags=["Delivery"])
def list_deliveries(db: Session = Depends(get_db)):
    return db.query(Delivery).order_by(Delivery.id.desc()).all()


@app.post("/deliveries/{delivery_id}/post-goods-issue", response_model=DeliveryOut, tags=["Delivery"])
def post_goods_issue(delivery_id: int, db: Session = Depends(get_db)):
    delivery = db.query(Delivery).filter(Delivery.id == delivery_id).first()
    if not delivery:
        raise HTTPException(status_code=404, detail="Delivery not found")
    if delivery.status == DeliveryStatus.PGI_POSTED:
        return delivery

    order = delivery.order
    if order.status != OrderStatus.CONFIRMED:
        raise HTTPException(status_code=409, detail="Order is not in CONFIRMED state")

    for item in order.items:
        product = db.query(Product).filter(Product.id == item.product_id).first()
        if product.stock_qty < item.quantity:
            raise HTTPException(status_code=409, detail=f"Insufficient stock during PGI for {product.sku}")
        product.stock_qty -= item.quantity

    delivery.status = DeliveryStatus.PGI_POSTED
    delivery.pgi_posted_at = datetime.utcnow()

    validate_status_transition(order.status, OrderStatus.SHIPPED)
    order.status = OrderStatus.SHIPPED
    order.shipped_at = datetime.utcnow()

    post_pgi_entries(db, order)
    db.commit()
    db.refresh(delivery)
    return delivery


@app.post("/invoices", response_model=InvoiceOut, tags=["Invoice"])
def create_invoice(payload: InvoiceCreate, db: Session = Depends(get_db)):
    order = db.query(SalesOrder).filter(SalesOrder.id == payload.order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status != OrderStatus.SHIPPED:
        raise HTTPException(status_code=409, detail="Order must be SHIPPED before invoicing")
    if not order.delivery or order.delivery.status != DeliveryStatus.PGI_POSTED:
        raise HTTPException(status_code=409, detail="PGI must be posted before invoice")
    if order.invoice:
        raise HTTPException(status_code=409, detail="Invoice already exists for this order")

    customer = order.customer
    seq = (db.query(func.max(Invoice.id)).scalar() or 0) + 1
    invoice = Invoice(
        invoice_no=generate_doc_no("INV", seq),
        order_id=order.id,
        delivery_id=order.delivery.id,
        status=InvoiceStatus.POSTED,
        due_date=datetime.utcnow() + timedelta(days=customer.payment_terms_days),
        amount=order.total_amount,
        tax_amount=order.tax_amount,
        posted_at=datetime.utcnow(),
    )
    db.add(invoice)
    db.flush()

    validate_status_transition(order.status, OrderStatus.INVOICED)
    order.status = OrderStatus.INVOICED
    order.invoiced_at = datetime.utcnow()

    post_invoice_entries(db, invoice, order, customer)
    db.commit()
    db.refresh(invoice)
    return invoice


@app.get("/invoices", response_model=List[InvoiceOut], tags=["Invoice"])
def list_invoices(db: Session = Depends(get_db)):
    return db.query(Invoice).order_by(Invoice.id.desc()).all()


@app.post("/payments", response_model=PaymentOut, tags=["Payment"])
def post_payment(payload: PaymentCreate, db: Session = Depends(get_db)):
    invoice = db.query(Invoice).filter(Invoice.id == payload.invoice_id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    if invoice.status == InvoiceStatus.CLEARED:
        raise HTTPException(status_code=409, detail="Invoice already cleared")

    paid_so_far = sum(p.amount for p in invoice.payments)
    outstanding = round(invoice.amount - paid_so_far, 2)
    if payload.amount > outstanding:
        raise HTTPException(status_code=409, detail=f"Payment exceeds outstanding amount {outstanding}")

    seq = (db.query(func.max(Payment.id)).scalar() or 0) + 1
    payment = Payment(
        payment_no=generate_doc_no("PAY", seq),
        invoice_id=invoice.id,
        amount=payload.amount,
        payment_mode=payload.payment_mode,
    )
    db.add(payment)
    db.flush()

    post_payment_entries(db, payment, invoice)

    paid_total = paid_so_far + payload.amount
    if round(paid_total, 2) >= round(invoice.amount, 2):
        invoice.status = InvoiceStatus.CLEARED
        invoice.cleared_at = datetime.utcnow()
        order = invoice.order
        validate_status_transition(order.status, OrderStatus.PAID)
        order.status = OrderStatus.PAID
        order.paid_at = datetime.utcnow()

    db.commit()
    db.refresh(payment)
    return payment


@app.get("/payments", response_model=List[PaymentOut], tags=["Payment"])
def list_payments(db: Session = Depends(get_db)):
    return db.query(Payment).order_by(Payment.id.desc()).all()


@app.get("/analytics/kpis", response_model=KPIOut, tags=["Analytics"])
def get_kpis(db: Session = Depends(get_db)):
    return compute_kpis(db)


@app.get("/analytics/customer-insights", tags=["Analytics"])
def customer_insights(db: Session = Depends(get_db)):
    data = []
    customers = db.query(Customer).all()
    for c in customers:
        orders = db.query(SalesOrder).filter(SalesOrder.customer_id == c.id).all()
        total = round(sum(o.total_amount for o in orders), 2)
        avg_health = round(sum(o.health_score for o in orders) / len(orders), 2) if orders else 0
        high_risk = 0
        for o in orders:
            if predictive_payment_delay_risk(o, c) == "HIGH":
                high_risk += 1
        data.append(
            {
                "customer_code": c.code,
                "customer_name": c.name,
                "total_order_value": total,
                "avg_order_health_score": avg_health,
                "high_risk_orders": high_risk,
            }
        )
    return data


@app.get("/fi/journal-entries", response_model=List[JournalEntryOut], tags=["FI"])
def list_journal_entries(db: Session = Depends(get_db)):
    return db.query(JournalEntry).order_by(JournalEntry.id.desc()).all()


@app.get("/sap-bdc/before-after", tags=["Analytics"])
def bdc_before_after():
    return {
        "before": {
            "order_delay_hours": 48,
            "invoice_error_rate_pct": 7.8,
            "dso_days": 68,
            "delivery_performance_pct": 72,
        },
        "after_target": {
            "order_delay_hours": 10,
            "invoice_error_rate_pct": 1.5,
            "dso_days": 42,
            "delivery_performance_pct": 94,
        },
        "note": "Simulated SAP Business Data Cloud benchmark comparison",
    }
