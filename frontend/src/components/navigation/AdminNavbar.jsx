import NavigationBar from "./NavigationBar.jsx";
import { adminAccountLinks, adminLinks } from "./navigationConfig.js";

export default function AdminNavbar() {
  return (
    <NavigationBar
      variant="admin"
      links={adminLinks}
      accountLinks={adminAccountLinks}
    />
  );
}
