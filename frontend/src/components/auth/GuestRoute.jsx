import { Navigate, Outlet } from "react-router-dom";
import { useAuth } from "../../context/AuthContext.jsx";
import Loading from "../common/Loading.jsx";

export default function GuestRoute() {
  const { user, loading } = useAuth();
  if (loading) return <Loading />;
  if (user) {
    return <Navigate to={user.role === "admin" ? "/admin" : "/profile"} replace />;
  }
  return <Outlet />;
}
