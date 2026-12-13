import { Link } from "react-router-dom";
import AuthLayout from "../components/auth/AuthLayout.jsx";
import RegisterForm from "../components/auth/RegisterForm.jsx";

export default function Register() {
  return (
    <AuthLayout
      eyebrow="A seat at our table"
      title="Create your account"
      subtitle="Join us to make every visit a little more special."
      alternate={<>Already have an account? <Link to="/login">Sign in</Link></>}
    >
      <RegisterForm />
    </AuthLayout>
  );
}
