import { Link } from "react-router-dom";
import AddToCartButton from "./AddToCartButton.jsx";
import FoodImage from "./FoodImage.jsx";
import { formatDate } from "./foodDate.js";
import { formatPrice } from "./foodUtils.js";

export default function FoodDetails({ food, admin = false, onEdit }) {
  return (
    <main className="food-details-page">
      <div className="food-details-wrap">
        <Link className="food-back-link" to={admin ? "/admin/foods" : "/menu"}>← Back to {admin ? "food management" : "menu"}</Link>
        <article className="food-details-card">
          <div className="food-details-image-wrap">
            <FoodImage image={food.image} name={food.name} className="food-details-image" />
          </div>
          <div className="food-details-copy">
            <span className="food-category-label">{food.category_name}</span>
            <h1>{food.name}</h1>
            <strong className="food-details-price">{formatPrice(food.price)}</strong>
            <p>{food.description}</p>
            {!admin && <AddToCartButton food={food} />}
            {admin && (
              <div className="food-details-admin-meta">
                <span className={`food-status ${food.is_available ? "food-status-available" : "food-status-unavailable"}`}>
                  <span /> {food.is_available ? "Available" : "Unavailable"}
                </span>
                <small>Created {formatDate(food.created_at)} · Updated {formatDate(food.updated_at)}</small>
                <button type="button" className="food-button food-button-primary" onClick={onEdit}>Edit Food</button>
              </div>
            )}
          </div>
        </article>
      </div>
    </main>
  );
}
