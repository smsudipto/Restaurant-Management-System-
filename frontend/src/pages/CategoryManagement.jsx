import { useCallback, useEffect, useMemo, useState } from "react";
import AlertMessage from "../components/common/AlertMessage.jsx";
import {
  createCategory,
  deleteCategory,
  getCategories,
  updateCategory,
} from "../services/categoryService.js";
import "../styles/category-management.css";

function Icon({ name, size = 18 }) {
  const paths = {
    category: <><rect x="3" y="3" width="7" height="7" rx="1" /><rect x="14" y="3" width="7" height="7" rx="1" /><rect x="3" y="14" width="7" height="7" rx="1" /><rect x="14" y="14" width="7" height="7" rx="1" /></>,
    plus: <><path d="M12 5v14M5 12h14" /></>,
    search: <><circle cx="11" cy="11" r="7" /><path d="m20 20-4-4" /></>,
    edit: <><path d="M12 20h9" /><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L8 18l-4 1 1-4Z" /></>,
    trash: <><path d="M3 6h18M8 6V4h8v2m3 0-1 14H6L5 6" /><path d="M10 11v5m4-5v5" /></>,
    close: <><path d="m18 6-12 12M6 6l12 12" /></>,
    refresh: <><path d="M20 7v5h-5M4 17v-5h5" /><path d="M5.5 9a7 7 0 0 1 11.6-2L20 12M4 12l2.9 5a7 7 0 0 0 11.6-2" /></>,
  };
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {paths[name]}
    </svg>
  );
}

function getErrorMessage(error) {
  const { response } = error;
  if (response?.status === 401) return "Your session has expired. Please sign in again.";
  if (response?.status === 403) return "You do not have permission to manage categories.";
  const data = response?.data;
  if (typeof data?.detail === "string") return data.detail;
  if (data && typeof data === "object") {
    const firstError = Object.values(data).flat(Infinity).find((value) => typeof value === "string");
    if (firstError) return firstError;
  }
  return "Something went wrong. Please try again.";
}

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "—"
    : date.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

