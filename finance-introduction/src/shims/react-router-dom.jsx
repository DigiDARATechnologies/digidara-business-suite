// The copied Finance home components use react-router <Link to="/login">.
// Here those routes live on the Finance app's own domain, so links go there.
const APP_URL = import.meta.env.VITE_FINANCE_APP_URL || "https://finance.digidaraaibusiness.com";

export function Link({ to = "/", children, ...props }) {
  const href = typeof to === "string" && to.startsWith("#") ? to : `${APP_URL}${to}`;
  return <a href={href} {...props}>{children}</a>;
}
