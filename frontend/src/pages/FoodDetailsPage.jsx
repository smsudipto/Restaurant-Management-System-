import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import AlertMessage from "../components/common/AlertMessage.jsx";
import FoodDetails from "../components/foods/FoodDetails.jsx";
import FoodFormModal from "../components/foods/FoodFormModal.jsx";
import { foodErrorMessage } from "../components/foods/foodUtils.js";
import { getFood, updateFood } from "../services/foodService.js";
import { useAuth } from "../context/AuthContext.jsx";

export default function FoodDetailsPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const admin = user?.role === "admin";
  const [food, setFood] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState("");

  const loadFood = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setFood(await getFood(id));
    } catch (requestError) {
      setError(foodErrorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadFood();
  }, [loadFood]);

  async function saveFood(data) {
    setSaving(true);
    try {
      await updateFood(id, data);
      setFormOpen(false);
      setNotice("Food item updated successfully.");
      await loadFood();
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return <main className="food-details-page"><div className="food-loading"><span className="food-spinner" /> Loading dish...</div></main>;
  }
  if (error || !food) {
    return (
      <main className="food-details-page">
        <div className="food-details-error">
          <AlertMessage>{error || "This dish could not be found."}</AlertMessage>
          <Link className="food-back-link" to={admin ? "/admin/foods" : "/menu"}>← Back to {admin ? "food management" : "menu"}</Link>
        </div>
      </main>
    );
  }
  return (
    <>
      {notice && <div className="food-toast" role="status">{notice}</div>}
      <FoodDetails food={food} admin={admin} onEdit={() => setFormOpen(true)} />
      {formOpen && (
        <FoodFormModal
          food={food}
          busy={saving}
          onClose={() => { if (!saving) setFormOpen(false); }}
          onSubmit={saveFood}
        />
      )}
    </>
  );
}
