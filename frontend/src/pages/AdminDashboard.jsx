import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  Pie,
  PieChart,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import AlertMessage from "../components/common/AlertMessage.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { formatPrice } from "../components/foods/foodUtils.js";
import { formatOrderDate } from "../components/orders/orderUtils.js";
import { getDashboard } from "../services/dashboardService.js";
import "../styles/dashboard.css";

const PIE_COLORS = ["#6f896f", "#b58b62", "#8c9bb1", "#b96f63", "#a99a72", "#728e91"];

export default function AdminDashboard() {
  const { user } = useAuth();
  const [period, setPeriod] = useState("30days");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setData(await getDashboard(period));
    } catch (requestError) {
      setError(requestError.response?.data?.detail || "The dashboard could not be loaded.");
    } finally {
      setLoading(false);
    }
  }, [period]);

  useEffect(() => {
    load();
  }, [load]);

  const salesChart = (data?.sales_chart ?? []).map((item) => ({
    ...item,
    sales: Number(item.sales),
  }));
  const today = new Intl.DateTimeFormat("en-US", {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
  }).format(new Date());

  return (
    <main className="dashboard-page">
      <div className="dashboard-shell">
        <header className="dashboard-header">
          <div>
            <span className="dashboard-eyebrow">RESTAURANT OVERVIEW</span>
            <h1>Welcome back, <em>{user?.full_name || "Administrator"}</em></h1>
            <p>{today}</p>
          </div>
          <div className="dashboard-actions">
            <select value={period} onChange={(event) => setPeriod(event.target.value)} aria-label="Sales chart period">
              <option value="7days">Last 7 days</option>
              <option value="30days">Last 30 days</option>
              <option value="90days">Last 90 days</option>
              <option value="this_year">This year</option>
            </select>
            <button type="button" onClick={load} disabled={loading}>↻ Refresh</button>
          </div>
        </header>

        {error && <AlertMessage>{error}</AlertMessage>}

        {loading ? (
          <DashboardLoading />
        ) : data ? (
          <>
            <section className="dashboard-stats" aria-label="Dashboard statistics">
              <StatCard icon="◈" label="Food items" value={data.total_food_items} detail={`${data.available_food_items} available · ${data.unavailable_food_items} unavailable`} />
              <StatCard icon="▦" label="Categories" value={data.total_categories} detail="Active database categories" />
              <StatCard icon="♙" label="Customers" value={data.total_customers} detail="Customer accounts only" />
              <StatCard icon="⌑" label="Total orders" value={data.total_orders} detail={`${data.today_orders} orders today`} />
              <StatCard icon="◷" label="Today's orders" value={data.today_orders} detail="Created since midnight" />
              <StatCard icon="৳" label="Total sales" value={formatPrice(data.total_sales)} detail={`${formatPrice(data.today_sales)} today`} />
            </section>

            <section className="dashboard-grid">
              <article className="dashboard-panel dashboard-sales-panel">
                <PanelHeading title="Sales overview" subtitle="Completed, paid sales" />
                {salesChart.length ? (
                  <div className="chart-container">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={salesChart} margin={{ top: 10, right: 10, bottom: 5, left: 0 }}>
                        <CartesianGrid stroke="#edf0e8" vertical={false} />
                        <XAxis dataKey="date" tick={{ fill: "#8b9289", fontSize: 9 }} tickLine={false} axisLine={false} />
                        <YAxis tick={{ fill: "#8b9289", fontSize: 9 }} tickLine={false} axisLine={false} tickFormatter={(value) => `${value}`} />
                        <Tooltip formatter={(value) => [formatPrice(value), "Sales"]} />
                        <Line type="monotone" dataKey="sales" stroke="#607c63" strokeWidth={3} dot={{ r: 3, fill: "#607c63" }} activeDot={{ r: 5 }} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                ) : <ChartEmpty />}
              </article>

              <article className="dashboard-panel">
                <PanelHeading title="Order status" subtitle="Current order distribution" />
                <div className="chart-container">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.orders_chart} margin={{ top: 10, right: 5, bottom: 5, left: -18 }}>
                      <CartesianGrid stroke="#edf0e8" vertical={false} />
                      <XAxis dataKey="status" tick={{ fill: "#8b9289", fontSize: 8 }} tickLine={false} axisLine={false} />
                      <YAxis allowDecimals={false} tick={{ fill: "#8b9289", fontSize: 9 }} tickLine={false} axisLine={false} />
                      <Tooltip />
                      <Bar dataKey="count" fill="#a27a55" radius={[5, 5, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </article>

              <article className="dashboard-panel">
                <PanelHeading title="Food categories" subtitle="Menu item distribution" />
                {data.category_distribution.length ? (
                  <div className="category-chart">
                    <div className="category-donut">
                      <ResponsiveContainer width="100%" height="100%">
                        <PieChart>
                          <Pie data={data.category_distribution} dataKey="count" nameKey="category" innerRadius="58%" outerRadius="82%" paddingAngle={2}>
                            {data.category_distribution.map((entry, index) => <Cell key={entry.category} fill={PIE_COLORS[index % PIE_COLORS.length]} />)}
                          </Pie>
                          <Tooltip />
                        </PieChart>
                      </ResponsiveContainer>
                    </div>
                    <div className="category-legend">
                      {data.category_distribution.map((item, index) => (
                        <span key={item.category}><i style={{ background: PIE_COLORS[index % PIE_COLORS.length] }} />{item.category}<strong>{item.count}</strong></span>
                      ))}
                    </div>
                  </div>
                ) : <ChartEmpty />}
              </article>
            </section>

            <section className="dashboard-panel recent-orders-panel">
              <div className="dashboard-panel-heading recent-heading">
                <div><span>RECENT ACTIVITY</span><h2>Recent orders</h2></div>
                <Link to="/admin/orders">View all orders →</Link>
              </div>
              {data.recent_orders.length ? (
                <div className="dashboard-table-wrap">
                  <table className="dashboard-table">
                    <thead><tr><th>Order number</th><th>Customer</th><th>Date</th><th>Total</th><th>Payment</th><th>Order status</th><th>Action</th></tr></thead>
                    <tbody>
                      {data.recent_orders.map((order) => (
                        <tr key={order.id}>
                          <td><strong>{order.order_number}</strong></td>
                          <td>{order.customer_name}</td>
                          <td>{formatOrderDate(order.created_at)}</td>
                          <td className="dashboard-amount">{formatPrice(order.total_amount)}</td>
                          <td><span className={`dashboard-badge payment-${order.payment_status}`}>{order.payment_status}</span></td>
                          <td><span className={`dashboard-badge status-${order.status}`}>{order.status}</span></td>
                          <td><Link className="dashboard-view" to={`/admin/orders/${order.id}`}>View details</Link></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="dashboard-empty"><h3>No recent orders</h3><p>New orders will appear here.</p></div>
              )}
            </section>
          </>
        ) : null}
      </div>
    </main>
  );
}

function StatCard({ icon, label, value, detail }) {
  return <article className="dashboard-stat-card"><span className="dashboard-stat-icon" aria-hidden="true">{icon}</span><div><span>{label}</span><strong>{value}</strong><small>{detail}</small></div></article>;
}

function PanelHeading({ title, subtitle }) {
  return <div className="dashboard-panel-heading"><div><span>ANALYTICS</span><h2>{title}</h2></div><small>{subtitle}</small></div>;
}

function ChartEmpty() {
  return <div className="dashboard-empty chart-empty"><h3>No chart data</h3><p>Completed paid sales will appear here.</p></div>;
}

function DashboardLoading() {
  return (
    <div className="dashboard-skeleton" role="status">
      {[1,2,3,4,5,6].map((item) => <div className="dashboard-skeleton-card" key={item} />)}
    </div>
  );
}
