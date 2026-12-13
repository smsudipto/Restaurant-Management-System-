import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import AlertMessage from "../components/common/AlertMessage.jsx";
import OrderStatusBadge from "../components/orders/OrderStatusBadge.jsx";
import { formatOrderDate } from "../components/orders/orderUtils.js";
import { formatPrice } from "../components/foods/foodUtils.js";
import { getMyOrders, orderErrorMessage } from "../services/orderService.js";
import "../styles/orders.css";

export default function MyOrders() {
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    getMyOrders({ page })
      .then((response) => {
        if (active) setData(response);
      })
      .catch((requestError) => {
        if (active) setError(orderErrorMessage(requestError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [page, reload]);

  const orders = data?.results ?? [];
  const totalPages = data?.count
    ? Math.ceil(data.count / 10)
    : 0;

  return (
    <main className="orders-page">
      <div className="orders-page-inner">
        <header className="orders-page-header">
          <div>
            <span className="food-eyebrow">YOUR TABLE · ORDER HISTORY</span>
            <h1>My <em>orders</em></h1>
            <p>Follow your orders and revisit the details whenever you need.</p>
          </div>
          <Link className="orders-back-link" to="/menu">Browse menu</Link>
        </header>

        {error && (
          <div className="orders-error">
            <AlertMessage>{error}</AlertMessage>
            <button
              type="button"
              className="orders-button orders-button-secondary"
              onClick={() => setReload((value) => value + 1)}
            >
              Try again
            </button>
          </div>
        )}

        {loading ? (
          <div className="orders-loading" role="status">
            <span className="food-spinner" />
            Loading your orders...
          </div>
        ) : !error && orders.length === 0 ? (
          <section className="orders-empty">
            <span className="orders-empty-icon" aria-hidden="true">⌑</span>
            <h2>No orders yet</h2>
            <p>Your completed order history will appear here.</p>
            <Link className="orders-button orders-button-primary" to="/menu">
              Explore the menu
            </Link>
          </section>
        ) : !error ? (
          <>
            <section className="customer-orders-list" aria-label="Order history">
              {orders.map((order) => (
                <article className="customer-order-card" key={order.id}>
                  <div className="customer-order-main">
                    <div>
                      <span className="order-card-label">Order number</span>
                      <h2>{order.order_number}</h2>
                      <small className="customer-order-table">
                        {order.table_number ? `Table ${order.table_number}` : "Table not assigned"}
                      </small>
                    </div>
                    <OrderStatusBadge status={order.status} />
                  </div>
                  <div className="customer-order-meta">
                    <span>
                      <small>Placed</small>
                      <strong>{formatOrderDate(order.created_at)}</strong>
                    </span>
                    <span>
                      <small>Items</small>
                      <strong>{order.total_items}</strong>
                    </span>
                    <span>
                      <small>Total</small>
                      <strong>{formatPrice(order.total_amount)}</strong>
                    </span>
                    <Link
                      className="orders-button orders-button-secondary"
                      to={`/my-orders/${order.id}`}
                    >
                      View details
                    </Link>
                  </div>
                </article>
              ))}
            </section>
            <OrdersPagination
              page={page}
              totalPages={totalPages}
              onChange={setPage}
            />
          </>
        ) : null}
      </div>
    </main>
  );
}

function OrdersPagination({ page, totalPages, onChange }) {
  if (totalPages <= 1) return null;
  return (
    <nav className="orders-pagination" aria-label="Order pages">
      <button
        type="button"
        disabled={page <= 1}
        onClick={() => onChange((value) => value - 1)}
      >
        Previous
      </button>
      <span>Page {page} of {totalPages}</span>
      <button
        type="button"
        disabled={page >= totalPages}
        onClick={() => onChange((value) => value + 1)}
      >
        Next
      </button>
    </nav>
  );
}
