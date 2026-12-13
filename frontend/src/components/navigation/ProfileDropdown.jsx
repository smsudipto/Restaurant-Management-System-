import { useEffect, useRef, useState } from "react";
import { NavLink } from "react-router-dom";
import NavIcon from "./NavIcon.jsx";

export default function ProfileDropdown({
  user,
  links,
  onLogout,
  onNavigate,
  mobile = false,
}) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef(null);

  useEffect(() => {
    function closeOnOutsideClick(event) {
      if (!containerRef.current?.contains(event.target)) setOpen(false);
    }
    function closeOnEscape(event) {
      if (event.key === "Escape") setOpen(false);
    }
    document.addEventListener("pointerdown", closeOnOutsideClick);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOnOutsideClick);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, []);

  const name = user?.full_name || user?.email || "Account";
  const initial = name.charAt(0).toUpperCase();

  if (mobile) {
    return (
      <div className="mobile-profile-block">
        <div className="mobile-user-heading">
          <span className="profile-avatar">{initial}</span>
          <span><strong>{name}</strong><small>{user?.role === "admin" ? "Administrator" : user?.email}</small></span>
        </div>
        {links.map((link) => (
          <NavLink
            className={({ isActive }) =>
              `mobile-nav-link${isActive ? " is-active" : ""}`
            }
            key={link.to}
            to={link.to}
            onClick={onNavigate}
          >
            {link.label}
          </NavLink>
        ))}
        <button className="mobile-nav-link mobile-logout" type="button" onClick={onLogout}>
          <NavIcon name="logout" size={16} /> Sign out
        </button>
      </div>
    );
  }

  return (
    <div className="profile-menu-wrap" ref={containerRef}>
      <button
        className={`profile-trigger${open ? " is-open" : ""}`}
        type="button"
        aria-expanded={open}
        aria-haspopup="menu"
        onClick={() => setOpen((value) => !value)}
      >
        <span className="profile-avatar">{initial}</span>
        <span className="profile-trigger-copy">
          <strong>{user?.full_name || "My account"}</strong>
          <small>{user?.role === "admin" ? "Administrator" : "Customer"}</small>
        </span>
        <NavIcon name="chevron" size={15} className="profile-chevron" />
      </button>
      <div className={`profile-dropdown${open ? " is-open" : ""}`} role="menu" aria-hidden={!open}>
        <div className="dropdown-user">
          <strong>{name}</strong>
          <span>{user?.email}</span>
        </div>
        {links.map((link) => (
          <NavLink
            className={({ isActive }) =>
              `dropdown-link${isActive ? " is-active" : ""}`
            }
            key={link.to}
            to={link.to}
            role="menuitem"
            tabIndex={open ? 0 : -1}
            onClick={() => {
              setOpen(false);
              onNavigate?.();
            }}
          >
            {link.label}
          </NavLink>
        ))}
        <button
          className="dropdown-link dropdown-logout"
          type="button"
          role="menuitem"
          tabIndex={open ? 0 : -1}
          onClick={() => {
            setOpen(false);
            onLogout();
          }}
        >
          <NavIcon name="logout" size={16} /> Sign out
        </button>
      </div>
    </div>
  );
}
