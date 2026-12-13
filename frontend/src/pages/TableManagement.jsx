import { useCallback, useEffect, useMemo, useState } from "react";
import AlertMessage from "../components/common/AlertMessage.jsx";
import {
  changeTableStatus,
  createTable,
  deleteTable,
  getTables,
  updateTable,
} from "../services/tableService.js";
import "../styles/table-management.css";

const TABLE_STATUSES = [
  { value: "available", label: "Available" },
  { value: "reserved", label: "Reserved" },
  { value: "occupied", label: "Occupied" },
];

function getErrorMessage(error) {
  if (error.response?.status === 401) return "Your session has expired. Please sign in again.";
  if (error.response?.status === 403) return "You do not have permission to manage restaurant tables.";
  const data = error.response?.data;
  if (typeof data?.detail === "string") return data.detail;
  if (data && typeof data === "object") {
    const message = Object.values(data).flat(Infinity).find((value) => typeof value === "string");
    if (message) return message;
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

function Icon({ name, size = 18 }) {
  const paths = {
    table: <><rect x="3" y="5" width="18" height="9" rx="2" /><path d="M5 14v5m14-5v5M9 14v5m6-5v5" /></>,
    people: <><circle cx="9" cy="8" r="3" /><path d="M3.5 19v-1.5a5.5 5.5 0 0 1 11 0V19zM16 5.5a3 3 0 0 1 0 5.8m1.5 2a4.5 4.5 0 0 1 3 4.2V19h-3" /></>,
    plus: <><path d="M12 5v14M5 12h14" /></>,
    search: <><circle cx="11" cy="11" r="7" /><path d="m20 20-4-4" /></>,
    edit: <><path d="M12 20h9" /><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L8 18l-4 1 1-4Z" /></>,
    trash: <><path d="M3 6h18M8 6V4h8v2m3 0-1 14H6L5 6" /><path d="M10 11v5m4-5v5" /></>,
    view: <><path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6-10-6-10-6Z" /><circle cx="12" cy="12" r="2.5" /></>,
    close: <><path d="m18 6-12 12M6 6l12 12" /></>,
  };
  return (
    <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
      {paths[name]}
    </svg>
  );
}

function StatusBadge({ status }) {
  const label = TABLE_STATUSES.find((item) => item.value === status)?.label || status;
  return <span className={`table-status-badge table-status-${status}`}><span />{label}</span>;
}

function TableFormDialog({ table, busy, onClose, onSubmit }) {
  const [tableNumber, setTableNumber] = useState(table?.table_number || "");
  const [capacity, setCapacity] = useState(table?.seating_capacity ?? 2);
  const [status, setStatus] = useState(table?.status || "available");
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
    const number = tableNumber.trim();
    const seats = Number(capacity);
    if (!number) {
      setError("Enter a table number.");
      return;
    }
    if (!Number.isInteger(seats) || seats <= 0) {
      setError("Seating capacity must be a positive whole number.");
      return;
    }
    setError("");
    try {
      await onSubmit({ table_number: number, seating_capacity: seats, status });
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    }
  }

  return (
    <div className="table-dialog-backdrop" onMouseDown={(event) => {
      if (event.target === event.currentTarget && !busy) onClose();
    }}>
      <section className="table-dialog" role="dialog" aria-modal="true" aria-labelledby="table-form-title">
        <button className="table-dialog-close" type="button" aria-label="Close dialog" onClick={onClose} disabled={busy}>
          <Icon name="close" />
        </button>
        <span className="table-dialog-symbol"><Icon name="table" size={21} /></span>
        <span className="table-eyebrow">DINING ROOM SETUP</span>
        <h2 id="table-form-title">{table ? "Edit Restaurant Table" : "Add New Table"}</h2>
        <p>Set the table identifier, seating capacity, and current status.</p>
        <form className="table-form" onSubmit={handleSubmit}>
          <label htmlFor="table-number">Table number</label>
          <input
            id="table-number"
            autoFocus
            maxLength={20}
            value={tableNumber}
            onChange={(event) => setTableNumber(event.target.value)}
            placeholder="e.g. T-01"
            required
            disabled={busy}
          />
          <label htmlFor="table-capacity">Seating capacity</label>
          <div className="table-capacity-input">
            <Icon name="people" size={17} />
            <input
              id="table-capacity"
              type="number"
              min="1"
              step="1"
              value={capacity}
              onChange={(event) => setCapacity(event.target.value)}
              required
              disabled={busy}
            />
            <span>seats</span>
          </div>
          <label htmlFor="table-status">Status</label>
          <select id="table-status" value={status} onChange={(event) => setStatus(event.target.value)} disabled={busy}>
            {TABLE_STATUSES.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
          </select>
          {error && <AlertMessage>{error}</AlertMessage>}
          <div className="table-dialog-actions">
            <button type="button" className="table-button table-button-quiet" onClick={onClose} disabled={busy}>Cancel</button>
            <button type="submit" className="table-button table-button-primary" disabled={busy}>
              {busy && <span className="table-spinner" />}
              {busy ? "Saving..." : table ? "Save Changes" : "Create Table"}
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}

function TableDetailsDialog({ table, onClose }) {
  useEffect(() => {
    function onKeyDown(event) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  return (
    <div className="table-dialog-backdrop" onMouseDown={(event) => {
      if (event.target === event.currentTarget) onClose();
    }}>
      <section className="table-dialog table-details-dialog" role="dialog" aria-modal="true" aria-labelledby="table-details-title">
        <button className="table-dialog-close" type="button" aria-label="Close details" onClick={onClose}><Icon name="close" /></button>
        <span className="table-dialog-symbol"><Icon name="table" size={21} /></span>
        <span className="table-eyebrow">TABLE DETAILS</span>
        <h2 id="table-details-title">Table {table.table_number}</h2>
        <div className="table-detail-list">
          <div><span>Seating capacity</span><strong>{table.seating_capacity} {table.seating_capacity === 1 ? "seat" : "seats"}</strong></div>
          <div><span>Current status</span><StatusBadge status={table.status} /></div>
          <div><span>Created</span><strong>{formatDate(table.created_at)}</strong></div>
          <div><span>Last updated</span><strong>{formatDate(table.updated_at)}</strong></div>
        </div>
        <div className="table-dialog-actions">
          <button type="button" className="table-button table-button-primary" onClick={onClose}>Done</button>
        </div>
      </section>
    </div>
  );
}

export default function TableManagement() {
  const [tables, setTables] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [actionError, setActionError] = useState("");
  const [notice, setNotice] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [capacityFilter, setCapacityFilter] = useState("all");
  const [sortBy, setSortBy] = useState("table_number");
  const [formTable, setFormTable] = useState(null);
  const [formOpen, setFormOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [deletingTable, setDeletingTable] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [statusBusy, setStatusBusy] = useState(null);
  const [detailsTable, setDetailsTable] = useState(null);

  const loadTables = useCallback(async () => {
    setLoading(true);
    setLoadError("");
    try {
      setTables(await getTables());
    } catch (error) {
      setLoadError(getErrorMessage(error));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadTables(); }, [loadTables]);
  useEffect(() => {
    if (!notice) return undefined;
    const timer = window.setTimeout(() => setNotice(""), 3500);
    return () => window.clearTimeout(timer);
  }, [notice]);

  const filteredTables = useMemo(() => {
    const normalized = search.trim().toLocaleLowerCase();
    return tables
      .filter((table) => !normalized || table.table_number.toLocaleLowerCase().includes(normalized))
      .filter((table) => statusFilter === "all" || table.status === statusFilter)
      .filter((table) => capacityFilter === "all" || String(table.seating_capacity) === capacityFilter)
      .sort((first, second) => {
        if (sortBy === "seating_capacity") return first.seating_capacity - second.seating_capacity;
        if (sortBy === "status") return first.status.localeCompare(second.status);
        return first.table_number.localeCompare(second.table_number, undefined, { numeric: true, sensitivity: "base" });
      });
  }, [tables, search, statusFilter, capacityFilter, sortBy]);

  const capacities = useMemo(
    () => [...new Set(tables.map((table) => table.seating_capacity))].sort((a, b) => a - b),
    [tables],
  );

  async function saveTable(data) {
    setSaving(true);
    setActionError("");
    try {
      if (formTable) {
        await updateTable(formTable.id, data);
        setNotice("Table details updated successfully.");
      } else {
        await createTable(data);
        setNotice("Restaurant table created successfully.");
      }
      setFormOpen(false);
      setFormTable(null);
      await loadTables();
    } finally {
      setSaving(false);
    }
  }

  async function changeStatus(table, status) {
    setStatusBusy(table.id);
    setActionError("");
    try {
      await changeTableStatus(table.id, status);
      setNotice(`Table ${table.table_number} is now ${TABLE_STATUSES.find((item) => item.value === status)?.label}.`);
      await loadTables();
    } catch (error) {
      setActionError(getErrorMessage(error));
    } finally {
      setStatusBusy(null);
    }
  }

  async function confirmDelete() {
    if (!deletingTable) return;
    setDeleting(true);
    setActionError("");
    try {
      await deleteTable(deletingTable.id);
      setDeletingTable(null);
      setNotice(`Table ${deletingTable.table_number} was deleted.`);
      await loadTables();
    } catch (error) {
      setActionError(getErrorMessage(error));
    } finally {
      setDeleting(false);
    }
  }

  function clearFilters() {
    setSearch("");
    setStatusFilter("all");
    setCapacityFilter("all");
  }

  return (
    <main className="table-management-page">
      <div className="table-page-inner">
        <header className="table-page-header">
          <div>
            <span className="table-eyebrow">RESTAURANT OPERATIONS</span>
            <div className="table-title-row">
              <span className="table-page-icon"><Icon name="table" size={23} /></span>
              <h1>Restaurant Tables</h1>
            </div>
            <p>Manage your dining room tables, seating and current status.</p>
          </div>
          <button type="button" className="table-button table-button-primary table-add-button" onClick={() => { setFormTable(null); setFormOpen(true); }}>
            <Icon name="plus" /> Add New Table
          </button>
        </header>

        {notice && <div className="table-toast" role="status">{notice}</div>}
        {actionError && !deletingTable && <AlertMessage>{actionError}</AlertMessage>}

        <section className="table-stats" aria-label="Restaurant table statistics">
          <article className="table-stat-card"><span className="table-stat-icon"><Icon name="table" /></span><div><span>Total Tables</span><strong>{tables.length}</strong></div></article>
          <article className="table-stat-card"><span className="table-stat-icon table-stat-available"><Icon name="table" /></span><div><span>Available</span><strong>{tables.filter((table) => table.status === "available").length}</strong></div></article>
          <article className="table-stat-card"><span className="table-stat-icon table-stat-reserved"><Icon name="table" /></span><div><span>Reserved</span><strong>{tables.filter((table) => table.status === "reserved").length}</strong></div></article>
          <article className="table-stat-card"><span className="table-stat-icon table-stat-occupied"><Icon name="table" /></span><div><span>Occupied</span><strong>{tables.filter((table) => table.status === "occupied").length}</strong></div></article>
        </section>

        <section className="table-list-panel">
          <div className="table-list-header">
            <div><h2>All Restaurant Tables</h2><p>{filteredTables.length} {filteredTables.length === 1 ? "table" : "tables"} shown</p></div>
            <div className="table-filters">
              <label className="table-search">
                <Icon name="search" size={16} />
                <input type="search" aria-label="Search by table number" placeholder="Search tables..." value={search} onChange={(event) => setSearch(event.target.value)} />
                {search && <button type="button" aria-label="Clear search" onClick={() => setSearch("")}><Icon name="close" size={14} /></button>}
              </label>
              <select aria-label="Filter by status" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>
                <option value="all">All statuses</option>
                {TABLE_STATUSES.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
              </select>
              <select aria-label="Filter by seating capacity" value={capacityFilter} onChange={(event) => setCapacityFilter(event.target.value)}>
                <option value="all">All capacities</option>
                {capacities.map((capacity) => <option key={capacity} value={capacity}>{capacity} {capacity === 1 ? "seat" : "seats"}</option>)}
              </select>
              <select aria-label="Sort tables" value={sortBy} onChange={(event) => setSortBy(event.target.value)}>
                <option value="table_number">Table number</option>
                <option value="seating_capacity">Seating capacity</option>
                <option value="status">Status</option>
              </select>
            </div>
          </div>

          {loadError && <div className="table-load-error"><AlertMessage>{loadError}</AlertMessage><button className="table-button table-button-quiet" type="button" onClick={loadTables}>Retry</button></div>}
          {loading ? (
            <div className="table-loading" role="status"><span className="table-spinner" /> Loading restaurant tables...</div>
          ) : !loadError && tables.length === 0 ? (
            <div className="table-empty">
              <span className="table-empty-icon"><Icon name="table" size={25} /></span>
              <h3>No tables added yet</h3>
              <p>Add your restaurant’s first table to start managing the dining room.</p>
              <button type="button" className="table-button table-button-primary" onClick={() => { setFormTable(null); setFormOpen(true); }}><Icon name="plus" /> Add a table</button>
            </div>
          ) : !loadError && filteredTables.length === 0 ? (
            <div className="table-empty table-empty-compact">
              <h3>No matching tables</h3><p>Change your search or filters to see more results.</p>
              <button type="button" className="table-clear-filters" onClick={clearFilters}>Clear filters</button>
            </div>
          ) : !loadError ? (
            <div className="table-card-grid">
              {filteredTables.map((table) => (
                <article className={`restaurant-table-card status-border-${table.status}`} key={table.id}>
                  <div className="restaurant-table-card-top">
                    <span className="restaurant-table-icon"><Icon name="table" size={21} /></span>
                    <StatusBadge status={table.status} />
                  </div>
                  <h3>Table {table.table_number}</h3>
                  <div className="restaurant-table-capacity"><Icon name="people" size={17} /> <strong>{table.seating_capacity}</strong> {table.seating_capacity === 1 ? "seat" : "seats"}</div>
                  <p className="restaurant-table-created">Added {formatDate(table.created_at)}</p>
                  <div className="restaurant-table-status-control">
                    <label htmlFor={`status-${table.id}`}>Change status</label>
                    <select
                      id={`status-${table.id}`}
                      value={table.status}
                      disabled={statusBusy === table.id}
                      onChange={(event) => changeStatus(table, event.target.value)}
                    >
                      {TABLE_STATUSES.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
                    </select>
                    {statusBusy === table.id && <span className="table-inline-spinner" aria-label="Updating status" />}
                  </div>
                  <div className="restaurant-table-actions">
                    <button type="button" onClick={() => setDetailsTable(table)}><Icon name="view" size={15} /> Details</button>
                    <button type="button" onClick={() => { setFormTable(table); setFormOpen(true); }}><Icon name="edit" size={15} /> Edit</button>
                    <button type="button" className="table-delete-action" onClick={() => { setActionError(""); setDeletingTable(table); }}><Icon name="trash" size={15} /> Delete</button>
                  </div>
                </article>
              ))}
            </div>
          ) : null}
        </section>
      </div>

      {formOpen && <TableFormDialog
        table={formTable}
        busy={saving}
        onClose={() => { if (!saving) { setFormOpen(false); setFormTable(null); } }}
        onSubmit={saveTable}
      />}
      {detailsTable && <TableDetailsDialog table={detailsTable} onClose={() => setDetailsTable(null)} />}
      {deletingTable && (
        <div className="table-dialog-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget && !deleting) setDeletingTable(null); }}>
          <section className="table-dialog table-delete-dialog" role="alertdialog" aria-modal="true" aria-labelledby="table-delete-title">
            <span className="table-delete-symbol"><Icon name="trash" size={21} /></span>
            <h2 id="table-delete-title">Delete restaurant table?</h2>
            <p>Are you sure you want to delete <strong>Table {deletingTable.table_number}</strong>?</p>
            {actionError && <AlertMessage>{actionError}</AlertMessage>}
            <div className="table-dialog-actions">
              <button type="button" className="table-button table-button-quiet" onClick={() => setDeletingTable(null)} disabled={deleting}>Cancel</button>
              <button type="button" className="table-button table-button-danger" onClick={confirmDelete} disabled={deleting}>
                {deleting && <span className="table-spinner" />}{deleting ? "Deleting..." : "Delete Table"}
              </button>
            </div>
          </section>
        </div>
      )}
    </main>
  );
}
