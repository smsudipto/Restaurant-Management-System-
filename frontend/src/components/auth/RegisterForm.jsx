import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext.jsx";
import AlertMessage from "../common/AlertMessage.jsx";
import PasswordField from "./PasswordField.jsx";

function responseMessage(error) {
  const data = error.response?.data;
  if (data && typeof data === "object") {
    const first = Object.values(data).flat().find((item) => typeof item === "string");
    if (first) return first;
  }
  return "We couldn't create your account. Please check your details and try again.";
}

export default function RegisterForm() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    if (password !== confirmPassword) {
      setError("Your passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      await register({
        full_name: fullName,
        email,
        password,
        confirm_password: confirmPassword,
      });
      navigate("/login", {
        replace: true,
        state: { message: "Your customer account is ready. Please sign in." },
      });
    } catch (requestError) {
      setError(responseMessage(requestError));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="auth-form register-form" onSubmit={handleSubmit}>
      <AlertMessage>{error}</AlertMessage>
      <label className="field" htmlFor="register-name">
        <span>Full name</span>
        <input
          id="register-name"
          type="text"
          autoComplete="name"
          value={fullName}
          onChange={(event) => setFullName(event.target.value)}
          placeholder="Your name"
          maxLength={150}
          required
        />
      </label>
      <label className="field" htmlFor="register-email">
        <span>Email address</span>
        <input
          id="register-email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          placeholder="you@example.com"
          required
        />
      </label>
      <PasswordField
        id="register-password"
        label="Create password"
        value={password}
        onChange={(event) => setPassword(event.target.value)}
        autoComplete="new-password"
      />
      <p className="field-hint">Use at least 8 characters and avoid common passwords.</p>
      <PasswordField
        id="register-confirm-password"
        label="Confirm password"
        value={confirmPassword}
        onChange={(event) => setConfirmPassword(event.target.value)}
        autoComplete="new-password"
      />
      <button className="primary-button" type="submit" disabled={submitting}>
        {submitting ? <><span className="button-spinner" /> Creating account...</> : "Create account"}
      </button>
    </form>
  );
}
