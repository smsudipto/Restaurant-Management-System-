import { useEffect, useState } from "react";
import AlertMessage from "../common/AlertMessage.jsx";
import { getCategories } from "../../services/categoryService.js";
import FoodImage from "./FoodImage.jsx";
import { foodErrorMessage, foodImageUrl } from "./foodUtils.js";

export default function FoodFormModal({
  food,
  busy,
  onClose,
  onSubmit,
  availableCategories,
  categoriesLoading: providedCategoriesLoading = false,
  categoriesError: providedCategoriesError = "",
}) {
  const [fetchedCategories, setFetchedCategories] = useState([]);
  const [fetchedCategoriesLoading, setFetchedCategoriesLoading] = useState(false);
  const [fetchedCategoriesError, setFetchedCategoriesError] = useState("");
  const [formError, setFormError] = useState("");
  const [name, setName] = useState(food?.name || "");
  const [description, setDescription] = useState(food?.description || "");
  const [categoryId, setCategoryId] = useState(food?.category || "");
  const [price, setPrice] = useState(food?.price || "");
  const [isAvailable, setIsAvailable] = useState(food?.is_available ?? true);
  const [imageFile, setImageFile] = useState(null);
  const [preview, setPreview] = useState(food?.image ? foodImageUrl(food.image) : "");
  const categories = availableCategories ?? fetchedCategories;
  const categoriesLoading = availableCategories === undefined
    ? fetchedCategoriesLoading
    : providedCategoriesLoading;
  const categoryError = providedCategoriesError || fetchedCategoriesError;

  useEffect(() => {
    if (!food && !categoryId && categories.length) {
      setCategoryId(String(categories[0].id));
    }
  }, [categories, categoryId, food]);

  useEffect(() => {
    if (availableCategories !== undefined) return undefined;
    let active = true;
    setFetchedCategoriesLoading(true);
    getCategories()
      .then((data) => {
        if (active) {
          setFetchedCategories(data);
        }
      })
      .catch((error) => {
        if (active) setFetchedCategoriesError(foodErrorMessage(error));
      })
      .finally(() => {
        if (active) setFetchedCategoriesLoading(false);
      });
    return () => { active = false; };
  }, [availableCategories, food]);

  useEffect(() => {
    if (!imageFile) return undefined;
    const objectUrl = URL.createObjectURL(imageFile);
    setPreview(objectUrl);
    return () => URL.revokeObjectURL(objectUrl);
  }, [imageFile]);

  useEffect(() => {
    function onKeyDown(event) {
      if (event.key === "Escape" && !busy) onClose();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [busy, onClose]);

  async function handleSubmit(event) {
    event.preventDefault();
    setFormError("");
    if (!name.trim() || !description.trim()) {
      setFormError("Enter a food name and description.");
      return;
    }
    if (!categoryId) {
      setFormError("Select a category.");
      return;
    }
    if (!Number.isFinite(Number(price)) || Number(price) <= 0) {
      setFormError("Price must be greater than zero.");
      return;
    }
    if (!food && !imageFile) {
      setFormError("Choose a food image.");
      return;
    }
    if (imageFile && imageFile.size > 5 * 1024 * 1024) {
      setFormError("Food images must be 5 MB or smaller.");
      return;
    }

    const data = new FormData();
    data.append("name", name.trim());
    data.append("description", description.trim());
    data.append("category", categoryId);
    data.append("price", Number(price).toFixed(2));
    data.append("is_available", String(isAvailable));
    if (imageFile) data.append("image", imageFile);

    try {
      await onSubmit(data);
    } catch (error) {
      setFormError(foodErrorMessage(error));
    }
  }

  return (
    <div
      className="food-dialog-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !busy) onClose();
      }}
    >
      <section className="food-dialog" role="dialog" aria-modal="true" aria-labelledby="food-form-title">
        <button className="food-dialog-close" type="button" aria-label="Close dialog" onClick={onClose} disabled={busy}>×</button>
        <span className="food-eyebrow">MENU EDITOR</span>
        <h2 id="food-form-title">{food ? "Edit Food Item" : "Add New Food"}</h2>
        <p className="food-dialog-intro">Keep your menu details accurate and appetizing.</p>
        {categoryError && <AlertMessage>{categoryError}</AlertMessage>}
        {categoriesLoading && <div className="food-category-loading"><span className="food-spinner" /> Loading categories...</div>}
        {categories.length === 0 && !categoriesLoading && !categoryError && <AlertMessage>No categories found. Create a category before adding food.</AlertMessage>}
        <form className="food-form" onSubmit={handleSubmit}>
          <label>
            Food name
            <input maxLength={150} value={name} onChange={(event) => setName(event.target.value)} placeholder="e.g. Margherita Pizza" required disabled={busy} />
          </label>
          <label>
            Description
            <textarea rows="3" maxLength={2000} value={description} onChange={(event) => setDescription(event.target.value)} placeholder="Describe the dish and its ingredients..." required disabled={busy} />
          </label>
          <div className="food-form-row">
            <label>
              Category
              <select value={categoryId} onChange={(event) => setCategoryId(event.target.value)} required disabled={busy || categoriesLoading || categories.length === 0}>
                {categories.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}
              </select>
            </label>
            <label>
              Price
              <input type="number" min="0.01" step="0.01" value={price} onChange={(event) => setPrice(event.target.value)} placeholder="0.00" required disabled={busy} />
            </label>
          </div>
          <div className="food-form-row food-image-row">
            <label className="food-upload-field">
              Food image {food && <span>(optional replacement)</span>}
              <input type="file" accept="image/jpeg,image/png,image/webp" onChange={(event) => setImageFile(event.target.files?.[0] || null)} disabled={busy} />
              <small>JPG, PNG or WebP · up to 5 MB</small>
            </label>
            <div className="food-form-preview">
              <FoodImage image={preview} name={name || "Selected food"} />
            </div>
          </div>
          <label className="food-availability-field">
            <span><strong>Available to customers</strong><small>Unavailable items are hidden from the public menu.</small></span>
            <button type="button" role="switch" aria-checked={isAvailable} className={`food-switch${isAvailable ? " is-on" : ""}`} onClick={() => setIsAvailable((value) => !value)} disabled={busy}><span /></button>
          </label>
          {formError && <AlertMessage>{formError}</AlertMessage>}
          <div className="food-dialog-actions">
            <button className="food-button food-button-secondary" type="button" onClick={onClose} disabled={busy}>Cancel</button>
            <button className="food-button food-button-primary" type="submit" disabled={busy || categoriesLoading || categories.length === 0}>
              {busy && <span className="food-spinner" />}
              {busy ? "Saving..." : food ? "Save Changes" : "Save Food"}
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
