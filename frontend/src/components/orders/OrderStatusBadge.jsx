import { ORDER_STATUSES } from "../../services/orderService.js";

const labels = Object.fromEntries(
  ORDER_STATUSES.map(({ value, label }) => [value, label]),
);

export default function OrderStatusBadge({ status }) {
  const label = labels[status] ?? status;
  return (
    <span className={`order-status order-status-${status}`}>
      {label}
    </span>
  );
}
