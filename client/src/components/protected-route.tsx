import { useAuth } from "@/hooks/use-auth-hook";
import { Redirect, Route } from "wouter";
import { Loader2 } from "lucide-react";

export function ProtectedRoute({
  component: Component,
  path,
  adminOnly = false
}: {
  component: any;
  path: string;
  adminOnly?: boolean;
}) {
  const { user, isLoading } = useAuth();

  return (
    <Route path={path}>
      {(params) => {
        if (isLoading) {
          return (
            <div className="flex h-screen w-full items-center justify-center bg-background">
              <Loader2 className="h-8 w-8 animate-spin text-primary" />
            </div>
          );
        }

        if (!user) {
          const isEmployeeRoute = path.startsWith('/employee/');
          const isAdminRoute = adminOnly || path === "/dashboard" || path.startsWith('/admin/');
          return <Redirect to={isEmployeeRoute ? "/employee/login" : isAdminRoute ? "/admin/login" : "/login"} />;
        }

        const isEmployeeRoute = path.startsWith('/employee/');
        const isEmployee = !user.role || (user.role.toLowerCase() !== "administrator" && user.role.toLowerCase() !== "admin");

        if (adminOnly && isEmployee) {
          return <Redirect to="/employee/dashboard" />;
        }

        // If employee tries to access an admin dashboard or generic page they shouldn't
        if (!isEmployeeRoute && isEmployee && path === "/dashboard") {
          return <Redirect to="/employee/dashboard" />;
        }

        // Admins can freely access all employee routes for preview/management purposes

        return <Component params={params} />;
      }}
    </Route>
  );
}
