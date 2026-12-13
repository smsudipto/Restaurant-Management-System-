import { useCallback, useEffect, useMemo, useState } from "react";
import AlertMessage from "../components/common/AlertMessage.jsx";
import FoodCard from "../components/foods/FoodCard.jsx";
import FoodFormModal from "../components/foods/FoodFormModal.jsx";
import FoodImage from "../components/foods/FoodImage.jsx";
import { foodErrorMessage } from "../components/foods/foodUtils.js";
import { getCategories } from "../services/categoryService.js";
import {
  createFood,
  deleteFood,
  getFoods,
  setFoodAvailability,
  updateFood,
} from "../services/foodService.js";
import "../styles/food.css";

export default function FoodManagement() {
  const [foods, setFoods] = useState([]);
  const [categories, setCategories] = useState([]);
  const [categoriesLoading, setCategoriesLoading] = useState(true);
  const [categoriesError, setCategoriesError] = useState("");
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [actionError, setActionError] = useState("");
  const [notice, setNotice] = useState("");
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [availabilityFilter, setAvailabilityFilter] = useState("all");
  const [sortBy, setSortBy] = useState("name");
  const [formFood, setFormFood] = useState(null);
  const [formOpen, setFormOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [deletingFood, setDeletingFood] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [availabilityBusy, setAvailabilityBusy] = useState(null);

  const loadFoods = useCallback(async () => {
    setLoading(true);
    setLoadError("");
    try {
      setFoods(await getFoods());
    } catch (error) {
      setLoadError(foodErrorMessage(error));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadFoods(); }, [loadFoods]);
  useEffect(() => {
    let active = true;
    getCategories()
      .then((data) => { if (active) setCategories(data); })
      .catch((error) => { if (active) setCategoriesError(foodErrorMessage(error)); })
      .finally(() => { if (active) setCategoriesLoading(false); });
    return () => { active = false; };
  }, []);
  useEffect(() => {
    if (!deletingFood) return undefined;
    function onKeyDown(event) {
      if (event.key === "Escape" && !deleting) {
        setDeletingFood(null);
        setActionError("");
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [deletingFood, deleting]);
  useEffect(() => {
    if (!notice) return undefined;
    const timer = window.setTimeout(() => setNotice(""), 3500);
    return () => window.clearTimeout(timer);
  }, [notice]);

  const filteredFoods = useMemo(() => {
    const normalized = search.trim().toLocaleLowerCase();
    return foods
      .filter((food) => !normalized || food.name.toLocaleLowerCase().includes(normalized))
      .filter((food) => !categoryFilter || String(food.category) === categoryFilter)
      .filter((food) => availabilityFilter === "all" ||
        food.is_available === (availabilityFilter === "available"))
      .sort((first, second) => sortBy === "price"
        ? Number(first.price) - Number(second.price)
        : first.name.localeCompare(second.name));
  }, [foods, search, categoryFilter, availabilityFilter, sortBy]);

  async function saveFood(data) {
    setSaving(true);
    setActionError("");
    try {
      if (formFood) {
        await updateFood(formFood.id, data);
        setNotice("Food item updated successfully.");
      } else {
        await createFood(data);
        setNotice("Food item created successfully.");
      }
      setFormOpen(false);
      setFormFood(null);
      await loadFoods();
    } finally {
      setSaving(false);
    }
  }

  async function confirmDelete() {
    if (!deletingFood) return;
    setDeleting(true);
    setActionError("");
    try {
      await deleteFood(deletingFood.id);
      setDeletingFood(null);
      setNotice("Food item deleted successfully.");
      await loadFoods();
    } catch (error) {
      setActionError(foodErrorMessage(error));
    } finally {
      setDeleting(false);
    }
  }

  async function toggleAvailability(food) {
    setAvailabilityBusy(food.id);
    setActionError("");
    try {
      await setFoodAvailability(food.id, !food.is_available);
      setNotice(`${food.name} is now ${food.is_available ? "unavailable" : "available"}.`);
      await loadFoods();
    } catch (error) {
      setActionError(foodErrorMessage(error));
    } finally {
      setAvailabilityBusy(null);
    }
  }

  function openCreate() {
    setFormFood(null);
    setFormOpen(true);
  }

  function openEdit(food) {
    setFormFood(food);
    setFormOpen(true);
  }

  return (
    <main className="food-management-page">
      <div className="food-page-inner">
        <header className="food-management-header">
          <div>
            <span className="food-eyebrow">RESTAURANT MENU</span>
            <h1>Food Management</h1>
            <p>Manage your restaurant menu, food details, prices and availability.</p>
          </div>
          <button type="button" className="food-button food-button-primary" onClick={openCreate}>
            <span aria-hidden="true">＋</span> Add New Food
          </button>
        </header>

        {notice && <div className="food-toast" role="status">{notice}</div>}
        {actionError && !deletingFood && <AlertMessage>{actionError}</AlertMessage>}

        <section className="food-stats" aria-label="Food statistics">
          <article><span>Total food items</span><strong>{foods.length}</strong></article>
          <article><span>Available</span><strong>{foods.filter((food) => food.is_available).length}</strong></article>
          <article><span>Unavailable</span><strong>{foods.filter((food) => !food.is_available).length}</strong></article>
        </section>

        <section className="food-list-panel">
          <div className="food-list-toolbar">
            <div>
              <h2>Menu items</h2>
              <p>{filteredFoods.length} {filteredFoods.length === 1 ? "item" : "items"} shown</p>
            </div>
            <div className="food-filters">
              <label className="food-search">
                <span aria-hidden="true">⌕</span>
                <input type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search food..." aria-label="Search food by name" />
                {search && <button type="button" aria-label="Clear search" onClick={() => setSearch("")}>×</button>}
              </label>
              <select aria-label="Filter by category" value={categoryFilter} onChange={(event) => setCategoryFilter(event.target.value)}>
                <option value="">All categories</option>
                {categories.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}
              </select>
              <select aria-label="Filter by availability" value={availabilityFilter} onChange={(event) => setAvailabilityFilter(event.target.value)}>
                <option value="all">All statuses</option>
                <option value="available">Available</option>
                <option value="unavailable">Unavailable</option>
              </select>
              <select aria-label="Sort food items" value={sortBy} onChange={(event) => setSortBy(event.target.value)}>
                <option value="name">Name A–Z</option>
                <option value="price">Price low–high</option>
              </select>
            </div>
          </div>

          {loadError && (
            <div className="food-load-error">
              <AlertMessage>{loadError}</AlertMessage>
              <button type="button" className="food-button food-button-secondary" onClick={loadFoods}>Try again</button>
            </div>
          )}
          {loading ? (
            <div className="food-loading" role="status"><span className="food-spinner" /> Loading menu items...</div>
          ) : !loadError && foods.length === 0 ? (
            <div className="food-empty">
              <span className="food-empty-symbol">✦</span>
              <h2>Your menu is ready to grow</h2>
              <p>Add your first food item to start building the restaurant menu.</p>
              <button type="button" className="food-button food-button-primary" onClick={openCreate}>Add your first food</button>
            </div>
          ) : !loadError && filteredFoods.length === 0 ? (
            <div className="food-empty food-empty-compact">
              <h2>No matching dishes</h2>
              <p>Try changing the search or filters.</p>
              <button type="button" className="food-text-button" onClick={() => { setSearch(""); setCategoryFilter(""); setAvailabilityFilter("all"); }}>Clear filters</button>
            </div>
          ) : !loadError ? (
            <div className="food-card-grid food-admin-grid">
              {filteredFoods.map((food) => (
                <FoodCard
                  key={food.id}
                  food={food}
                  admin
                  detailsPath={`/admin/foods/${food.id}`}
                  onEdit={openEdit}
                  onDelete={(food) => { setActionError(""); setDeletingFood(food); }}
                  onToggleAvailability={toggleAvailability}
                  availabilityBusy={availabilityBusy === food.id}
                />
              ))}
            </div>
          ) : null}
        </section>
      </div>

      {formOpen && (
        <FoodFormModal
          food={formFood}
          busy={saving}
          availableCategories={categories}
          categoriesLoading={categoriesLoading}
          categoriesError={categoriesError}
          onClose={() => { if (!saving) { setFormOpen(false); setFormFood(null); } }}
          onSubmit={saveFood}
        />
      )}
      {deletingFood && (
        <div className="food-dialog-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget && !deleting) setDeletingFood(null); }}>
          <section className="food-dialog food-delete-dialog" role="alertdialog" aria-modal="true" aria-labelledby="food-delete-title">
            <span className="food-delete-mark">!</span>
            <h2 id="food-delete-title">Delete this menu item?</h2>
            <div className="food-delete-item">
              <FoodImage image={deletingFood.image} name={deletingFood.name} />
              <strong>{deletingFood.name}</strong>
            </div>
            <p>This will permanently remove this food item from your menu.</p>
            {actionError && <AlertMessage>{actionError}</AlertMessage>}
            <div className="food-dialog-actions">
              <button type="button" className="food-button food-button-secondary" onClick={() => setDeletingFood(null)} disabled={deleting}>Cancel</button>
              <button type="button" className="food-button food-button-danger" onClick={confirmDelete} disabled={deleting}>
                {deleting && <span className="food-spinner" />} {deleting ? "Deleting..." : "Delete food"}
              </button>
            </div>
          </section>
        </div>
      )}
    </main>
  );
}
