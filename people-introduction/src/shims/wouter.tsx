// The copied People Navbar uses wouter. On digidaraaibusiness.com/people the
// page is "/" and app routes (employee/admin login) live on the People app's domain.
import type { AnchorHTMLAttributes } from "react";
const APP_URL = import.meta.env.VITE_PEOPLE_APP_URL || "https://people.digidaraaibusiness.com";

export function Link({ href = "/", children, ...props }: AnchorHTMLAttributes<HTMLAnchorElement>) {
  const target = href.startsWith("#") ? href : `${APP_URL}${href}`;
  return <a href={target} {...props}>{children}</a>;
}

export function useLocation(): [string, (to: string) => void] {
  return ["/", (to: string) => { window.location.hash = to.split("#")[1] || ""; }];
}
