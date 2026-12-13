import api from "./api.js";

export async function getDashboard(period = "30days") {
  const response = await api.get("dashboard/", { params: { period } });
  return response.data;
}

export async function getSalesReport(period = "30days") {
  const response = await api.get("dashboard/reports/", { params: { period } });
  return response.data;
}
