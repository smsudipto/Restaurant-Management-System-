import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import AlertMessage from "../components/common/AlertMessage.jsx";
import FoodImage from "../components/foods/FoodImage.jsx";
import { formatPrice } from "../components/foods/foodUtils.js";
import { useCart } from "../context/CartContext.jsx";
import { cartErrorMessage } from "../services/cartService.js";
import "../styles/cart.css";

export default function Cart() {
  const {
    cart,
    loading,
    error,
    refreshCart,
    updateItem,
    removeItem,
    clearCart,
  } = useCart();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState("");

  async function runAction(action) {
    setBusy(true);
    setActionError("");
    try {
      await action();
    } catch (requestError) {
      setActionError(cartErrorMessage(requestError));
    } finally {
      setBusy(false);
    }
  }

  if (loading && !cart) {
    return (
      <main className="cart-page">
        <div className="cart-loading" role="status">
          <span className="food-spinner" />
          Loading your cart...
        </div>
      </main>
    );
  }

  if (!cart && error) {
    return (
      <main className="cart-page">
        <div className="cart-error">
          <AlertMessage>{actionError || cartErrorMessage(error)}</AlertMessage>
          <button
            type="button"
            className="food-button food-button-secondary"
            disabled={busy}
            onClick={() => runAction(refreshCart)}
          >
            Try again
          </button>
        </div>
      </main>
    );
  }

  const items = cart?.items ?? [];

  return (
    <main className="cart-page">
      <div className="cart-page-inner">
        <header className="cart-header">
          <div>
            <span className="food-eyebrow">YOUR TABLE · YOUR SELECTION</span>
            <h1>Your <em>cart</em></h1>
            <p>Review your freshly selected dishes.</p>
          </div>
          {items.length > 0 && (
            <button
              type="button"
              className="cart-clear-button"
              disabled={busy}
              onClick={() => runAction(clearCart)}
            >
              Clear cart
            </button>
          )}
        </header>

        {(actionError || (error && cart)) && (
          <AlertMessage>{actionError || cartErrorMessage(error)}</AlertMessage>
        )}

        {items.length === 0 ? (
          <section className="cart-empty">
            <span className="cart-empty-icon" aria-hidden="true">⌑</span>
            <h2>Your cart is waiting for something delicious</h2>
            <p>Browse the menu and add a dish to get started.</p>
            <Link className="food-button food-button-primary" to="/menu">
              Explore the menu
            </Link>
          </section>
        ) : (
          <div className="cart-layout">
            <section className="cart-items" aria-label="Items in your cart">
              <div className="cart-items-heading">
                <h2>Your items</h2>
                <span>{cart.total_items} item{cart.total_items === 1 ? "" : "s"}</span>
              </div>
              {items.map((item) => (
                <article className="cart-item" key={item.id}>
                  <FoodImage
                    image={item.food_image}
                    name={item.food_name}
                    className="cart-item-image"
                  />
                  <div className="cart-item-info">
                    <div className="cart-item-title">
                      <h3>{item.food_name}</h3>
                      {!item.is_available && (
                        <span className="cart-unavailable">Currently unavailable</span>
                      )}
                    </div>
                    <span className="cart-item-price">{formatPrice(item.unit_price)} each</span>
                    <div className="cart-item-controls">
                      <div className="cart-quantity-control" aria-label={`Quantity: ${item.quantity}`}>
                        <button
                          type="button"
                          aria-label={`Decrease ${item.food_name} quantity`}
                          disabled={busy || item.quantity <= 1}
                          onClick={() =>
                            runAction(() => updateItem(item.id, item.quantity - 1))
                          }
                        >
                          −
                        </button>
                        <span>{item.quantity}</span>
                        <button
                          type="button"
                          aria-label={`Increase ${item.food_name} quantity`}
                          disabled={busy || !item.is_available}
                          onClick={() =>
                            runAction(() => updateItem(item.id, item.quantity + 1))
                          }
                        >
                          +
                        </button>
                      </div>
                      <button
                        type="button"
                        className="cart-remove-button"
                        disabled={busy}
                        onClick={() => runAction(() => removeItem(item.id))}
                      >
                        Remove
                      </button>
                    </div>
                  </div>
                  <strong className="cart-item-subtotal">
                    {formatPrice(item.item_subtotal)}
                  </strong>
                </article>
              ))}
              <Link className="cart-back-to-menu" to="/menu">← Continue browsing</Link>
            </section>

            <aside className="cart-summary">
              <h2>Order summary</h2>
              <div className="cart-summary-row">
                <span>Subtotal</span>
                <strong>{formatPrice(cart.subtotal)}</strong>
              </div>
              <div className="cart-summary-row cart-summary-total">
                <span>Total</span>
                <strong>{formatPrice(cart.total)}</strong>
              </div>
              <p>Taxes, delivery, and service charges are not included.</p>
              {items.some((item) => !item.is_available) && (
                <p className="cart-checkout-warning">
                  Remove unavailable dishes before placing your order.
                </p>
              )}
              <button
                type="button"
                className="food-button food-button-primary cart-place-order"
                disabled={
                  busy ||
                  items.some((item) => !item.is_available)
                }
                onClick={() => navigate("/checkout")}
              >
                Proceed to Checkout
              </button>
            </aside>
          </div>
        )}
      </div>
    </main>
  );
}
