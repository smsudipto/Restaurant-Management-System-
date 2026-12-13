import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import AlertMessage from "../components/common/AlertMessage.jsx";
import { formatPrice } from "../components/foods/foodUtils.js";
import { formatOrderDate } from "../components/orders/orderUtils.js";
import {
  customerErrorMessage,
  getAdminCustomerDetails,
  getAdminCustomers,
  updateAdminCustomer,
} from "../services/customerService.js";
import "../styles/customer-management.css";

function CustomerDetailsDialog({ customer, loading, error, onClose }) {
  useEffect(() => {
    function onKeyDown(event) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  return (
    <div
      className="customer-dialog-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        className="customer-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="customer-details-title"
      >
        <button className="customer-dialog-close" type="button" onClick={onClose} aria-label="Close customer details">×</button>
        <span className="customer-dialog-eyebrow">CUSTOMER PROFILE</span>
        {loading ? (
          <div className="customer-loading" role="status">Loading customer details...</div>
        ) : error ? (
          <AlertMessage>{error}</AlertMessage>
        ) : customer ? (
          <>
            <h2 id="customer-details-title">{customer.full_name}</h2>
            <div className="customer-detail-grid">
              <span><small>Email</small><strong>{customer.email}</strong></span>
              <span><small>Phone</small><strong>{customer.phone || "Not provided"}</strong></span>
              <span><small>Joined</small><strong>{formatOrderDate(customer.date_joined)}</strong></span>
              <span><small>Account</small><strong>{customer.is_active ? "Active" : "Inactive"}</strong></span>
              <span><small>Total orders</small><strong>{customer.total_orders}</strong></span>
              <span><small>Total paid</small><strong>{formatPrice(customer.total_paid_amount)}</strong></span>
            </div>
            <section className="customer-recent-orders">
              <div className="customer-dialog-section-heading">
                <h3>Recent orders</h3>
                <span>Last {customer.recent_orders.length}</span>
              </div>
              {customer.recent_orders.length ? (
                <div className="customer-recent-table-wrap">
                  <table className="customer-recent-table">
                    <thead><tr><th>Order</th><th>Date</th><th>Total</th><th>Status</th></tr></thead>
                    <tbody>
                      {customer.recent_orders.map((order) => (
                        <tr key={order.id}>
                          <td><Link to={`/admin/orders/${order.id}`} onClick={onClose}>{order.order_number}</Link></td>
                          <td>{formatOrderDate(order.created_at)}</td>
                          <td>{formatPrice(order.total_amount)}</td>
                          <td><span className={`customer-order-status customer-order-${order.status}`}>{order.status}</span></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="customer-no-orders">This customer has not placed an order yet.</div>
              )}
            </section>
          </>
        ) : null}
      </section>
    </div>
  );
}

function AccountStatusDialog({ customer, busy, error, onClose, onConfirm }) {
  const action = customer.is_active ? "deactivate" : "activate";
  useEffect(() => {
    function onKeyDown(event) {
      if (event.key === "Escape" && !busy) onClose();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [busy, onClose]);

  return (
    <div
      className="customer-dialog-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !busy) onClose();
      }}
    >
      <section className="customer-dialog customer-confirm-dialog" role="alertdialog" aria-modal="true" aria-labelledby="customer-status-title">
        <span className={`customer-confirm-icon ${customer.is_active ? "is-warning" : "is-safe"}`}>
          {customer.is_active ? "!" : "✓"}
        </span>
        <h2 id="customer-status-title">{action === "deactivate" ? "Deactivate customer?" : "Activate customer?"}</h2>
        <p>
          {action === "deactivate"
            ? <>This will prevent <strong>{customer.full_name}</strong> from signing in. Their order and payment history will remain unchanged.</>
            : <>Allow <strong>{customer.full_name}</strong> to sign in again?</>}
        </p>
        {error && <AlertMessage>{error}</AlertMessage>}
        <div className="customer-dialog-actions">
          <button type="button" className="customer-button customer-button-secondary" onClick={onClose} disabled={busy}>Cancel</button>
          <button
            type="button"
            className={`customer-button ${customer.is_active ? "customer-button-danger" : "customer-button-primary"}`}
            onClick={onConfirm}
            disabled={busy}
          >
            {busy ? "Updating..." : `Confirm ${action}`}
          </button>
        </div>
      </section>
    </div>
  );
}

export default function CustomerManagement() {
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [customers, setCustomers] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [reload, setReload] = useState(0);
  const [selectedCustomer, setSelectedCustomer] = useState(null);
  const [details, setDetails] = useState(null);
  const [detailsLoading, setDetailsLoading] = useState(false);
  const [detailsError, setDetailsError] = useState("");
  const [statusCustomer, setStatusCustomer] = useState(null);
  const [statusBusy, setStatusBusy] = useState(false);
  const [statusError, setStatusError] = useState("");
  const [notice, setNotice] = useState("");

  const loadCustomers = useCallback(async (query, selectedPage, isActive) => {
    setLoading(true);
    setLoadError("");
    const params = { page: selectedPage, ordering: "-date_joined" };
    if (query.trim()) params.search = query.trim();
    try {
      const response = await getAdminCustomers(params);
      if (isActive()) setCustomers(response);
    } catch (error) {
      if (isActive()) setLoadError(customerErrorMessage(error));
    } finally {
      if (isActive()) setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    const timer = window.setTimeout(
      () => loadCustomers(search, page, () => active),
      search ? 300 : 0,
    );
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [loadCustomers, page, reload, search]);

  useEffect(() => {
    if (!notice) return undefined;
    const timer = window.setTimeout(() => setNotice(""), 3500);
    return () => window.clearTimeout(timer);
  }, [notice]);

  async function showDetails(customer) {
    setSelectedCustomer(customer);
    setDetails(null);
    setDetailsError("");
    setDetailsLoading(true);
    try {
      const response = await getAdminCustomerDetails(customer.id);
      setDetails(response);
    } catch (error) {
      setDetailsError(customerErrorMessage(error));
    } finally {
      setDetailsLoading(false);
    }
  }

  async function changeAccountStatus() {
    if (!statusCustomer || statusBusy) return;
    setStatusBusy(true);
    setStatusError("");
    try {
      const updated = await updateAdminCustomer(statusCustomer.id, {
        is_active: !statusCustomer.is_active,
      });
      setStatusCustomer(null);
      setNotice(`${updated.full_name}'s account is now ${updated.is_active ? "active" : "inactive"}.`);
      setReload((value) => value + 1);
      if (selectedCustomer?.id === updated.id) {
        setSelectedCustomer(updated);
        setDetails((current) => current ? { ...current, is_active: updated.is_active } : current);
      }
    } catch (error) {
      setStatusError(customerErrorMessage(error));
    } finally {
      setStatusBusy(false);
    }
  }

  const count = customers?.count ?? 0;
  const totalPages = count ? Math.ceil(count / 10) : 0;
  const customerRows = customers?.results ?? [];

  return (
    <main className="customer-management-page">
      <div className="customer-management-inner">
        <header className="customer-management-header">
          <div>
            <span className="customer-management-eyebrow">RESTAURANT · CUSTOMER DIRECTORY</span>
            <h1>Customer <em>management</em></h1>
            <p>Review customer accounts and their order history.</p>
          </div>
          <div className="customer-count-card">
            <span>REGISTERED CUSTOMERS</span>
            <strong>{count}</strong>
          </div>
        </header>

        {notice && <div className="customer-toast" role="status">{notice}</div>}

        <section className="customer-panel">
          <div className="customer-panel-header">
            <div><h2>Customers</h2><p>Search by name or email address.</p></div>
            <label className="customer-search">
              <span aria-hidden="true">⌕</span>
              <input
                type="search"
                aria-label="Search customers"
                placeholder="Search name or email..."
                value={search}
                onChange={(event) => { setSearch(event.target.value); setPage(1); }}
              />
              {search && <button type="button" aria-label="Clear search" onClick={() => { setSearch(""); setPage(1); }}>×</button>}
            </label>
          </div>

          {loadError ? (
            <div className="customer-load-error">
              <AlertMessage>{loadError}</AlertMessage>
              <button type="button" className="customer-button customer-button-secondary" onClick={() => setReload((value) => value + 1)}>Try again</button>
            </div>
          ) : loading ? (
            <div className="customer-loading" role="status"><span className="customer-spinner" /> Loading customers...</div>
          ) : customerRows.length === 0 ? (
            <div className="customer-empty">
              <span className="customer-empty-icon" aria-hidden="true">♙</span>
              <h3>{search ? "No customers found" : "No customer accounts yet"}</h3>
              <p>{search ? "Try a different name or email." : "Registered customer accounts will appear here."}</p>
              {search && <button className="customer-clear-search" type="button" onClick={() => setSearch("")}>Clear search</button>}
            </div>
          ) : (
            <>
              <div className="customer-table-wrap">
                <table className="customer-table">
                  <thead>
                    <tr><th>Customer</th><th>Phone</th><th>Joined</th><th>Orders</th><th>Total paid</th><th>Account</th><th>Actions</th></tr>
                  </thead>
                  <tbody>
                    {customerRows.map((customer) => (
                      <tr key={customer.id}>
                        <td>
                          <div className="customer-name-cell">
                            <span className="customer-avatar">{customer.full_name?.charAt(0)?.toUpperCase() || "C"}</span>
                            <span><strong>{customer.full_name}</strong><small>{customer.email}</small></span>
                          </div>
                        </td>
                        <td>{customer.phone || "—"}</td>
                        <td>{formatOrderDate(customer.date_joined)}</td>
                        <td>{customer.total_orders}</td>
                        <td className="customer-paid-amount">{formatPrice(customer.total_paid_amount)}</td>
                        <td><span className={`customer-account-status ${customer.is_active ? "is-active" : "is-inactive"}`}>{customer.is_active ? "Active" : "Inactive"}</span></td>
                        <td>
                          <div className="customer-actions">
                            <button type="button" className="customer-row-action" onClick={() => showDetails(customer)}>Details</button>
                            <button
                              type="button"
                              className={`customer-row-action ${customer.is_active ? "customer-deactivate-action" : "customer-activate-action"}`}
                              onClick={() => { setStatusCustomer(customer); setStatusError(""); }}
                            >
                              {customer.is_active ? "Deactivate" : "Activate"}
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <footer className="customer-panel-footer">
                <span>Showing {((page - 1) * 10) + 1}–{Math.min(page * 10, count)} of {count} customers</span>
                {totalPages > 1 && (
                  <nav className="customer-pagination" aria-label="Customer pages">
                    <button type="button" disabled={page <= 1} onClick={() => setPage((value) => value - 1)}>Previous</button>
                    <span>Page {page} of {totalPages}</span>
                    <button type="button" disabled={page >= totalPages} onClick={() => setPage((value) => value + 1)}>Next</button>
                  </nav>
                )}
              </footer>
            </>
          )}
        </section>
      </div>

      {selectedCustomer && (
        <CustomerDetailsDialog
          customer={details}
          loading={detailsLoading}
          error={detailsError}
          onClose={() => { setSelectedCustomer(null); setDetails(null); }}
        />
      )}
      {statusCustomer && (
        <AccountStatusDialog
          customer={statusCustomer}
          busy={statusBusy}
          error={statusError}
          onClose={() => { if (!statusBusy) setStatusCustomer(null); }}
          onConfirm={changeAccountStatus}
        />
      )}
    </main>
  );
}
