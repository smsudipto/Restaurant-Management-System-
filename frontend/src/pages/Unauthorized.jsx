import { Link } from "react-router-dom";

export default function Unauthorized() {
  return (
    <main className="unauthorized-page">
      <span className="eyebrow">ACCESS RESTRICTED</span>
      <h1>This area is for restaurant administrators.</h1>
      <p>Your account does not have permission to view this page.</p>
      <Link className="primary-button link-button" to="/profile">Return to your account</Link>
    </main>
  );
}
