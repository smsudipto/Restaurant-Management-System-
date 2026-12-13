import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import AlertMessage from "../components/common/AlertMessage.jsx";
import { formatPrice } from "../components/foods/foodUtils.js";
import { formatOrderDate } from "../components/orders/orderUtils.js";
import { billingErrorMessage, getAdminPayments } from "../services/billingService.js";
import "../styles/billing.css";

const emptyStats = {
  total_bills: 0,
  total_payments: 0,
  paid_payments: 0,
  pending_payments: 0,
  total_paid_amount: "0.00",
};

export default function AdminPayments() {
  const [page, setPage] = useState(1);
  const [draft, setDraft] = useState({ search: "", payment_method: "", status: "", date_from: "", date_to: "" });
  const [filters, setFilters] = useState(draft);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    const params = { page };
    Object.entries(filters).forEach(([key, value]) => { if (value) params[key] = value; });
    getAdminPayments(params)
      .then((response) => active && setData(response))
      .catch((requestError) => active && setError(billingErrorMessage(requestError)))
      .finally(() => active && setLoading(false));
    return () => { active = false; };
  }, [filters, page]);

  function applyFilters(event) {
    event.preventDefault();
    setPage(1);
    setFilters(draft);
  }

  function resetFilters() {
    const cleared = { search: "", payment_method: "", status: "", date_from: "", date_to: "" };
    setDraft(cleared);
    setFilters(cleared);
    setPage(1);
  }

  const payments = data?.results ?? [];
  const stats = data?.stats ?? emptyStats;
  const totalPages = data?.count ? Math.ceil(data.count / 10) : 0;

  return (
    <main className="billing-page admin-billing-page">
      <div className="billing-shell">
        <header className="billing-page-header">
          <span className="billing-eyebrow">OPERATIONS · BILLING DESK</span>
          <h1>Billing & <em>payments</em></h1>
          <p>Monitor simulated transactions and generated bills.</p>
        </header>
        <section className="billing-stats" aria-label="Payment statistics">
          <Stat label="Total bills" value={stats.total_bills} />
          <Stat label="Total payments" value={stats.total_payments} />
          <Stat label="Paid" value={stats.paid_payments} />
          <Stat label="Pending" value={stats.pending_payments} />
          <Stat label="Paid amount" value={formatPrice(stats.total_paid_amount)} />
        </section>
        <section className="admin-payment-panel">
          <form className="admin-payment-filters" onSubmit={applyFilters}>
            <label><span>Search</span><input type="search" placeholder="Reference, order, bill, customer" value={draft.search} onChange={(event) => setDraft({ ...draft, search: event.target.value })} /></label>
            <label><span>Method</span><select value={draft.payment_method} onChange={(event) => setDraft({ ...draft, payment_method: event.target.value })}><option value="">All methods</option><option value="cash">Cash</option><option value="card">Card</option><option value="mobile_banking">Mobile Banking</option></select></label>
            <label><span>Status</span><select value={draft.status} onChange={(event) => setDraft({ ...draft, status: event.target.value })}><option value="">All statuses</option><option value="pending">Pending</option><option value="paid">Paid</option></select></label>
            <label><span>From</span><input type="date" value={draft.date_from} onChange={(event) => setDraft({ ...draft, date_from: event.target.value })} /></label>
            <label><span>To</span><input type="date" value={draft.date_to} onChange={(event) => setDraft({ ...draft, date_to: event.target.value })} /></label>
            <div className="admin-payment-filter-actions"><button className="billing-button billing-button-primary" type="submit">Apply</button><button className="billing-button billing-button-secondary" type="button" onClick={resetFilters}>Reset</button></div>
          </form>
          {error && <AlertMessage>{error}</AlertMessage>}
          <div className="admin-payment-table-wrap">
            {loading ? (
              <div className="billing-loading">Loading payments...</div>
            ) : payments.length === 0 ? (
              <div className="billing-empty"><h2>No payments found</h2><p>Try changing the filters.</p></div>
            ) : (
              <table className="admin-payment-table">
                <thead><tr><th>Payment reference</th><th>Bill / order</th><th>Customer</th><th>Method</th><th>Amount</th><th>Status</th><th>Date</th><th>Actions</th></tr></thead>
                <tbody>{payments.map((payment) => (
                  <tr key={payment.id}>
                    <td><strong>{payment.payment_reference}</strong></td>
                    <td><strong>{payment.bill_number}</strong><small>{payment.order_number}</small></td>
                    <td>{payment.customer.full_name}<small>{payment.customer.email}</small></td>
                    <td>{payment.payment_method_label}</td>
                    <td className="admin-payment-amount">{formatPrice(payment.amount)}</td>
                    <td><span className={`payment-status payment-status-${payment.status}`}>{payment.status_label}</span></td>
                    <td>{formatOrderDate(payment.created_at)}</td>
                    <td><Link className="billing-view-link" to={`/admin/payments/${payment.id}`}>View</Link></td>
                  </tr>
                ))}</tbody>
              </table>
            )}
          </div>
        </section>
        {totalPages > 1 && <nav className="billing-pagination"><button type="button" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button><span>Page {page} of {totalPages}</span><button type="button" disabled={page >= totalPages} onClick={() => setPage(page + 1)}>Next</button></nav>}
      </div>
    </main>
  );
}

function Stat({ label, value }) {
  return <article className="billing-stat"><span>{label}</span><strong>{value}</strong></article>;
}
