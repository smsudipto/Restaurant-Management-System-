import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import AlertMessage from "../components/common/AlertMessage.jsx";
import { formatPrice } from "../components/foods/foodUtils.js";
import {
  PAYMENT_METHODS,
  billingErrorMessage,
  createPayment,
  getBillDetails,
} from "../services/billingService.js";
import "../styles/billing.css";

export default function PaymentPage() {
  const { billId } = useParams();
  const navigate = useNavigate();
  const [bill, setBill] = useState(null);
  const [method, setMethod] = useState("cash");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    getBillDetails(billId)
      .then((data) => active && setBill(data))
      .catch((requestError) => active && setError(billingErrorMessage(requestError)))
      .finally(() => active && setLoading(false));
    return () => { active = false; };
  }, [billId]);

  async function submitPayment(event) {
    event.preventDefault();
    if (submitting) return;
    setSubmitting(true);
    setError("");
    try {
      const payment = await createPayment({ bill_id: Number(billId), payment_method: method });
      navigate(`/payment/result/${payment.id}`, { replace: true });
    } catch (requestError) {
      setError(billingErrorMessage(requestError));
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) return <main className="billing-page"><div className="billing-loading">Loading payment options...</div></main>;

  return (
    <main className="billing-page">
      <div className="billing-shell payment-shell">
        <Link className="billing-back" to={bill ? `/my-orders/${bill.order}/bill` : "/my-orders"}>← Back to bill</Link>
        <header className="billing-page-header">
          <span className="billing-eyebrow">SIMULATED PAYMENT</span>
          <h1>Choose <em>payment method</em></h1>
          <p>No card details, PIN, password, or OTP are collected.</p>
        </header>
        {error && <AlertMessage>{error}</AlertMessage>}
        {bill && (
          <form className="payment-layout" onSubmit={submitPayment}>
            <section className="payment-methods" aria-label="Payment methods">
              {PAYMENT_METHODS.map((option) => (
                <label className={`payment-method ${method === option.value ? "is-selected" : ""}`} key={option.value}>
                  <input
                    type="radio"
                    name="payment_method"
                    value={option.value}
                    checked={method === option.value}
                    onChange={() => setMethod(option.value)}
                  />
                  <span className="payment-method-icon" aria-hidden="true">
                    {option.value === "cash" ? "৳" : option.value === "card" ? "◫" : "▣"}
                  </span>
                  <span>
                    <strong>{option.label}</strong>
                    <small>{option.description}</small>
                  </span>
                </label>
              ))}
            </section>
            <aside className="payment-summary">
              <span className="billing-card-label">Payment summary</span>
              <dl>
                <div><dt>Bill number</dt><dd>{bill.bill_number}</dd></div>
                <div><dt>Order number</dt><dd>{bill.order_number}</dd></div>
                <div><dt>Selected method</dt><dd>{PAYMENT_METHODS.find((item) => item.value === method)?.label}</dd></div>
                <div className="payment-total"><dt>Total</dt><dd>{formatPrice(bill.total_amount)}</dd></div>
              </dl>
              <button className="billing-button billing-button-primary payment-submit" type="submit" disabled={submitting || !bill.is_payable}>
                {submitting ? "Processing simulation..." : "Confirm Simulated Payment"}
              </button>
            </aside>
          </form>
        )}
      </div>
    </main>
  );
}
