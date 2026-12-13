import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useCart } from "../../context/CartContext.jsx";
import { useAuth } from "../../context/AuthContext.jsx";
import AlertMessage from "../common/AlertMessage.jsx";
import NavIcon from "./NavIcon.jsx";
import NavLinkItem from "./NavLinkItem.jsx";
import ProfileDropdown from "./ProfileDropdown.jsx";

export default function NavigationBar({
  variant,
  links,
  accountLinks = [],
  showCart = false,
}) {
  const { user, logout, logoutError } = useAuth();
  const { cart } = useCart();
  const location = useLocation();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);
  const cartCount = cart?.total_items ?? 0;

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  async function handleLogout() {
    try {
      await logout();
      navigate("/login", { replace: true });
    } catch {
      navigate("/login", { replace: true });
    }
  }

  function closeMobile() {
    setMobileOpen(false);
  }

  return (
    <>
      <header className={`topbar topbar-${variant}`}>
        <div className="topbar-inner">
          <Link className="brand-lockup" to="/" aria-label="Restaurant Management System home">
            <span className="brand-emblem" aria-hidden="true">R</span>
            <span className="brand-title">
              <span>Restaurant</span>
              <strong>Management System</strong>
              <small>GOOD FOOD, WELL RUN.</small>
            </span>
            {variant === "admin" && <span className="admin-label">Admin panel</span>}
          </Link>

          <nav className="desktop-nav" aria-label="Main navigation">
            {links.map((item) =>
              item.items ? (
                <NavGroup key={item.label} item={item} />
              ) : (
                <NavLinkItem key={item.to} {...item} />
              ),
            )}
          </nav>

          <div className="topbar-actions">
            {showCart && (
              <Link className="cart-action" to="/cart" aria-label={`Shopping cart, ${cartCount} items`}>
                <NavIcon name="cart" size={20} />
                <span>Cart</span>
                <span className="cart-badge">{cartCount > 99 ? "99+" : cartCount}</span>
              </Link>
            )}
            {user ? (
              <ProfileDropdown
                user={user}
                links={accountLinks}
                onLogout={handleLogout}
                onNavigate={closeMobile}
              />
            ) : (
              <div className="public-actions">
                <Link className="login-action" to="/login">Sign in</Link>
                <Link className="register-action" to="/register">Create account</Link>
              </div>
            )}
            <button
              className="mobile-menu-toggle"
              type="button"
              aria-label={mobileOpen ? "Close navigation menu" : "Open navigation menu"}
              aria-expanded={mobileOpen}
              onClick={() => setMobileOpen((value) => !value)}
            >
              <NavIcon name={mobileOpen ? "close" : "menu"} size={22} />
            </button>
          </div>
        </div>

        <div className={`mobile-navigation${mobileOpen ? " is-open" : ""}`} aria-hidden={!mobileOpen}>
          <nav className="mobile-nav-links" aria-label="Mobile navigation">
            {links.map((item) =>
              item.items ? (
                <div className="mobile-nav-group" key={item.label}>
                  <span className="mobile-group-heading">{item.label}</span>
                  {item.items.map((link) => (
                    <NavLinkItem
                      key={link.to}
                      {...link}
                      className="mobile-nav-link"
                      onClick={closeMobile}
                    />
                  ))}
                </div>
              ) : (
                <NavLinkItem
                  key={item.to}
                  {...item}
                  className="mobile-nav-link"
                  onClick={closeMobile}
                />
              ),
            )}
            {user ? (
              <ProfileDropdown
                mobile
                user={user}
                links={accountLinks}
                onLogout={handleLogout}
                onNavigate={closeMobile}
              />
            ) : (
              <div className="mobile-public-actions">
                <Link className="mobile-nav-link" to="/login" onClick={closeMobile}>Sign in</Link>
                <Link className="register-action" to="/register" onClick={closeMobile}>Create account</Link>
              </div>
            )}
          </nav>
          {logoutError && <AlertMessage>{logoutError}</AlertMessage>}
        </div>
      </header>
      {logoutError && (
        <div className="nav-feedback">
          <AlertMessage>{logoutError}</AlertMessage>
        </div>
      )}
    </>
  );
}

function NavGroup({ item }) {
  const location = useLocation();
  const [open, setOpen] = useState(false);
  const isActive = item.items.some(
    (link) => location.pathname === link.to || location.pathname.startsWith(`${link.to}/`),
  );

  useEffect(() => {
    setOpen(false);
  }, [location.pathname]);

  return (
    <div className={`nav-group${open ? " is-open" : ""}`}>
      <button
        className={`top-nav-link nav-group-trigger${isActive ? " is-active" : ""}`}
        type="button"
        aria-haspopup="true"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
      >
        <span>{item.label}</span><NavIcon name="chevron" size={14} />
      </button>
      <div className="nav-group-menu">
        {item.items.map((link) => (
          <NavLinkItem key={link.to} {...link} />
        ))}
      </div>
    </div>
  );
}
