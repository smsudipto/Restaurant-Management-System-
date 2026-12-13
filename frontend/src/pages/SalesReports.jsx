import { useCallback, useEffect, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import AlertMessage from "../components/common/AlertMessage.jsx";
import { formatPrice } from "../components/foods/foodUtils.js";
import { getSalesReport } from "../services/dashboardService.js";
import "../styles/dashboard.css";

export default function SalesReports() {
  const [period, setPeriod] = useState("30days");
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setReport(await getSalesReport(period));
    } catch (requestError) {
      setError(requestError.response?.data?.detail || "The sales report could not be loaded.");
    } finally {
      setLoading(false);
    }
  }, [period]);

  useEffect(() => { load(); }, [load]);

  function downloadCsv() {
    if (!report) return;
    const rows = [
      ["Metric", "Value"],
      ["Period", report.period],
      ["Total completed sales", report.total_completed_sales],
      ["Total paid orders", report.total_paid_orders],
      ["Average order value", report.average_order_value],
      [],
      ["Payment method", "Amount"],
      ...Object.entries(report.payment_method_breakdown).map(([method, amount]) => [method, amount]),
      [],
      ["Date", "Sales"],
      ...(report.sales_chart ?? []).map((item) => [item.date, item.sales]),
    ];
    const csv = rows.map((row) => row.map((cell) => `"${String(cell ?? "").replaceAll('"', '""')}"`).join(",")).join("\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `sales-report-${report.period}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  }

  const chart = (report?.sales_chart ?? []).map((item) => ({ ...item, sales: Number(item.sales) }));
  const methods = report ? Object.entries(report.payment_method_breakdown) : [];
  const summary = report?.order_summary ?? {};

  return (
    <main className="dashboard-page report-page">
      <div className="dashboard-shell">
        <header className="dashboard-header">
          <div><span className="dashboard-eyebrow">FINANCIAL REPORTS</span><h1>Sales <em>reports</em></h1><p>Real completed and paid sales performance.</p></div>
          <div className="dashboard-actions">
            <select value={period} onChange={(event) => setPeriod(event.target.value)} aria-label="Report period">
              <option value="7days">Last 7 days</option>
              <option value="30days">Last 30 days</option>
              <option value="90days">Last 90 days</option>
              <option value="this_year">This year</option>
            </select>
            <button type="button" onClick={load} disabled={loading}>↻ Refresh</button>
            <button type="button" onClick={downloadCsv} disabled={!report}>Download CSV</button>
            <button type="button" onClick={() => window.print()} disabled={!report}>Print</button>
          </div>
        </header>

        {error && <AlertMessage>{error}</AlertMessage>}
        {loading ? <DashboardLoading /> : report ? (
          <>
            <section className="dashboard-stats report-stats">
              <ReportStat label="Completed sales" value={formatPrice(report.total_completed_sales)} />
              <ReportStat label="Paid orders" value={report.total_paid_orders} />
              <ReportStat label="Average order value" value={formatPrice(report.average_order_value)} />
            </section>
            <section className="dashboard-grid report-grid">
              <article className="dashboard-panel sales-report-chart">
                <div className="dashboard-panel-heading"><div><span>SALES TREND</span><h2>Revenue overview</h2></div></div>
                {chart.length ? (
                  <div className="chart-container report-chart">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={chart}>
                        <CartesianGrid stroke="#edf0e8" vertical={false} />
                        <XAxis dataKey="date" tick={{ fill: "#8b9289", fontSize: 9 }} tickLine={false} axisLine={false} />
                        <YAxis tick={{ fill: "#8b9289", fontSize: 9 }} tickLine={false} axisLine={false} />
                        <Tooltip formatter={(value) => [formatPrice(value), "Sales"]} />
                        <Line type="monotone" dataKey="sales" stroke="#607c63" strokeWidth={3} dot={false} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                ) : <div className="dashboard-empty"><h3>No sales data</h3></div>}
              </article>
              <article className="dashboard-panel">
                <div className="dashboard-panel-heading"><div><span>PAYMENT METHODS</span><h2>Method breakdown</h2></div></div>
                <div className="report-method-list">
                  {methods.map(([method, amount]) => (
                    <div key={method}><span>{method.replace("_", " ")}</span><strong>{formatPrice(amount)}</strong></div>
                  ))}
                </div>
              </article>
              <article className="dashboard-panel">
                <div className="dashboard-panel-heading"><div><span>ORDER SUMMARY</span><h2>Status breakdown</h2></div></div>
                <div className="report-method-list">
                  {Object.entries(summary).map(([status, count]) => (
                    <div key={status}><span>{status}</span><strong>{count}</strong></div>
                  ))}
                </div>
              </article>
            </section>
          </>
        ) : null}
      </div>
    </main>
  );
}

function ReportStat({ label, value }) {
  return <article className="dashboard-stat-card report-stat"><div><span>{label}</span><strong>{value}</strong></div></article>;
}

function DashboardLoading() {
  return <div className="dashboard-skeleton" role="status">{[1,2,3].map((item) => <div className="dashboard-skeleton-card" key={item} />)}</div>;
}
