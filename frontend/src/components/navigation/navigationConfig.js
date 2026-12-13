export const publicLinks = [
  { to: "/", label: "Home", icon: "home" },
  { to: "/menu", label: "Food menu", icon: "plate" },
];

export const customerLinks = [
  { to: "/", label: "Home", icon: "home" },
  { to: "/menu", label: "Food menu", icon: "plate" },
  { to: "/my-orders", label: "My orders", icon: "receipt" },
  { to: "/my-payments", label: "My payments", icon: "payment" },
];

export const customerAccountLinks = [
  { to: "/profile", label: "My profile" },
  { to: "/my-orders", label: "My orders" },
  { to: "/my-payments", label: "My payments" },
];

export const adminLinks = [
  { to: "/admin", label: "Dashboard", icon: "home" },
  {
    label: "Restaurant",
    items: [
      { to: "/admin/categories", label: "Categories", icon: "grid" },
      { to: "/admin/foods", label: "Food management", icon: "food" },
      { to: "/admin/tables", label: "Tables", icon: "table" },
      { to: "/admin/customers", label: "Customers", icon: "people" },
    ],
  },
  {
    label: "Operations",
    items: [
      { to: "/admin/orders", label: "Orders", icon: "receipt" },
      { to: "/admin/payments", label: "Payments", icon: "payment" },
      { to: "/admin/reports", label: "Sales reports", icon: "chart" },
    ],
  },
];

export const adminAccountLinks = [
  { to: "/admin/profile", label: "Admin profile" },
  { to: "/admin", label: "Dashboard" },
];
