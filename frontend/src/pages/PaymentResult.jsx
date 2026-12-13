import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import AlertMessage from "../components/common/AlertMessage.jsx";
import { formatPrice } from "../components/foods/foodUtils.js";
import { formatOrderDate } from "../components/orders/orderUtils.js";
import { useAuth } from "../context/AuthContext.jsx";
import {
  billingErrorMessage,
  getAdminPaymentDetails,
  getPaymentDetails,
} from "../services/billingService.js";
import "../styles/billing.css";

export default function PaymentResult() {
  const { paymentId } = useParams();
  const { user } = useAuth();
  const admin = user?.role === "admin";
  const [payment, setPayment] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    const load = admin
      ? getAdminPaymentDetails(paymentId)
      : getPaymentDetails(paymentId);
    load
      .then((data) => active && setPayment(data))
      .catch((requestError) => active && setError(billingErrorMessage(requestError)));
    return () => { active = false; };
  }, [admin, paymentId]);

  if (error) {
    return <main className="billing-page"><div className="billing-shell"><AlertMessage>{error}</AlertMessage></div></main>;
  }
  if (!payment) return <main className="billing-page"><div className="billing-loading">Loading payment result...</div></main>;

  const paid = payment.status === "paid";
  return (
    <main className="billing-page">
      <div className="billing-shell payment-result-shell">
        <section className={`payment-result-card ${paid ? "is-paid" : "is-pending"}`}>
          <div className="payment-result-icon" aria-hidden="true">{paid ? "✓" : "…"} </div>
          <span className="billing-eyebrow">{paid ? "SIMULATION COMPLETE" : "AWAITING CONFIRMATION"}</span>
          <h1>{paid ? "Simulated payment successful" : "Payment pending"}</h1>
          <p>{paid ? "The backend accepted this demo transaction and recorded it as paid." : "This payment is pending and requires the appropriate confirmation."}</p>
          <dl className="payment-result-details">
            <div><dt>Payment reference</dt><dd>{payment.payment_reference}</dd></div>
            <div><dt>Order</dt><dd>{payment.order_number}</dd></div>
            <div><dt>Bill</dt><dd>{payment.bill_number}</dd></div>
            <div><dt>Method</dt><dd>{payment.payment_method_label}</dd></div>
            <div><dt>Amount</dt><dd>{formatPrice(payment.amount)}</dd></div>
            <div><dt>Date & time</dt><dd>{formatOrderDate(payment.paid_at || payment.created_at)}</dd></div>
          </dl>
          <div className="payment-result-actions">
            <Link className="billing-button billing-button-primary" to={admin ? "/admin/payments" : "/my-payments"}>
              {admin ? "Payment management" : "Payment history"}
            </Link>
            <Link className="billing-button billing-button-secondary" to={admin ? "/admin/orders" : "/my-orders"}>
              {admin ? "Order management" : "My orders"}
            </Link>
          </div>
        </section>
      </div>
    </main>
  );
}
