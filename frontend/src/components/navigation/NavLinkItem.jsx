import { NavLink } from "react-router-dom";
import NavIcon from "./NavIcon.jsx";

export default function NavLinkItem({ to, label, icon, onClick, className = "" }) {
  return (
    <NavLink
      to={to}
      end={to === "/" || to === "/admin"}
      onClick={onClick}
      className={({ isActive }) =>
        `top-nav-link${isActive ? " is-active" : ""}${className ? ` ${className}` : ""}`
      }
    >
      {icon && <NavIcon name={icon} size={17} />}
      <span>{label}</span>
    </NavLink>
  );
}
