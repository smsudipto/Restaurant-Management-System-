import api from "./api.js";

export async function getFoods(params = {}) {
  const response = await api.get("foods/", { params });
  return response.data;
}

export async function getFood(id) {
  const response = await api.get(`foods/${id}/`);
  return response.data;
}

export async function createFood(formData) {
  const response = await api.post("foods/", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return response.data;
}

export async function updateFood(id, formData) {
  const response = await api.patch(`foods/${id}/`, formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return response.data;
}

export async function deleteFood(id) {
  await api.delete(`foods/${id}/`);
}

export async function setFoodAvailability(id, isAvailable) {
  const response = await api.patch(`foods/${id}/availability/`, {
    is_available: isAvailable,
  });
  return response.data;
}
