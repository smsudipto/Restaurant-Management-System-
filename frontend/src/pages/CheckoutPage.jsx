import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import AlertMessage from "../components/common/AlertMessage.jsx";
import FoodImage from "../components/foods/FoodImage.jsx";
import { formatPrice } from "../components/foods/foodUtils.js";
import { useCart } from "../context/CartContext.jsx";
import { cartErrorMessage } from "../services/cartService.js";
import { createOrder, orderErrorMessage } from "../services/orderService.js";
import { getAvailableTables, tableErrorMessage } from "../services/tableService.js";
import "../styles/cart.css";

export default function CheckoutPage() {
  const { cart, refreshCart, markCartEmpty } = useCart();
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [tableError, setTableError] = useState("");
  const [tables, setTables] = useState([]);
  const [selectedTableId, setSelectedTableId] = useState("");
  const [orderError, setOrderError] = useState("");
  const [placing, setPlacing] = useState(false);
  const placingRef = useRef(false);

  const loadCheckout = useCallback(async (isActive = () => true) => {
    setLoading(true);
    setLoadError("");
    setTableError("");
    const [cartResult, tableResult] = await Promise.allSettled([
      refreshCart(),
      getAvailableTables(),
    ]);
    if (!isActive()) return;

    if (cartResult.status === "fulfilled") {
      if (!cartResult.value || cartResult.value.items.length === 0) {
        navigate("/cart", { replace: true });
      }
    } else {
      setLoadError(cartErrorMessage(cartResult.reason));
    }

    if (tableResult.status === "fulfilled") {
      setTables(tableResult.value);
      setSelectedTableId((current) =>
        tableResult.value.some((table) => String(table.id) === current)
          ? current
          : "",
      );
    } else {
      setTableError(tableErrorMessage(tableResult.reason));
    }
    setLoading(false);
  }, [navigate, refreshCart]);

  useEffect(() => {
    let active = true;
    loadCheckout(() => active);
    return () => {
      active = false;
    };
  }, [loadCheckout]);

  async function placeOrder() {
    const items = cart?.items ?? [];
    if (
      placingRef.current ||
      items.length === 0 ||
      !selectedTableId ||
      !tables.some((table) => String(table.id) === selectedTableId) ||
      items.some((item) => !item.is_available)
    ) {
      return;
    }

    placingRef.current = true;
    setPlacing(true);
    setOrderError("");
    try {
      const order = await createOrder(Number(selectedTableId));
      markCartEmpty();
      navigate(`/my-orders/${order.id}`, {
        state: { orderNotice: `Order ${order.order_number} was placed successfully.` },
      });
    } catch (error) {
      const message = orderErrorMessage(error);
      setOrderError(message);
      const [cartResult, tableResult] = await Promise.allSettled([
        refreshCart(),
        getAvailableTables(),
      ]);
      if (cartResult.status === "rejected") {
        setOrderError(`${message} ${cartErrorMessage(cartResult.reason)}`);
      }
      if (tableResult.status === "fulfilled") {
        setTables(tableResult.value);
        setSelectedTableId((current) =>
          tableResult.value.some((table) => String(table.id) === current)
            ? current
            : "",
        );
      } else {
        setTableError(tableErrorMessage(tableResult.reason));
      }
    } finally {
      placingRef.current = false;
      setPlacing(false);
    }
  }

  const items = cart?.items ?? [];

  if (loading) {
    return (
      <main className="cart-page">
        <div className="cart-loading" role="status"><span className="food-spinner" /> Loading checkout...</div>
      </main>
    );
  }

  if (loadError) {
    return (
      <main className="cart-page">
        <div className="cart-error">
          <AlertMessage>{loadError}</AlertMessage>
          <button
            type="button"
            className="food-button food-button-secondary"
            onClick={() => loadCheckout()}
          >
            Try again
          </button>
        </div>
      </main>
    );
  }

  if (!items.length) return null;

  const unavailable = items.some((item) => !item.is_available);

  return (
    <main className="cart-page checkout-page">
      <div className="cart-page-inner">
        <header className="cart-header">
          <div>
            <span className="food-eyebrow">YOUR TABLE · ORDER REVIEW</span>
            <h1>Review your <em>order</em></h1>
            <p>Confirm your items before placing your order.</p>
          </div>
          <Link className="cart-back-to-menu checkout-back-link" to="/cart">← Back to cart</Link>
        </header>

        {orderError && <AlertMessage>{orderError}</AlertMessage>}
        {tableError && <AlertMessage>{tableError}</AlertMessage>}
        {!tableError && tables.length === 0 && (
          <AlertMessage>
            No tables are currently available. Please contact the restaurant before placing your order.
          </AlertMessage>
        )}
        {unavailable && (
          <AlertMessage>
            One or more items are currently unavailable. Return to your cart to remove them before ordering.
          </AlertMessage>
        )}

        <div className="cart-layout checkout-layout">
          <section className="cart-items" aria-label="Checkout order items">
            <div className="cart-items-heading">
              <h2>Order items</h2>
              <span>{cart.total_items} item{cart.total_items === 1 ? "" : "s"}</span>
            </div>
            {items.map((item) => (
              <article className="cart-item" key={item.id}>
                <FoodImage image={item.food_image} name={item.food_name} className="cart-item-image" />
                <div className="cart-item-info">
                  <div className="cart-item-title">
                    <h3>{item.food_name}</h3>
                    {!item.is_available && <span className="cart-unavailable">Currently unavailable</span>}
                  </div>
                  <span className="cart-item-price">{formatPrice(item.unit_price)} each</span>
                  <span className="checkout-quantity">Quantity: {item.quantity}</span>
                </div>
                <strong className="cart-item-subtotal">{formatPrice(item.item_subtotal)}</strong>
              </article>
            ))}
          </section>

          <aside className="cart-summary checkout-summary">
            <h2>Order summary</h2>
            <label className="checkout-table-select">
              <span>Select an available table</span>
              <select
                aria-label="Select an available table"
                value={selectedTableId}
                onChange={(event) => setSelectedTableId(event.target.value)}
                disabled={tables.length === 0}
                required
              >
                <option value="">Choose a table</option>
                {tables.map((table) => (
                  <option value={table.id} key={table.id}>
                    Table {table.table_number} · {table.seating_capacity} seats
                  </option>
                ))}
              </select>
            </label>
            <div className="cart-summary-row">
              <span>Items</span>
              <strong>{cart.total_items}</strong>
            </div>
            <div className="cart-summary-row">
              <span>Subtotal</span>
              <strong>{formatPrice(cart.subtotal)}</strong>
            </div>
            <div className="cart-summary-row cart-summary-total">
              <span>Total</span>
              <strong>{formatPrice(cart.total)}</strong>
            </div>
            <p>Totals are provided by the server. No prices are submitted from this page.</p>
            <button
              type="button"
              className="food-button food-button-primary cart-place-order"
              disabled={
                placing ||
                unavailable ||
                !selectedTableId ||
                tables.length === 0 ||
                Boolean(tableError)
              }
              onClick={placeOrder}
            >
              {placing ? "Placing order..." : "Place Order"}
            </button>
          </aside>
        </div>
      </div>
    </main>
  );
}
