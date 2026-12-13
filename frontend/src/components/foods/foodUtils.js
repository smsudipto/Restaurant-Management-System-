const API_BASE_URL =
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api/";

export function foodImageUrl(image) {
  if (!image) return "";
  if (/^https?:\/\//i.test(image) || image.startsWith("data:")) return image;
  return new URL(image, API_BASE_URL).toString();
}

export function foodErrorMessage(error) {
  if (error.response?.status === 401) {
    return "Your session has expired. Please sign in again.";
  }
  if (error.response?.status === 403) {
    return "You do not have permission to manage this food item.";
  }
  const data = error.response?.data;
  if (typeof data?.detail === "string") return data.detail;
  if (data && typeof data === "object") {
    const message = Object.values(data)
      .flat(Infinity)
      .find((value) => typeof value === "string");
    if (message) return message;
  }
  return "Something went wrong. Please try again.";
}

export function formatPrice(value) {
  const amount = Number(value);
  return Number.isFinite(amount) ? amount.toFixed(2) : value;
}
