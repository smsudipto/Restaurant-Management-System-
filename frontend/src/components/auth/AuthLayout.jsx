export default function AuthLayout({ children, eyebrow, title, subtitle, alternate }) {
  return (
    <main className="auth-page">
      <section className="auth-card" aria-label={title}>
        <aside className="brand-panel">
          <div className="brand-mark" aria-hidden="true">g.</div>
          <span className="brand-name">Gather <i>&amp;</i> Grain</span>
          <span className="brand-caption">A little more joy at every table.</span>
          <div className="brand-art" aria-hidden="true">
            <span className="art-plate" />
            <span className="art-leaf art-leaf-one" />
            <span className="art-leaf art-leaf-two" />
            <span className="art-spark art-spark-one">✦</span>
            <span className="art-spark art-spark-two">✦</span>
          </div>
          <p className="brand-note">Good food. Great company. Thoughtful service.</p>
        </aside>
        <section className="form-panel">
          <div className="mobile-brand">Gather <i>&amp;</i> Grain</div>
          <span className="eyebrow">{eyebrow}</span>
          <h1>{title}</h1>
          <p className="auth-subtitle">{subtitle}</p>
          {children}
          <div className="auth-alternate">{alternate}</div>
          <p className="legal-note">Made for the moments that bring us together.</p>
        </section>
      </section>
    </main>
  );
}
