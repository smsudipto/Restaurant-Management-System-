import NavigationBar from "./NavigationBar.jsx";
import { publicLinks } from "./navigationConfig.js";

export default function PublicNavbar() {
  return <NavigationBar variant="public" links={publicLinks} />;
}
