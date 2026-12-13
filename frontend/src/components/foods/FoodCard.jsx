import { Link } from "react-router-dom";
import AddToCartButton from "./AddToCartButton.jsx";
import FoodImage from "./FoodImage.jsx";
import { formatPrice } from "./foodUtils.js";

export default function FoodCard({
  food,
  admin = false,
  detailsPath,
  onEdit,
  onDelete,
  onToggleAvailability,
  availabilityBusy = false,
}) {
  return (
    <article className={`food-card${admin ? " food-card-admin" : ""}`}>
      <Link className="food-card-image-link" to={detailsPath} aria-label={`View ${food.name} details`}>
        <FoodImage image={food.image} name={food.name} className="food-card-image" />
      </Link>
      {admin && (
        <span className={`food-status ${food.is_available ? "food-status-available" : "food-status-unavailable"}`}>
          <span /> {food.is_available ? "Available" : "Unavailable"}
        </span>
      )}
      <div className="food-card-body">
        <div className="food-card-meta">
          <span className="food-category-label">{food.category_name}</span>
          <span className="food-card-price">{formatPrice(food.price)}</span>
        </div>
        <h2><Link to={detailsPath}>{food.name}</Link></h2>
        <p>{food.description}</p>
        {admin ? (
          <div className="food-admin-actions">
            <Link className="food-action-link" to={detailsPath}>View</Link>
            <button type="button" className="food-action-link" onClick={() => onEdit(food)}>Edit</button>
            <button type="button" className="food-action-link food-action-delete" onClick={() => onDelete(food)}>Delete</button>
            <button
              type="button"
              className={`food-switch${food.is_available ? " is-on" : ""}`}
              role="switch"
              aria-checked={food.is_available}
              aria-label={`${food.is_available ? "Mark unavailable" : "Mark available"}: ${food.name}`}
              disabled={availabilityBusy}
              onClick={() => onToggleAvailability(food)}
            >
              <span />
            </button>
          </div>
        ) : (
          <>
            <Link className="food-card-details" to={detailsPath}>View Details <span>→</span></Link>
            <AddToCartButton food={food} compact />
          </>
        )}
      </div>
    </article>
  );
}
