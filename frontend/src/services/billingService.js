import api from "./api.js";

export const PAYMENT_METHODS = [
  { value: "cash", label: "Cash", description: "Confirm a demo cash payment." },
  { value: "card", label: "Card", description: "Simulate an instant card confirmation." },
  { value: "mobile_banking", label: "Mobile Banking", description: "Simulate a mobile banking confirmation." },
];

export async function generateBill(orderId) {
  const response = await api.post(`billing/orders/${orderId}/generate/`);
  return response.data;
}

export async function getBillDetails(billId) {
  const response = await api.get(`billing/${billId}/`);
  return response.data;
}

export async function createPayment(payload) {
  const response = await api.post("payments/", payload);
  return response.data;
}

export async function getMyPayments(params = {}) {
  const response = await api.get("payments/", { params });
  return response.data;
}

export async function getPaymentDetails(paymentId) {
  const response = await api.get(`payments/${paymentId}/`);
  return response.data;
}

export async function getAdminPayments(params = {}) {
  const response = await api.get("admin/payments/", { params });
  return response.data;
}

export async function getAdminPaymentDetails(paymentId) {
  const response = await api.get(`admin/payments/${paymentId}/`);
  return response.data;
}

export function billingErrorMessage(error) {
  if (error.response?.status === 401) {
    return "Your session has expired. Please sign in again.";
  }
  if (error.response?.status === 403) {
    return "You do not have permission to access this billing record.";
  }
  if (error.response?.status === 404) {
    return "The requested billing record could not be found.";
  }
  if (error.response?.status === 409) {
    return "This bill or payment has already been processed.";
  }
  const data = error.response?.data;
  if (typeof data?.detail === "string") return data.detail;
  if (data && typeof data === "object") {
    const message = Object.values(data)
      .flat(Infinity)
      .find((value) => typeof value === "string");
    if (message) return message;
  }
  return "We couldn't complete the billing request. Please try again.";
}
