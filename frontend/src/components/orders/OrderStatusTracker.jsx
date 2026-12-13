import OrderStatusBadge from "./OrderStatusBadge.jsx";

const trackingSteps = [
  { value: "pending", label: "Pending" },
  { value: "confirmed", label: "Confirmed" },
  { value: "preparing", label: "Preparing" },
  { value: "ready", label: "Ready" },
  { value: "completed", label: "Completed" },
];

export default function OrderStatusTracker({ status }) {
  if (status === "cancelled") {
    return (
      <div className="order-cancelled-state">
        <OrderStatusBadge status={status} />
        <span>This order has been cancelled.</span>
      </div>
    );
  }

  const currentStep = trackingSteps.findIndex((step) => step.value === status);
  return (
    <ol className="order-status-tracker" aria-label="Order progress">
      {trackingSteps.map((step, index) => {
        const complete = currentStep >= 0 && index < currentStep;
        const current = index === currentStep;
        return (
          <li
            className={[
              complete ? "is-complete" : "",
              current ? "is-current" : "",
            ].filter(Boolean).join(" ")}
            key={step.value}
          >
            <span className="order-tracker-marker" />
            <span>{step.label}</span>
          </li>
        );
      })}
    </ol>
  );
}
