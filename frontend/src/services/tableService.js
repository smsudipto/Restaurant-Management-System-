import api from "./api.js";

export async function getTables() {
  const response = await api.get("tables/");
  return response.data;
}

export async function getAvailableTables() {
  const response = await api.get("tables/available/");
  return response.data;
}

export async function createTable(table) {
  const response = await api.post("tables/", table);
  return response.data;
}

export async function updateTable(id, table) {
  const response = await api.patch(`tables/${id}/`, table);
  return response.data;
}

export async function deleteTable(id) {
  await api.delete(`tables/${id}/`);
}

export async function changeTableStatus(id, status) {
  const response = await api.patch(`tables/${id}/status/`, { status });
  return response.data;
}

export function tableErrorMessage(error) {
  if (error.response?.status === 401) {
    return "Your session has expired. Please sign in again.";
  }
  if (error.response?.status === 403) {
    return "You do not have permission to view available tables.";
  }
  const data = error.response?.data;
  if (typeof data?.detail === "string") return data.detail;
  if (data && typeof data === "object") {
    const message = Object.values(data)
      .flat(Infinity)
      .find((value) => typeof value === "string");
    if (message) return message;
  }
  return "We couldn't load available tables. Please try again.";
}
