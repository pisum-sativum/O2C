import { useEffect, useMemo, useState } from "react";
import { api } from "./api";

const initialCustomer = {
  code: "",
  name: "",
  state: "",
  credit_limit: "",
  payment_terms_days: "30",
  email: "",
};

const initialProduct = {
  sku: "",
  name: "",
  unit_price: "",
  stock_qty: "",
  reorder_level: "",
};

const initialOrder = {
  customer_id: "",
  discount_pct: "0",
  product_id: "",
  quantity: "1",
};

export default function App() {
  const [loading, setLoading] = useState(false);
  const [toast, setToast] = useState({ type: "", text: "" });

  const [kpis, setKpis] = useState(null);
  const [beforeAfter, setBeforeAfter] = useState(null);
  const [insights, setInsights] = useState([]);
  const [journals, setJournals] = useState([]);

  const [customers, setCustomers] = useState([]);
  const [products, setProducts] = useState([]);
  const [orders, setOrders] = useState([]);
  const [deliveries, setDeliveries] = useState([]);
  const [invoices, setInvoices] = useState([]);
  const [payments, setPayments] = useState([]);

  const [customerForm, setCustomerForm] = useState(initialCustomer);
  const [productForm, setProductForm] = useState(initialProduct);
  const [orderForm, setOrderForm] = useState(initialOrder);
  const [deliveryOrderId, setDeliveryOrderId] = useState("");
  const [pgiDeliveryId, setPgiDeliveryId] = useState("");
  const [invoiceOrderId, setInvoiceOrderId] = useState("");
  const [paymentForm, setPaymentForm] = useState({ invoice_id: "", amount: "", payment_mode: "BANK_TRANSFER" });
  const [riskOrderId, setRiskOrderId] = useState("");
  const [riskResult, setRiskResult] = useState(null);
  const [autoOrderId, setAutoOrderId] = useState("");

  const confirmedOrders = useMemo(() => orders.filter((o) => o.status === "CONFIRMED"), [orders]);
  const shippedOrders = useMemo(() => orders.filter((o) => o.status === "SHIPPED"), [orders]);

  async function refreshAll() {
    setLoading(true);
    try {
      const [
        k,
        ba,
        ci,
        je,
        c,
        p,
        o,
        d,
        i,
        pay,
      ] = await Promise.all([
        api.getKpis(),
        api.getBeforeAfter(),
        api.getCustomerInsights(),
        api.getJournalEntries(),
        api.listCustomers(),
        api.listProducts(),
        api.listOrders(),
        api.listDeliveries(),
        api.listInvoices(),
        api.listPayments(),
      ]);
      setKpis(k);
      setBeforeAfter(ba);
      setInsights(ci);
      setJournals(je);
      setCustomers(c);
      setProducts(p);
      setOrders(o);
      setDeliveries(d);
      setInvoices(i);
      setPayments(pay);
    } catch (err) {
      showToast("error", err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refreshAll();
  }, []);

  function showToast(type, text) {
    setToast({ type, text });
    setTimeout(() => setToast({ type: "", text: "" }), 3000);
  }

  async function handleCreateCustomer(e) {
    e.preventDefault();
    try {
      await api.createCustomer({
        ...customerForm,
        credit_limit: Number(customerForm.credit_limit),
        payment_terms_days: Number(customerForm.payment_terms_days),
      });
      setCustomerForm(initialCustomer);
      showToast("success", "Customer created");
      refreshAll();
    } catch (err) {
      showToast("error", err.message);
    }
  }

  async function handleCreateProduct(e) {
    e.preventDefault();
    try {
      await api.createProduct({
        ...productForm,
        unit_price: Number(productForm.unit_price),
        stock_qty: Number(productForm.stock_qty),
        reorder_level: Number(productForm.reorder_level),
      });
      setProductForm(initialProduct);
      showToast("success", "Product created");
      refreshAll();
    } catch (err) {
      showToast("error", err.message);
    }
  }

  async function handleCreateOrder(e) {
    e.preventDefault();
    try {
      await api.createOrder({
        customer_id: Number(orderForm.customer_id),
        discount_pct: Number(orderForm.discount_pct),
        items: [{ product_id: Number(orderForm.product_id), quantity: Number(orderForm.quantity) }],
      });
      setOrderForm(initialOrder);
      showToast("success", "Order created");
      refreshAll();
    } catch (err) {
      showToast("error", err.message);
    }
  }

  async function handleCreateDelivery(e) {
    e.preventDefault();
    try {
      await api.createDelivery({ order_id: Number(deliveryOrderId) });
      setDeliveryOrderId("");
      showToast("success", "Delivery created");
      refreshAll();
    } catch (err) {
      showToast("error", err.message);
    }
  }

  async function handlePgi(e) {
    e.preventDefault();
    try {
      await api.postPgi(Number(pgiDeliveryId));
      setPgiDeliveryId("");
      showToast("success", "PGI posted");
      refreshAll();
    } catch (err) {
      showToast("error", err.message);
    }
  }

  async function handleCreateInvoice(e) {
    e.preventDefault();
    try {
      await api.createInvoice({ order_id: Number(invoiceOrderId) });
      setInvoiceOrderId("");
      showToast("success", "Invoice created");
      refreshAll();
    } catch (err) {
      showToast("error", err.message);
    }
  }

  async function handleCreatePayment(e) {
    e.preventDefault();
    try {
      await api.createPayment({
        invoice_id: Number(paymentForm.invoice_id),
        amount: Number(paymentForm.amount),
        payment_mode: paymentForm.payment_mode,
      });
      setPaymentForm({ invoice_id: "", amount: "", payment_mode: "BANK_TRANSFER" });
      showToast("success", "Payment posted");
      refreshAll();
    } catch (err) {
      showToast("error", err.message);
    }
  }

  async function handleRiskCheck(e) {
    e.preventDefault();
    try {
      const data = await api.getOrderRisk(Number(riskOrderId));
      setRiskResult(data);
      showToast("success", "Risk evaluated");
    } catch (err) {
      showToast("error", err.message);
    }
  }

  async function handleAutoProcess(e) {
    e.preventDefault();
    try {
      const data = await api.autoProcess(Number(autoOrderId));
      showToast("success", data.message || "Workflow triggered");
      refreshAll();
    } catch (err) {
      showToast("error", err.message);
    }
  }

  return (
    <div className="app-shell">
      <header className="hero">
        <div>
          <p className="eyebrow">Asteria O2C Command Center</p>
          <h1>Order-to-Cash Control Tower</h1>
          <p className="subtitle">SAP SD + FI mapped workflow with real-time execution and analytics</p>
        </div>
        <button className="btn btn-primary" onClick={refreshAll} disabled={loading}>
          {loading ? "Refreshing..." : "Refresh Data"}
        </button>
      </header>

      {toast.text && <div className={`toast ${toast.type}`}>{toast.text}</div>}

      <section className="grid kpi-grid">
        <KpiCard title="Order Processing (hrs)" value={kpis?.order_processing_time_hours ?? "-"} />
        <KpiCard title="Invoice Error Rate" value={`${kpis?.invoice_error_rate_pct ?? "-"}%`} />
        <KpiCard title="DSO" value={`${kpis?.dso_days ?? "-"} days`} />
        <KpiCard title="On-Time Delivery" value={`${kpis?.on_time_delivery_pct ?? "-"}%`} />
        <KpiCard title="Total Revenue" value={`INR ${kpis?.total_revenue ?? "-"}`} />
      </section>

      <section className="panel">
        <h2>Before vs After Benchmark (SAP BDC Simulation)</h2>
        <div className="split two">
          <MetricBlock title="Before" data={beforeAfter?.before} />
          <MetricBlock title="After Target" data={beforeAfter?.after_target} />
        </div>
      </section>

      <section className="grid form-grid">
        <FormCard title="1) Customer Creation (XD01)">
          <form onSubmit={handleCreateCustomer} className="form">
            <Input label="Code" value={customerForm.code} onChange={(v) => setCustomerForm({ ...customerForm, code: v })} />
            <Input label="Name" value={customerForm.name} onChange={(v) => setCustomerForm({ ...customerForm, name: v })} />
            <Input label="State" value={customerForm.state} onChange={(v) => setCustomerForm({ ...customerForm, state: v })} />
            <Input label="Credit Limit" type="number" value={customerForm.credit_limit} onChange={(v) => setCustomerForm({ ...customerForm, credit_limit: v })} />
            <Input label="Payment Terms (days)" type="number" value={customerForm.payment_terms_days} onChange={(v) => setCustomerForm({ ...customerForm, payment_terms_days: v })} />
            <Input label="Email" value={customerForm.email} onChange={(v) => setCustomerForm({ ...customerForm, email: v })} />
            <button className="btn btn-primary">Create Customer</button>
          </form>
        </FormCard>

        <FormCard title="2) Product Master">
          <form onSubmit={handleCreateProduct} className="form">
            <Input label="SKU" value={productForm.sku} onChange={(v) => setProductForm({ ...productForm, sku: v })} />
            <Input label="Name" value={productForm.name} onChange={(v) => setProductForm({ ...productForm, name: v })} />
            <Input label="Unit Price" type="number" value={productForm.unit_price} onChange={(v) => setProductForm({ ...productForm, unit_price: v })} />
            <Input label="Stock Qty" type="number" value={productForm.stock_qty} onChange={(v) => setProductForm({ ...productForm, stock_qty: v })} />
            <Input label="Reorder Level" type="number" value={productForm.reorder_level} onChange={(v) => setProductForm({ ...productForm, reorder_level: v })} />
            <button className="btn btn-primary">Create Product</button>
          </form>
        </FormCard>

        <FormCard title="3) Sales Order (VA01 + ATP + Credit)">
          <form onSubmit={handleCreateOrder} className="form">
            <Select
              label="Customer"
              value={orderForm.customer_id}
              onChange={(v) => setOrderForm({ ...orderForm, customer_id: v })}
              options={customers.map((c) => ({ value: String(c.id), label: `${c.code} - ${c.name}` }))}
            />
            <Select
              label="Product"
              value={orderForm.product_id}
              onChange={(v) => setOrderForm({ ...orderForm, product_id: v })}
              options={products.map((p) => ({ value: String(p.id), label: `${p.sku} - ${p.name}` }))}
            />
            <Input label="Quantity" type="number" value={orderForm.quantity} onChange={(v) => setOrderForm({ ...orderForm, quantity: v })} />
            <Input label="Discount %" type="number" value={orderForm.discount_pct} onChange={(v) => setOrderForm({ ...orderForm, discount_pct: v })} />
            <button className="btn btn-primary">Create Order</button>
          </form>
        </FormCard>

        <FormCard title="4) Delivery (VL01N)">
          <form onSubmit={handleCreateDelivery} className="form">
            <Select
              label="Confirmed Order"
              value={deliveryOrderId}
              onChange={setDeliveryOrderId}
              options={confirmedOrders.map((o) => ({ value: String(o.id), label: `${o.order_no} (${o.status})` }))}
            />
            <button className="btn btn-primary">Create Delivery</button>
          </form>
        </FormCard>

        <FormCard title="5) Post Goods Issue (VL02N)">
          <form onSubmit={handlePgi} className="form">
            <Select
              label="Delivery"
              value={pgiDeliveryId}
              onChange={setPgiDeliveryId}
              options={deliveries.map((d) => ({ value: String(d.id), label: `${d.delivery_no} (${d.status})` }))}
            />
            <button className="btn btn-primary">Post PGI</button>
          </form>
        </FormCard>

        <FormCard title="6) Billing (VF01)">
          <form onSubmit={handleCreateInvoice} className="form">
            <Select
              label="Shipped Order"
              value={invoiceOrderId}
              onChange={setInvoiceOrderId}
              options={shippedOrders.map((o) => ({ value: String(o.id), label: `${o.order_no} (${o.status})` }))}
            />
            <button className="btn btn-primary">Create Invoice</button>
          </form>
        </FormCard>

        <FormCard title="7) Payment (F-28)">
          <form onSubmit={handleCreatePayment} className="form">
            <Select
              label="Invoice"
              value={paymentForm.invoice_id}
              onChange={(v) => setPaymentForm({ ...paymentForm, invoice_id: v })}
              options={invoices.map((i) => ({ value: String(i.id), label: `${i.invoice_no} (${i.status})` }))}
            />
            <Input label="Amount" type="number" value={paymentForm.amount} onChange={(v) => setPaymentForm({ ...paymentForm, amount: v })} />
            <Select
              label="Payment Mode"
              value={paymentForm.payment_mode}
              onChange={(v) => setPaymentForm({ ...paymentForm, payment_mode: v })}
              options={[
                { value: "BANK_TRANSFER", label: "Bank Transfer" },
                { value: "UPI", label: "UPI" },
                { value: "CHEQUE", label: "Cheque" },
              ]}
            />
            <button className="btn btn-primary">Post Payment</button>
          </form>
        </FormCard>

        <FormCard title="Order Health & Predictive Delay">
          <form onSubmit={handleRiskCheck} className="form">
            <Select
              label="Order"
              value={riskOrderId}
              onChange={setRiskOrderId}
              options={orders.map((o) => ({ value: String(o.id), label: `${o.order_no} (${o.status})` }))}
            />
            <button className="btn btn-primary">Check Risk</button>
          </form>
          {riskResult && (
            <div className="risk-box">
              <p><strong>Order:</strong> {riskResult.order_no}</p>
              <p><strong>Customer:</strong> {riskResult.customer}</p>
              <p><strong>Risk:</strong> {riskResult.risk_level}</p>
              <p><strong>Health Score:</strong> {riskResult.health_score}</p>
            </div>
          )}
        </FormCard>

        <FormCard title="Automated Workflow (Celery)">
          <form onSubmit={handleAutoProcess} className="form">
            <Select
              label="Order"
              value={autoOrderId}
              onChange={setAutoOrderId}
              options={orders.map((o) => ({ value: String(o.id), label: `${o.order_no} (${o.status})` }))}
            />
            <button className="btn btn-primary">Trigger Auto Process</button>
          </form>
        </FormCard>
      </section>

      <section className="grid data-grid">
        <TableCard title="Orders" rows={orders} columns={["order_no", "status", "total_amount", "health_score", "blocked_reason"]} />
        <TableCard title="Deliveries" rows={deliveries} columns={["delivery_no", "order_id", "status", "created_at"]} />
        <TableCard title="Invoices" rows={invoices} columns={["invoice_no", "order_id", "status", "amount", "due_date"]} />
        <TableCard title="Payments" rows={payments} columns={["payment_no", "invoice_id", "amount", "payment_mode", "payment_date"]} />
      </section>

      <section className="panel">
        <h2>Customer Insights</h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Code</th>
                <th>Name</th>
                <th>Total Order Value</th>
                <th>Avg Health</th>
                <th>High Risk Orders</th>
              </tr>
            </thead>
            <tbody>
              {insights.map((x) => (
                <tr key={x.customer_code}>
                  <td>{x.customer_code}</td>
                  <td>{x.customer_name}</td>
                  <td>{x.total_order_value}</td>
                  <td>{x.avg_order_health_score}</td>
                  <td>{x.high_risk_orders}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel">
        <h2>FI Journal Entries</h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Entry No</th>
                <th>Ref Type</th>
                <th>Account</th>
                <th>Dr</th>
                <th>Cr</th>
                <th>Narration</th>
              </tr>
            </thead>
            <tbody>
              {journals.slice(0, 20).map((j) => (
                <tr key={j.entry_no}>
                  <td>{j.entry_no}</td>
                  <td>{j.ref_type}</td>
                  <td>{j.account}</td>
                  <td>{j.dr_amount}</td>
                  <td>{j.cr_amount}</td>
                  <td>{j.narration}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

function KpiCard({ title, value }) {
  return (
    <div className="kpi-card">
      <p>{title}</p>
      <h3>{value}</h3>
    </div>
  );
}

function MetricBlock({ title, data }) {
  const keys = data ? Object.keys(data) : [];
  return (
    <div className="metric-block">
      <h3>{title}</h3>
      {keys.length === 0 ? (
        <p>-</p>
      ) : (
        <ul>
          {keys.map((k) => (
            <li key={k}>
              <span>{k.replaceAll("_", " ")}</span>
              <strong>{data[k]}</strong>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function FormCard({ title, children }) {
  return (
    <div className="panel form-card">
      <h2>{title}</h2>
      {children}
    </div>
  );
}

function Input({ label, value, onChange, type = "text" }) {
  return (
    <label className="field">
      <span>{label}</span>
      <input type={type} value={value} onChange={(e) => onChange(e.target.value)} required />
    </label>
  );
}

function Select({ label, value, onChange, options }) {
  return (
    <label className="field">
      <span>{label}</span>
      <select value={value} onChange={(e) => onChange(e.target.value)} required>
        <option value="">Select...</option>
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </label>
  );
}

function TableCard({ title, rows, columns }) {
  return (
    <div className="panel">
      <h2>{title}</h2>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              {columns.map((c) => (
                <th key={c}>{c}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id || r.order_no || r.delivery_no || r.invoice_no || r.payment_no}>
                {columns.map((c) => (
                  <td key={c}>{String(r[c] ?? "")}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