function CategoryDialog({ mode, category, busy, onClose, onSubmit }) {
  const [name, setName] = useState(category?.name || "");
  const [error, setError] = useState("");

  useEffect(() => {
    function onKeyDown(event) {
      if (event.key === "Escape" && !busy) onClose();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [busy, onClose]);

  async function handleSubmit(event) {
    event.preventDefault();
    const trimmedName = name.trim();
    if (!trimmedName) {
      setError("Enter a category name.");
      return;
    }
    setError("");
    try {
      await onSubmit(trimmedName);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    }
  }

  return (
    <div
      className="category-dialog-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !busy) onClose();
      }}
    >
      <section
        className="category-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="category-dialog-title"
      >
        <button
          className="category-dialog-close"
          type="button"
          aria-label="Close dialog"
          onClick={onClose}
          disabled={busy}
        >
          <Icon name="close" />
        </button>
        <span className="category-dialog-icon"><Icon name="category" size={21} /></span>
        <h2 id="category-dialog-title">
          {mode === "create" ? "Create New Category" : "Edit Category"}
        </h2>
        <p>{mode === "create" ? "Add a category to organize your menu." : "Update the category name."}</p>
        <form onSubmit={handleSubmit}>
          <label htmlFor="category-name">Category name</label>
          <input
            id="category-name"
            autoFocus
            maxLength={100}
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="e.g. Desserts"
            required
            disabled={busy}
          />
          {error && <AlertMessage>{error}</AlertMessage>}
          <div className="category-dialog-actions">
            <button type="button" className="category-button category-button-quiet" onClick={onClose} disabled={busy}>
              Cancel
            </button>
            <button type="submit" className="category-button category-button-primary" disabled={busy}>
              {busy && <span className="category-spinner" aria-hidden="true" />}
              {busy ? "Saving..." : mode === "create" ? "Create Category" : "Save Changes"}
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}

function DeleteDialog({ category, busy, onClose, onConfirm, error }) {
  useEffect(() => {
    function onKeyDown(event) {
      if (event.key === "Escape" && !busy) onClose();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [busy, onClose]);

  return (
    <div
      className="category-dialog-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !busy) onClose();
      }}
    >
      <section className="category-dialog category-delete-dialog" role="alertdialog" aria-modal="true" aria-labelledby="delete-dialog-title">
        <span className="category-dialog-icon category-danger-icon"><Icon name="trash" size={21} /></span>
        <h2 id="delete-dialog-title">Delete category?</h2>
        <p>Are you sure you want to delete <strong>{category.name}</strong>? This action cannot be undone.</p>
        {error && <AlertMessage>{error}</AlertMessage>}
        <div className="category-dialog-actions">
          <button type="button" className="category-button category-button-quiet" onClick={onClose} disabled={busy}>
            Cancel
          </button>
          <button type="button" className="category-button category-button-danger" onClick={onConfirm} disabled={busy}>
            {busy && <span className="category-spinner" aria-hidden="true" />}
            {busy ? "Deleting..." : "Delete"}
          </button>
        </div>
      </section>
    </div>
  );
}

export default function CategoryManagement() {
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [query, setQuery] = useState("");
  const [dialog, setDialog] = useState(null);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState("");
  const [notice, setNotice] = useState("");

  const loadCategories = useCallback(async () => {
    setLoading(true);
    setLoadError("");
    try {
      const data = await getCategories();
      setCategories(data);
    } catch (error) {
      setLoadError(getErrorMessage(error));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadCategories();
  }, [loadCategories]);

  useEffect(() => {
    if (!notice) return undefined;
    const timeout = window.setTimeout(() => setNotice(""), 3500);
    return () => window.clearTimeout(timeout);
  }, [notice]);

  const filteredCategories = useMemo(() => {
    const normalizedQuery = query.trim().toLocaleLowerCase();
    if (!normalizedQuery) return categories;
    return categories.filter((category) => category.name.toLocaleLowerCase().includes(normalizedQuery));
  }, [categories, query]);

  const recentlyAdded = useMemo(() => {
    const cutoff = Date.now() - 30 * 24 * 60 * 60 * 1000;
    return categories.filter((category) => {
      const created = new Date(category.created_at).getTime();
      return Number.isFinite(created) && created >= cutoff;
    }).length;
  }, [categories]);

  async function saveCategory(name) {
    setSaving(true);
    try {
      if (dialog.mode === "create") {
        await createCategory(name);
        setNotice("Category created successfully.");
      } else {
        await updateCategory(dialog.category.id, name);
        setNotice("Category updated successfully.");
      }
      setDialog(null);
      await loadCategories();
    } finally {
      setSaving(false);
    }
  }

  async function confirmDelete() {
    setDeleting(true);
    setDeleteError("");
    try {
      await deleteCategory(dialog.category.id);
      setDialog(null);
      setNotice("Category deleted successfully.");
      await loadCategories();
    } catch (error) {
      setDeleteError(getErrorMessage(error));
    } finally {
      setDeleting(false);
    }
  }

  return (
    <main className="category-page">
      <div className="category-page-inner">
        <header className="category-page-header">
          <div className="category-heading">
            <span className="category-eyebrow">MENU ORGANIZATION</span>
            <div className="category-title-row">
              <span className="category-title-icon"><Icon name="category" size={23} /></span>
              <h1>Food Category Management</h1>
            </div>
            <p>Organize and manage your restaurant food categories.</p>
          </div>
          <button
            className="category-button category-button-primary category-add-button"
            type="button"
            onClick={() => setDialog({ mode: "create" })}
          >
            <Icon name="plus" /> Add New Category
          </button>
        </header>

        {notice && <div className="category-toast" role="status">{notice}</div>}

        <section className="category-stats" aria-label="Category statistics">
          <article className="category-stat-card">
            <span className="category-stat-icon"><Icon name="category" size={19} /></span>
            <div><span>Total Categories</span><strong>{categories.length}</strong></div>
          </article>
          <article className="category-stat-card">
            <span className="category-stat-icon category-stat-icon-warm"><Icon name="plus" size={19} /></span>
            <div><span>Added in the last 30 days</span><strong>{recentlyAdded}</strong></div>
          </article>
        </section>

        <section className="category-panel">
          <div className="category-panel-header">
            <div>
              <h2>All Categories</h2>
              <p>Manage the groups used to organize your menu.</p>
            </div>
            <label className="category-search">
              <Icon name="search" size={17} />
              <input
                type="search"
                aria-label="Search categories"
                placeholder="Search categories..."
                value={query}
                onChange={(event) => setQuery(event.target.value)}
              />
              {query && (
                <button type="button" aria-label="Clear search" onClick={() => setQuery("")}>
                  <Icon name="close" size={15} />
                </button>
              )}
            </label>
          </div>

          {loadError && (
            <div className="category-load-error">
              <AlertMessage>{loadError}</AlertMessage>
              <button type="button" className="category-button category-button-quiet" onClick={loadCategories}>
                <Icon name="refresh" size={16} /> Retry
              </button>
            </div>
          )}

          {loading ? (
            <div className="category-loading" role="status"><span className="category-spinner" /> Loading categories...</div>
          ) : !loadError && categories.length === 0 ? (
            <div className="category-empty">
              <span className="category-empty-icon"><Icon name="category" size={25} /></span>
              <h3>No categories yet</h3>
              <p>Create your first category to start organizing the restaurant menu.</p>
              <button className="category-button category-button-primary" type="button" onClick={() => setDialog({ mode: "create" })}>
                <Icon name="plus" /> Create a category
              </button>
            </div>
          ) : !loadError && filteredCategories.length === 0 ? (
            <div className="category-empty category-empty-search">
              <h3>No matching categories</h3>
              <p>Try a different search term, or clear your search.</p>
              <button type="button" className="category-clear-search" onClick={() => setQuery("")}>Clear search</button>
            </div>
          ) : !loadError ? (
            <div className="category-table-wrap">
              <table className="category-table">
                <thead><tr><th scope="col">#</th><th scope="col">Category Name</th><th scope="col">Created Date</th><th scope="col">Actions</th></tr></thead>
                <tbody>
                  {filteredCategories.map((category, index) => (
                    <tr key={category.id}>
                      <td><span className="category-row-number">{String(index + 1).padStart(2, "0")}</span></td>
                      <td><span className="category-name-mark"><Icon name="category" size={16} /></span><strong className="category-name">{category.name}</strong></td>
                      <td className="category-date">{formatDate(category.created_at)}</td>
                      <td>
                        <div className="category-row-actions">
                          <button
                            type="button"
                            className="category-icon-button"
                            aria-label={`Edit ${category.name}`}
                            title="Edit category"
                            onClick={() => setDialog({ mode: "edit", category })}
                          ><Icon name="edit" size={17} /></button>
                          <button
                            type="button"
                            className="category-icon-button category-icon-danger"
                            aria-label={`Delete ${category.name}`}
                            title="Delete category"
                            onClick={() => { setDeleteError(""); setDialog({ mode: "delete", category }); }}
                          ><Icon name="trash" size={17} /></button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
          {!loading && !loadError && categories.length > 0 && (
            <footer className="category-panel-footer">
              Showing {filteredCategories.length} of {categories.length} {categories.length === 1 ? "category" : "categories"}
            </footer>
          )}
        </section>
      </div>

      {dialog?.mode !== "delete" && dialog && (
        <CategoryDialog
          mode={dialog.mode}
          category={dialog.category}
          busy={saving}
          onClose={() => setDialog(null)}
          onSubmit={saveCategory}
        />
      )}
      {dialog?.mode === "delete" && (
        <DeleteDialog
          category={dialog.category}
          busy={deleting}
          error={deleteError}
          onClose={() => setDialog(null)}
          onConfirm={confirmDelete}
        />
      )}
    </main>
  );
}
