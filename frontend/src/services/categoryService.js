import api from "./api.js";

export async function getCategories() {
  const response = await api.get("categories/");
  return response.data;
}

export async function createCategory(name) {
  const response = await api.post("categories/", { name });
  return response.data;
}

export async function updateCategory(id, name) {
  const response = await api.patch(`categories/${id}/`, { name });
  return response.data;
}

export async function deleteCategory(id) {
  await api.delete(`categories/${id}/`);
}
