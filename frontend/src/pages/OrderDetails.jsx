import { useCallback, useEffect, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import AlertMessage from "../components/common/AlertMessage.jsx";
import FoodImage from "../components/foods/FoodImage.jsx";
import OrderStatusBadge from "../components/orders/OrderStatusBadge.jsx";
import OrderStatusTracker from "../components/orders/OrderStatusTracker.jsx";
import { formatOrderDate } from "../components/orders/orderUtils.js";
import { formatPrice } from "../components/foods/foodUtils.js";
import { useAuth } from "../context/AuthContext.jsx";
import {
  getAdminOrderDetails,
  getOrderDetails,
  orderErrorMessage,
  ORDER_STATUSES,
  updateOrderStatus,
} from "../services/orderService.js";
import "../styles/orders.css";

export default function OrderDetails() {
  const { id } = useParams();
  const { user } = useAuth();
  const location = useLocation();
  const admin = user?.role === "admin";
  const [order, setOrder] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState(location.state?.orderNotice ?? "");
  const [updating, setUpdating] = useState(false);

  const loadOrder = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const currentOrder = admin
        ? await getAdminOrderDetails(id)
        : await getOrderDetails(id);
      setOrder(currentOrder);
    } catch (requestError) {
      setError(orderErrorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, [admin, id]);

  useEffect(() => {
    loadOrder();
  }, [loadOrder]);

  async function changeStatus(status) {
    if (!admin || status === order.status) return;
    setUpdating(true);
    setError("");
    setNotice("");
    try {
      const updated = await updateOrderStatus(order.id, status);
      setOrder(updated);
      setNotice(`Order status updated to ${updated.status}.`);
    } catch (requestError) {
      setError(orderErrorMessage(requestError));
    } finally {
      setUpdating(false);
    }
  }

  const backPath = admin ? "/admin/orders" : "/my-orders";
  const backLabel = admin ? "order management" : "my orders";

  if (loading) {
    return (
      <main className="orders-page">
        <div className="orders-loading" role="status">
          <span className="food-spinner" />
          Loading order details...
        </div>
      </main>
    );
  }

  if (error && !order) {
    return (
      <main className="orders-page">
        <div className="orders-page-inner order-details-error">
          <AlertMessage>{error}</AlertMessage>
          <button
            type="button"
            className="orders-button orders-button-secondary"
            onClick={loadOrder}
          >
            Try again
          </button>
          <Link className="orders-back-link" to={backPath}>
            ← Back to {backLabel}
          </Link>
        </div>
      </main>
    );
  }

  if (!order) return null;

  return (
    <main className="orders-page">
      <div className="orders-page-inner order-details-page">
        <Link className="orders-back-link" to={backPath}>
          ← Back to {backLabel}
        </Link>
        <header className="order-details-header">
          <div>
            <span className="food-eyebrow">{admin ? "ADMIN · ORDER DETAILS" : "YOUR TABLE · ORDER DETAILS"}</span>
            <h1>{order.order_number}</h1>
            <p>
              Placed {formatOrderDate(order.created_at)}
              {order.table_number ? ` · Table ${order.table_number}` : " · Table not assigned"}
            </p>
          </div>
          <OrderStatusBadge status={order.status} />
        </header>

        {error && <AlertMessage>{error}</AlertMessage>}
        {notice && <AlertMessage type="success">{notice}</AlertMessage>}

        <section className="order-status-panel">
          <div className="order-section-heading">
            <div>
              <span className="order-card-label">Order progress</span>
              <h2>Track your order</h2>
            </div>
            {admin && (
              <label className="order-status-editor">
                <span>Update status</span>
                <select
                  value={order.status}
                  disabled={updating}
                  onChange={(event) => changeStatus(event.target.value)}
                >
                  {ORDER_STATUSES.map((status) => (
                    <option value={status.value} key={status.value}>
                      {status.label}
                    </option>
                  ))}
                </select>
              </label>
            )}
          </div>
          <OrderStatusTracker status={order.status} />
        </section>

        <div className="order-details-layout">
          <section className="order-detail-items">
            <div className="order-section-heading">
              <div>
                <span className="order-card-label">Purchase-time prices</span>
                <h2>Items in this order</h2>
              </div>
              <span>{order.total_items} item{order.total_items === 1 ? "" : "s"}</span>
            </div>
            {order.items.map((item) => (
              <article className="order-detail-item" key={item.id}>
                <FoodImage
                  image={item.food_image}
                  name={item.food_name}
                  className="order-detail-image"
                />
                <div className="order-detail-item-copy">
                  <h3>{item.food_name}</h3>
                  <span>{formatPrice(item.unit_price)} each · Qty {item.quantity}</span>
                </div>
                <strong>{formatPrice(item.item_subtotal)}</strong>
              </article>
            ))}
          </section>

          <aside className="order-customer-summary">
            <div className="order-section-heading">
              <div>
                <span className="order-card-label">Order total</span>
                <h2>Summary</h2>
              </div>
            </div>
            <div className="order-summary-row">
              <span>Subtotal</span>
              <strong>{formatPrice(order.subtotal)}</strong>
            </div>
            <div className="order-summary-row order-summary-total">
              <span>Total</span>
              <strong>{formatPrice(order.total_amount)}</strong>
            </div>
            <div className="order-customer-info">
              <span className="order-card-label">Customer</span>
              <strong>{order.customer.full_name}</strong>
              <span>{order.customer.email}</span>
            </div>
            {!admin && order.status !== "cancelled" && (
              <Link
                className="orders-button orders-button-primary"
                style={{ width: "100%", marginTop: "14px" }}
                to={`/my-orders/${order.id}/bill`}
              >
                View / generate bill
              </Link>
            )}
          </aside>
        </div>
      </div>
    </main>
  );
}
