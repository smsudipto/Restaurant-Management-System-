import { useAuth } from "../context/AuthContext.jsx";

export default function Profile() {
  const { user } = useAuth();

  return (
    <main className="portal-page">
      <section className="portal-content">
        <span className="eyebrow">
          {user?.role === "admin" ? "ADMINISTRATOR ACCOUNT" : "CUSTOMER ACCOUNT"}
        </span>
        <h1>Welcome, {user?.full_name}.</h1>
        <p>Your account details and access are ready whenever you need them.</p>
        <div className="profile-card">
          <span className="profile-avatar" aria-hidden="true">
            {user?.full_name?.charAt(0)?.toUpperCase()}
          </span>
          <div><strong>{user?.full_name}</strong><span>{user?.email}</span></div>
          <span className="role-pill">
            {user?.role === "admin" ? "Admin" : "Customer"}
          </span>
        </div>
      </section>
    </main>
  );
}
