import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import AdminRoute from "./components/auth/AdminRoute.jsx";
import GuestRoute from "./components/auth/GuestRoute.jsx";
import ProtectedRoute from "./components/auth/ProtectedRoute.jsx";
import AdminNavbar from "./components/navigation/AdminNavbar.jsx";
import CustomerNavbar from "./components/navigation/CustomerNavbar.jsx";
import PublicNavbar from "./components/navigation/PublicNavbar.jsx";
import AdminOrders from "./pages/AdminOrders.jsx";
import Cart from "./pages/Cart.jsx";
import CheckoutPage from "./pages/CheckoutPage.jsx";
import CategoryManagement from "./pages/CategoryManagement.jsx";
import FoodManagement from "./pages/FoodManagement.jsx";
import FoodDetailsPage from "./pages/FoodDetailsPage.jsx";
import TableManagement from "./pages/TableManagement.jsx";
import Home from "./pages/Home.jsx";
import Login from "./pages/Login.jsx";
import Menu from "./pages/Menu.jsx";
import MyOrders from "./pages/MyOrders.jsx";
import OrderDetails from "./pages/OrderDetails.jsx";
import CustomerManagement from "./pages/CustomerManagement.jsx";
import Profile from "./pages/Profile.jsx";
import Register from "./pages/Register.jsx";
import Unauthorized from "./pages/Unauthorized.jsx";
import BillPage from "./pages/BillPage.jsx";
import PaymentPage from "./pages/PaymentPage.jsx";
import PaymentResult from "./pages/PaymentResult.jsx";
import MyPayments from "./pages/MyPayments.jsx";
import AdminPayments from "./pages/AdminPayments.jsx";
import { useAuth } from "./context/AuthContext.jsx";
import Loading from "./components/common/Loading.jsx";

const AdminDashboard = lazy(() => import("./pages/AdminDashboard.jsx"));
const SalesReports = lazy(() => import("./pages/SalesReports.jsx"));

function ApplicationRoutes() {
  return (
    <Suspense fallback={<Loading label="Loading administration..." />}>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/menu" element={<Menu />} />
        <Route path="/menu/:id" element={<FoodDetailsPage />} />
        <Route element={<GuestRoute />}>
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
        </Route>
        <Route element={<ProtectedRoute allowedRole="customer" />}>
          <Route path="/profile" element={<Profile />} />
          <Route path="/cart" element={<Cart />} />
          <Route path="/checkout" element={<CheckoutPage />} />
          <Route path="/my-orders" element={<MyOrders />} />
          <Route path="/my-orders/:id" element={<OrderDetails />} />
          <Route path="/my-orders/:orderId/bill" element={<BillPage />} />
          <Route path="/payment/:billId" element={<PaymentPage />} />
          <Route path="/payment/result/:paymentId" element={<PaymentResult />} />
          <Route path="/my-payments" element={<MyPayments />} />
        </Route>
        <Route element={<AdminRoute />}>
          <Route path="/admin" element={<AdminDashboard />} />
          <Route path="/admin/profile" element={<Profile />} />
          <Route
            path="/admin/categories"
            element={<CategoryManagement />}
          />
          <Route
            path="/admin/foods"
            element={<FoodManagement />}
          />
          <Route
            path="/admin/foods/:id"
            element={<FoodDetailsPage />}
          />
          <Route
            path="/admin/tables"
            element={<TableManagement />}
          />
          <Route
            path="/admin/customers"
            element={<CustomerManagement />}
          />
          <Route
            path="/admin/orders"
            element={<AdminOrders />}
          />
          <Route path="/admin/orders/:id" element={<OrderDetails />} />
          <Route
            path="/admin/payments"
            element={<AdminPayments />}
          />
          <Route
            path="/admin/payments/:paymentId"
            element={<PaymentResult />}
          />
          <Route
            path="/admin/reports"
            element={<SalesReports />}
          />
        </Route>
        <Route path="/unauthorized" element={<Unauthorized />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  );
}

function Application() {
  const { user, loading } = useAuth();

  if (loading) return <Loading label="Restoring your account..." />;

  return (
    <>
      {user?.role === "admin" ? (
        <AdminNavbar />
      ) : user?.role === "customer" ? (
        <CustomerNavbar />
      ) : (
        <PublicNavbar />
      )}
      <ApplicationRoutes />
    </>
  );
}

export default function App() {
  return <Application />;
}
