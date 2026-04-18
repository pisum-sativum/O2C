import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


from app.database import Base, SessionLocal, engine
from app.models import Customer, Product


def run():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if not db.query(Customer).first():
            customers = [
                Customer(
                    code="CUST-DEL-001",
                    name="Delhi Retail Hub",
                    state="Delhi",
                    credit_limit=2500000,
                    payment_terms_days=30,
                    email="finance@delhiretail.example.com",
                ),
                Customer(
                    code="CUST-MUM-002",
                    name="Mumbai Trade Partners",
                    state="Maharashtra",
                    credit_limit=1800000,
                    payment_terms_days=45,
                    email="ap@mumbaitrade.example.com",
                ),
            ]
            db.add_all(customers)

        if not db.query(Product).first():
            products = [
                Product(sku="SKU-LAP-14", name="Business Laptop 14", unit_price=58000, stock_qty=120, reorder_level=20),
                Product(sku="SKU-MON-24", name="LED Monitor 24", unit_price=10500, stock_qty=220, reorder_level=35),
                Product(sku="SKU-KEY-M", name="Mechanical Keyboard", unit_price=3200, stock_qty=500, reorder_level=80),
            ]
            db.add_all(products)

        db.commit()
        print("Demo seed completed")
    finally:
        db.close()


if __name__ == "__main__":
    run()
