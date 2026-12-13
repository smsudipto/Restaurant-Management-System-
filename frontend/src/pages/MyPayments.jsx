import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import AlertMessage from "../components/common/AlertMessage.jsx";
import { formatPrice } from "../components/foods/foodUtils.js";
import { formatOrderDate } from "../components/orders/orderUtils.js";
import { billingErrorMessage, getMyPayments } from "../services/billingService.js";
import "../styles/billing.css";

export default function MyPayments() {
  const [data, setData] = useState(null);
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);
    getMyPayments({ page })
      .then((response) => active && setData(response))
      .catch((requestError) => active && setError(billingErrorMessage(requestError)))
      .finally(() => active && setLoading(false));
    return () => { active = false; };
  }, [page]);

  const payments = data?.results ?? [];
  const totalPages = data?.count ? Math.ceil(data.count / 10) : 0;

  return (
    <main className="billing-page">
      <div className="billing-shell">
        <header className="billing-page-header">
          <span className="billing-eyebrow">YOUR TABLE · PAYMENTS</span>
          <h1>Payment <em>history</em></h1>
          <p>Review your simulated payment transactions.</p>
        </header>
        {error && <AlertMessage>{error}</AlertMessage>}
        {loading ? (
          <div className="billing-loading">Loading payments...</div>
        ) : payments.length === 0 ? (
          <section className="billing-empty"><h2>No payments yet</h2><p>Completed payments will appear here.</p></section>
        ) : (
          <section className="payment-history-list">
            {payments.map((payment) => (
              <article className="payment-history-card" key={payment.id}>
                <div>
                  <span className="billing-card-label">Payment reference</span>
                  <h2>{payment.payment_reference}</h2>
                  <small>{payment.bill_number} · {payment.order_number}</small>
                </div>
                <div><small>Method</small><strong>{payment.payment_method_label}</strong></div>
                <div><small>Amount</small><strong>{formatPrice(payment.amount)}</strong></div>
                <div><span className={`payment-status payment-status-${payment.status}`}>{payment.status_label}</span></div>
                <div><small>Date</small><strong>{formatOrderDate(payment.created_at)}</strong></div>
                <Link className="billing-button billing-button-secondary" to={`/payment/result/${payment.id}`}>View details</Link>
              </article>
            ))}
          </section>
        )}
        {totalPages > 1 && (
          <nav className="billing-pagination">
            <button type="button" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
            <span>Page {page} of {totalPages}</span>
            <button type="button" disabled={page >= totalPages} onClick={() => setPage(page + 1)}>Next</button>
          </nav>
        )}
      </div>
    </main>
  );
}
