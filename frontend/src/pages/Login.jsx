import { Link, useLocation } from "react-router-dom";
import AlertMessage from "../components/common/AlertMessage.jsx";
import AuthLayout from "../components/auth/AuthLayout.jsx";
import LoginForm from "../components/auth/LoginForm.jsx";
import { useAuth } from "../context/AuthContext.jsx";

export default function Login() {
  const location = useLocation();
  const { sessionError } = useAuth();
  return (
    <AuthLayout
      eyebrow="Your table is waiting"
      title="Welcome Back!"
      subtitle="Sign in to continue to your restaurant account."
      alternate={<>New to Gather &amp; Grain? <Link to="/register">Create an account</Link></>}
    >
      <AlertMessage type="success">{location.state?.message}</AlertMessage>
      <AlertMessage>{sessionError}</AlertMessage>
      <LoginForm />
    </AuthLayout>
  );
}
