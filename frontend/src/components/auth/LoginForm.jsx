import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext.jsx";
import AlertMessage from "../common/AlertMessage.jsx";
import PasswordField from "./PasswordField.jsx";

function responseMessage(error) {
  const data = error.response?.data;
  if (typeof data?.detail === "string") return data.detail;
  if (Array.isArray(data?.non_field_errors)) return data.non_field_errors[0];
  if (data && typeof data === "object") {
    const first = Object.values(data).flat().find((item) => typeof item === "string");
    if (first) return first;
  }
  return "We couldn't sign you in. Please try again.";
}

export default function LoginForm() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const user = await login({ email, password });
      const destination = location.state?.from?.pathname;
      navigate(destination || (user.role === "admin" ? "/admin" : "/profile"), {
        replace: true,
      });
    } catch (requestError) {
      setError(responseMessage(requestError));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="auth-form" onSubmit={handleSubmit}>
      <AlertMessage>{error}</AlertMessage>
      <label className="field" htmlFor="login-email">
        <span>Email address</span>
        <input
          id="login-email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          placeholder="you@example.com"
          required
        />
      </label>
      <PasswordField
        id="login-password"
        label="Password"
        value={password}
        onChange={(event) => setPassword(event.target.value)}
        autoComplete="current-password"
      />
      <button className="primary-button" type="submit" disabled={submitting}>
        {submitting ? <><span className="button-spinner" /> Signing in...</> : "Sign in"}
      </button>
    </form>
  );
}
