from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_full_o2c_flow():
    c_resp = client.post(
        "/customers",
        json={
            "code": "CUST-TST-001",
            "name": "Test Customer",
            "state": "Karnataka",
            "credit_limit": 500000,
            "payment_terms_days": 30,
            "email": "test.customer@example.com",
        },
    )
    assert c_resp.status_code in [200, 409]

    p_resp = client.post(
        "/products",
        json={
            "sku": "SKU-TST-001",
            "name": "Test Product",
            "unit_price": 10000,
            "stock_qty": 25,
            "reorder_level": 5,
        },
    )
    assert p_resp.status_code in [200, 409]

    customers = client.get("/customers").json()
    products = client.get("/products").json()
    cust_id = customers[0]["id"]
    prod_id = products[0]["id"]

    o_resp = client.post(
        "/orders",
        json={
            "customer_id": cust_id,
            "discount_pct": 5,
            "items": [{"product_id": prod_id, "quantity": 2}],
        },
    )
    assert o_resp.status_code == 200
    order = o_resp.json()
    assert order["status"] in ["CONFIRMED", "BLOCKED_CREDIT", "CREATED"]
    if order["status"] != "CONFIRMED":
        return

    d_resp = client.post("/deliveries", json={"order_id": order["id"]})
    assert d_resp.status_code == 200
    delivery = d_resp.json()

    pgi_resp = client.post(f"/deliveries/{delivery['id']}/post-goods-issue")
    assert pgi_resp.status_code == 200

    i_resp = client.post("/invoices", json={"order_id": order["id"]})
    assert i_resp.status_code == 200
    invoice = i_resp.json()

    pay_resp = client.post(
        "/payments",
        json={"invoice_id": invoice["id"], "amount": invoice["amount"], "payment_mode": "UPI"},
    )
    assert pay_resp.status_code == 200
