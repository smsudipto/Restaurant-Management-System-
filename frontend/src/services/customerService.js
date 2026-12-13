import api from "./api.js";

export async function getAdminCustomers(params = {}) {
  const response = await api.get("admin/customers/", { params });
  return response.data;
}

export async function getAdminCustomerDetails(customerId) {
  const response = await api.get(`admin/customers/${customerId}/`);
  return response.data;
}

export async function updateAdminCustomer(customerId, payload) {
  const response = await api.patch(`admin/customers/${customerId}/`, payload);
  return response.data;
}

export function customerErrorMessage(error) {
  if (error.response?.status === 401) {
    return "Your session has expired. Please sign in again.";
  }
  if (error.response?.status === 403) {
    return "You do not have permission to manage customers.";
  }
  if (error.response?.status === 404) {
    return "This customer could not be found.";
  }
  const data = error.response?.data;
  if (typeof data?.detail === "string") return data.detail;
  if (data && typeof data === "object") {
    const message = Object.values(data)
      .flat(Infinity)
      .find((value) => typeof value === "string");
    if (message) return message;
  }
  return "We couldn't complete the customer request. Please try again.";
}
