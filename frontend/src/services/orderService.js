import api from "./api.js";

export const ORDER_STATUSES = [
  { value: "pending", label: "Pending" },
  { value: "confirmed", label: "Confirmed" },
  { value: "preparing", label: "Preparing" },
  { value: "ready", label: "Ready" },
  { value: "completed", label: "Completed" },
  { value: "cancelled", label: "Cancelled" },
];

export async function createOrder(tableId) {
  const response = await api.post("orders/", { table_id: tableId });
  return response.data;
}

export async function getMyOrders(params = {}) {
  const response = await api.get("orders/", { params });
  return response.data;
}

export async function getOrderDetails(orderId) {
  const response = await api.get(`orders/${orderId}/`);
  return response.data;
}

export async function getAdminOrders(params = {}) {
  const response = await api.get("admin/orders/", { params });
  return response.data;
}

export async function getAdminOrderDetails(orderId) {
  const response = await api.get(`admin/orders/${orderId}/`);
  return response.data;
}

export async function updateOrderStatus(orderId, status) {
  const response = await api.patch(`admin/orders/${orderId}/status/`, { status });
  return response.data;
}

export function orderErrorMessage(error) {
  if (error.response?.status === 401) {
    return "Your session has expired. Please sign in again.";
  }
  if (error.response?.status === 403) {
    return "You do not have permission to access these orders.";
  }
  if (error.response?.status === 404) {
    return "This order could not be found.";
  }
  const data = error.response?.data;
  if (typeof data?.detail === "string") return data.detail;
  if (data && typeof data === "object") {
    const message = Object.values(data)
      .flat(Infinity)
      .find((value) => typeof value === "string");
    if (message) return message;
  }
  return "We couldn't complete your order request. Please try again.";
}
