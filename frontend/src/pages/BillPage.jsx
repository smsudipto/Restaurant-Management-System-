import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import AlertMessage from "../components/common/AlertMessage.jsx";
import FoodImage from "../components/foods/FoodImage.jsx";
import { formatPrice } from "../components/foods/foodUtils.js";
import { formatOrderDate } from "../components/orders/orderUtils.js";
import { billingErrorMessage, generateBill } from "../services/billingService.js";
import "../styles/billing.css";

export default function BillPage() {
  const { orderId } = useParams();
  const [bill, setBill] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    generateBill(orderId)
      .then((data) => active && setBill(data))
      .catch((requestError) => active && setError(billingErrorMessage(requestError)))
      .finally(() => active && setLoading(false));
    return () => { active = false; };
  }, [orderId]);

  if (loading) {
    return <main className="billing-page"><div className="billing-loading">Preparing your bill...</div></main>;
  }
  if (error) {
    return (
      <main className="billing-page">
        <div className="billing-shell">
          <AlertMessage>{error}</AlertMessage>
          <Link className="billing-button billing-button-secondary" to={`/my-orders/${orderId}`}>Back to order</Link>
        </div>
      </main>
    );
  }

  return (
    <main className="billing-page">
      <div className="billing-shell">
        <div className="billing-toolbar no-print">
          <Link className="billing-back" to={`/my-orders/${orderId}`}>← Back to order</Link>
          <button className="billing-button billing-button-secondary" type="button" onClick={() => window.print()}>
            Print / Save PDF
          </button>
        </div>
        <article className="bill-document">
          <header className="bill-header">
            <div>
              <span className="billing-eyebrow">RESTAURANT BILL</span>
              <h1>{bill.bill_number}</h1>
            </div>
            <div className="bill-meta">
              <span><small>Order</small><strong>{bill.order_number}</strong></span>
              <span><small>Bill date</small><strong>{formatOrderDate(bill.created_at)}</strong></span>
              <span><small>Customer</small><strong>{bill.customer.full_name}</strong></span>
            </div>
          </header>
          <section className="bill-items" aria-label="Billed items">
            {bill.items.map((item) => (
              <div className="bill-item" key={item.id}>
                <FoodImage image={item.food_image} name={item.food_name} className="bill-item-image" />
                <div>
                  <h2>{item.food_name}</h2>
                  <p>{formatPrice(item.unit_price)} × {item.quantity}</p>
                </div>
                <strong>{formatPrice(item.item_subtotal)}</strong>
              </div>
            ))}
          </section>
          <aside className="bill-totals">
            <div><span>Subtotal</span><strong>{formatPrice(bill.subtotal)}</strong></div>
            <div><span>Tax</span><strong>{formatPrice(bill.tax_amount)}</strong></div>
            <div><span>Discount</span><strong>{formatPrice(bill.discount_amount)}</strong></div>
            <div><span>Delivery charge</span><strong>{formatPrice(bill.delivery_charge)}</strong></div>
            <div className="bill-grand-total"><span>Grand total</span><strong>{formatPrice(bill.total_amount)}</strong></div>
          </aside>
          {bill.is_payable ? (
            <Link className="billing-button billing-button-primary no-print" to={`/payment/${bill.id}`}>
              Proceed to payment
            </Link>
          ) : (
            <span className="billing-paid-label no-print">This bill has already been paid</span>
          )}
        </article>
      </div>
    </main>
  );
}
