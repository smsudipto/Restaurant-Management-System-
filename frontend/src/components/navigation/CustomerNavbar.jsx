import NavigationBar from "./NavigationBar.jsx";
import { customerAccountLinks, customerLinks } from "./navigationConfig.js";

export default function CustomerNavbar() {
  return (
    <NavigationBar
      variant="customer"
      links={customerLinks}
      accountLinks={customerAccountLinks}
      showCart
    />
  );
}
