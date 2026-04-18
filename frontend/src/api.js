const API_BASE = import.meta.env.VITE_API_BASE || "http://127.0.0.1:8000";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const contentType = res.headers.get("content-type") || "";
  const data = contentType.includes("application/json") ? await res.json() : await res.text();
  if (!res.ok) {
    const message = typeof data === "object" ? data.detail || JSON.stringify(data) : String(data);
    throw new Error(message);
  }
  return data;
}

export const api = {
  getHealth: () => request("/"),
  getKpis: () => request("/analytics/kpis"),
  getCustomerInsights: () => request("/analytics/customer-insights"),
  getBeforeAfter: () => request("/sap-bdc/before-after"),
  getJournalEntries: () => request("/fi/journal-entries"),

  listCustomers: () => request("/customers"),
  createCustomer: (payload) => request("/customers", { method: "POST", body: JSON.stringify(payload) }),

  listProducts: () => request("/products"),
  createProduct: (payload) => request("/products", { method: "POST", body: JSON.stringify(payload) }),

  listOrders: () => request("/orders"),
  createOrder: (payload) => request("/orders", { method: "POST", body: JSON.stringify(payload) }),
  getOrderRisk: (orderId) => request(`/orders/${orderId}/risk`),

  listDeliveries: () => request("/deliveries"),
  createDelivery: (payload) => request("/deliveries", { method: "POST", body: JSON.stringify(payload) }),
  postPgi: (deliveryId) => request(`/deliveries/${deliveryId}/post-goods-issue`, { method: "POST" }),

  listInvoices: () => request("/invoices"),
  createInvoice: (payload) => request("/invoices", { method: "POST", body: JSON.stringify(payload) }),

  listPayments: () => request("/payments"),
  createPayment: (payload) => request("/payments", { method: "POST", body: JSON.stringify(payload) }),

  autoProcess: (orderId) => request(`/workflows/auto-process/${orderId}`, { method: "POST" }),
};
