import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";

export default function Home() {
  const { user } = useAuth();
  return (
    <main className="home-page">
      <section className="home-hero">
        <div className="hero-copy">
          <span className="eyebrow">A BETTER WAY TO GATHER</span>
          <h1>Good food.<br /><em>Thoughtfully</em> managed.</h1>
          <p>
            A warm welcome for guests and a calmer way to run the restaurant
            behind every memorable meal.
          </p>
          <div className="hero-actions">
            <Link className="hero-primary" to="/menu">Explore the menu <span>→</span></Link>
            {!user && <Link className="hero-secondary" to="/register">Join us</Link>}
            {user?.role === "admin" && <Link className="hero-secondary" to="/admin">Open dashboard</Link>}
          </div>
        </div>
        <div className="hero-art" aria-label="Illustration of a beautifully set restaurant table">
          <div className="hero-sun" />
          <div className="hero-table">
            <span className="hero-plate" />
            <span className="hero-glass" />
            <span className="hero-branch">✳</span>
          </div>
          <span className="hero-art-caption">SERVED WITH CARE · SINCE ALWAYS</span>
        </div>
      </section>
      <section className="home-note">
        <span className="eyebrow">THE GATHER &amp; GRAIN EXPERIENCE</span>
        <h2>Every detail has a place.<br />Every guest belongs.</h2>
        <Link to="/menu">Discover what’s cooking <span>→</span></Link>
      </section>
    </main>
  );
}
