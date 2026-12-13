import { useEffect, useMemo, useState } from "react";
import AlertMessage from "../components/common/AlertMessage.jsx";
import FoodCard from "../components/foods/FoodCard.jsx";
import { foodErrorMessage } from "../components/foods/foodUtils.js";
import { getCategories } from "../services/categoryService.js";
import { getFoods } from "../services/foodService.js";
import "../styles/food.css";

export default function Menu() {
  const [foods, setFoods] = useState([]);
  const [categories, setCategories] = useState([]);
  const [search, setSearch] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("");
  const [loading, setLoading] = useState(true);
  const [foodError, setFoodError] = useState("");
  const [categoryError, setCategoryError] = useState("");

  useEffect(() => {
    let active = true;
    Promise.all([
      getFoods({ is_available: "true" })
        .then((data) => { if (active) setFoods(data); })
        .catch((error) => { if (active) setFoodError(foodErrorMessage(error)); }),
      getCategories()
        .then((data) => { if (active) setCategories(data); })
        .catch((error) => { if (active) setCategoryError(foodErrorMessage(error)); }),
    ])
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  const visibleFoods = useMemo(() => {
    const normalized = search.trim().toLocaleLowerCase();
    return foods.filter((food) =>
      (!selectedCategory || String(food.category) === selectedCategory) &&
      (!normalized || food.name.toLocaleLowerCase().includes(normalized)),
    );
  }, [foods, search, selectedCategory]);

  return (
    <main className="public-food-menu">
      <header className="menu-hero">
        <span className="food-eyebrow">GATHER & GRAIN · FRESH FROM OUR KITCHEN</span>
        <h1>Our Delicious <em>Menu</em></h1>
        <p>Explore our freshly prepared dishes and discover your favourites.</p>
      </header>
      <section className="menu-content">
        <div className="menu-toolbar">
          <div className="menu-category-filters" aria-label="Filter by category">
            <button type="button" className={!selectedCategory ? "is-selected" : ""} onClick={() => setSelectedCategory("")}>All</button>
            {categories.map((category) => (
              <button
                type="button"
                key={category.id}
                className={selectedCategory === String(category.id) ? "is-selected" : ""}
                onClick={() => setSelectedCategory(String(category.id))}
              >{category.name}</button>
            ))}
          </div>
          <label className="menu-search">
            <span aria-hidden="true">⌕</span>
            <input type="search" aria-label="Search food by name" placeholder="Find a favourite..." value={search} onChange={(event) => setSearch(event.target.value)} />
            {search && <button type="button" aria-label="Clear search" onClick={() => setSearch("")}>×</button>}
          </label>
        </div>

        {categoryError && <AlertMessage>{categoryError}</AlertMessage>}
        {foodError && (
          <div className="food-menu-error">
            <AlertMessage>{foodError}</AlertMessage>
            <button type="button" className="food-button food-button-secondary" onClick={() => window.location.reload()}>Retry</button>
          </div>
        )}
        {loading ? (
          <div className="food-loading" role="status"><span className="food-spinner" /> Preparing the menu...</div>
        ) : !foodError && visibleFoods.length ? (
          <div className="food-card-grid customer-food-grid">
            {visibleFoods.map((food) => (
              <FoodCard key={food.id} food={food} detailsPath={`/menu/${food.id}`} />
            ))}
          </div>
        ) : !foodError ? (
          <div className="food-empty food-menu-empty">
            <span className="food-empty-symbol">✦</span>
            <h2>{foods.length ? "No dishes match your search" : "Our menu is being prepared"}</h2>
            <p>{foods.length ? "Try another dish name or category." : "Please check back soon for fresh selections."}</p>
            {(search || selectedCategory) && (
              <button type="button" className="food-text-button" onClick={() => { setSearch(""); setSelectedCategory(""); }}>Clear filters</button>
            )}
          </div>
        ) : null}
      </section>
    </main>
  );
}
