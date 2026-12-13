import { useState } from "react";
import { useAuth } from "../../context/AuthContext.jsx";
import { useCart } from "../../context/CartContext.jsx";
import { cartErrorMessage } from "../../services/cartService.js";

export default function AddToCartButton({ food, compact = false }) {
  const { user } = useAuth();
  const { addItem } = useCart();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  if (user?.role !== "customer") return null;

  async function handleAdd() {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await addItem(food.id, 1);
      setMessage("Added to your cart.");
    } catch (requestError) {
      setError(cartErrorMessage(requestError));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={`food-cart-action${compact ? " food-cart-action-compact" : ""}`}>
      <button
        className="food-button food-button-primary"
        type="button"
        disabled={!food.is_available || busy}
        onClick={handleAdd}
      >
        {busy
          ? "Adding..."
          : food.is_available
            ? "Add to cart"
            : "Currently unavailable"}
      </button>
      {message && <span role="status">{message}</span>}
      {error && <span role="alert">{error}</span>}
    </div>
  );
}
