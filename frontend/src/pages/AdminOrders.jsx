import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import AlertMessage from "../components/common/AlertMessage.jsx";
import OrderStatusBadge from "../components/orders/OrderStatusBadge.jsx";
import { formatOrderDate } from "../components/orders/orderUtils.js";
import { formatPrice } from "../components/foods/foodUtils.js";
import {
  getAdminOrders,
  orderErrorMessage,
  ORDER_STATUSES,
  updateOrderStatus,
} from "../services/orderService.js";
import "../styles/orders.css";

const emptyStats = {
  total_orders: 0,
  pending_orders: 0,
  preparing_orders: 0,
  completed_orders: 0,
  cancelled_orders: 0,
};

export default function AdminOrders() {
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState({
    search: "",
    status: "",
    date_from: "",
    date_to: "",
  });
  const [draft, setDraft] = useState(filters);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [updatingId, setUpdatingId] = useState(null);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    const params = { page };
    Object.entries(filters).forEach(([key, value]) => {
      if (value) params[key] = value;
    });
    getAdminOrders(params)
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
  }, [filters, page, reload]);

  function applyFilters(event) {
    event.preventDefault();
    setPage(1);
    setFilters(draft);
    setNotice("");
  }

  function resetFilters() {
    const cleared = { search: "", status: "", date_from: "", date_to: "" };
    setDraft(cleared);
    setFilters(cleared);
    setPage(1);
    setNotice("");
  }

  async function changeStatus(order, nextStatus) {
    if (nextStatus === order.status) return;
    setUpdatingId(order.id);
    setError("");
    setNotice("");
    try {
      const updated = await updateOrderStatus(order.id, nextStatus);
      setData((current) => ({
        ...current,
        results: current.results.map((item) =>
          item.id === updated.id ? { ...item, ...updated } : item,
        ),
      }));
      setNotice(`${updated.order_number} status updated to ${updated.status}.`);
      setReload((value) => value + 1);
    } catch (requestError) {
      setError(orderErrorMessage(requestError));
    } finally {
      setUpdatingId(null);
    }
  }

  const orders = data?.results ?? [];
  const stats = data?.stats ?? emptyStats;
  const totalPages = data?.count ? Math.ceil(data.count / 10) : 0;

  return (
    <main className="orders-page admin-orders-page">
      <div className="orders-page-inner">
        <header className="orders-page-header">
          <div>
            <span className="food-eyebrow">OPERATIONS · ORDER DESK</span>
            <h1>Order <em>management</em></h1>
            <p>Review incoming orders and keep each customer informed.</p>
          </div>
        </header>

        <section className="order-stats" aria-label="Order statistics">
          <StatCard label="Total orders" value={stats.total_orders} />
          <StatCard label="Pending" value={stats.pending_orders} />
          <StatCard label="Preparing" value={stats.preparing_orders} />
          <StatCard label="Completed" value={stats.completed_orders} />
          <StatCard label="Cancelled" value={stats.cancelled_orders} />
        </section>

        <section className="admin-orders-panel">
          <form className="admin-order-filters" onSubmit={applyFilters}>
            <label>
              <span>Search</span>
              <input
                type="search"
                placeholder="Order number or customer"
                value={draft.search}
                onChange={(event) =>
                  setDraft((current) => ({
                    ...current,
                    search: event.target.value,
                  }))
                }
              />
            </label>
            <label>
              <span>Status</span>
              <select
                value={draft.status}
                onChange={(event) =>
                  setDraft((current) => ({
                    ...current,
                    status: event.target.value,
                  }))
                }
              >
                <option value="">All statuses</option>
                {ORDER_STATUSES.map((status) => (
                  <option value={status.value} key={status.value}>
                    {status.label}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span>From</span>
              <input
                type="date"
                value={draft.date_from}
                onChange={(event) =>
                  setDraft((current) => ({
                    ...current,
                    date_from: event.target.value,
                  }))
                }
              />
            </label>
            <label>
              <span>To</span>
              <input
                type="date"
                value={draft.date_to}
                onChange={(event) =>
                  setDraft((current) => ({
                    ...current,
                    date_to: event.target.value,
                  }))
                }
              />
            </label>
            <div className="admin-order-filter-actions">
              <button
                type="submit"
                className="orders-button orders-button-primary"
              >
                Apply
              </button>
              <button
                type="button"
                className="orders-button orders-button-secondary"
                onClick={resetFilters}
              >
                Reset
              </button>
            </div>
          </form>

          {error && <AlertMessage>{error}</AlertMessage>}
          {notice && <AlertMessage type="success">{notice}</AlertMessage>}

          <div className="admin-orders-table-wrap">
            {loading ? (
              <div className="orders-loading" role="status">
                <span className="food-spinner" />
                Loading orders...
              </div>
            ) : !error && orders.length === 0 ? (
              <div className="orders-table-empty">
                <h2>No orders found</h2>
                <p>Try changing your search or filters.</p>
              </div>
            ) : !error ? (
              <table className="admin-orders-table">
                <thead>
                  <tr>
                    <th>Order</th>
                    <th>Customer</th>
                    <th>Table</th>
                    <th>Date &amp; time</th>
                    <th>Total</th>
                    <th>Status</th>
                    <th>Manage</th>
                  </tr>
                </thead>
                <tbody>
                  {orders.map((order) => (
                    <tr key={order.id}>
                      <td>
                        <Link
                          className="admin-order-number"
                          to={`/admin/orders/${order.id}`}
                        >
                          {order.order_number}
                        </Link>
                        <small>{order.total_items} item{order.total_items === 1 ? "" : "s"}</small>
                      </td>
                      <td>
                        <strong>{order.customer.full_name}</strong>
                        <small>{order.customer.email}</small>
                      </td>
                      <td>{order.table_number ? `Table ${order.table_number}` : "—"}</td>
                      <td>{formatOrderDate(order.created_at)}</td>
                      <td className="admin-order-total">{formatPrice(order.total_amount)}</td>
                      <td><OrderStatusBadge status={order.status} /></td>
                      <td>
                        <div className="admin-order-actions">
                          <select
                            aria-label={`Update status for ${order.order_number}`}
                            value={order.status}
                            disabled={updatingId === order.id}
                            onChange={(event) =>
                              changeStatus(order, event.target.value)
                            }
                          >
                            {ORDER_STATUSES.map((status) => (
                              <option value={status.value} key={status.value}>
                                {status.label}
                              </option>
                            ))}
                          </select>
                          <Link
                            to={`/admin/orders/${order.id}`}
                            className="orders-view-link"
                          >
                            Details
                          </Link>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : null}
          </div>

          <OrdersPagination
            page={page}
            totalPages={totalPages}
            onChange={setPage}
          />
        </section>
      </div>
    </main>
  );
}

function StatCard({ label, value }) {
  return (
    <article className="order-stat-card">
      <span>{label}</span>
      <strong>{value}</strong>
    </article>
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
