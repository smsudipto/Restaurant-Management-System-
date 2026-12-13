import api from "./api.js";

export async function getCart() {
  const response = await api.get("cart/");
  return response.data;
}

export async function addCartItem(foodId, quantity = 1) {
  const response = await api.post("cart/add/", {
    food_id: foodId,
    quantity,
  });
  return response.data;
}

export async function updateCartItem(itemId, quantity) {
  const response = await api.patch(`cart/items/${itemId}/`, { quantity });
  return response.data;
}

export async function removeCartItem(itemId) {
  const response = await api.delete(`cart/items/${itemId}/`);
  return response.data;
}

export async function clearCart() {
  const response = await api.delete("cart/clear/");
  return response.data;
}

export function cartErrorMessage(error) {
  if (error.response?.status === 401) {
    return "Your session has expired. Please sign in again.";
  }
  if (error.response?.status === 403) {
    return "Only customer accounts can manage a shopping cart.";
  }
  const data = error.response?.data;
  if (typeof data?.detail === "string") return data.detail;
  if (data && typeof data === "object") {
    const message = Object.values(data)
      .flat(Infinity)
      .find((value) => typeof value === "string");
    if (message) return message;
  }
  return "We couldn't update your cart. Please try again.";
}
