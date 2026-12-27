import { Link, Navigate, useLocation } from "react-router-dom";
import { Loader2, ShieldAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/context/AuthContext";
import type { UserRole } from "@/types/api";

export function ProtectedRoute({
  allowedRoles,
  loginPath = "/login",
  children,
}: {
  allowedRoles?: UserRole[];
  loginPath?: string;
  children: React.ReactNode;
}) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-cream text-forest">
        <Loader2 className="h-8 w-8 animate-spin text-forest" />
        <p className="mt-3 text-sm font-medium text-charcoal-muted">Verifying your session…</p>
      </div>
    );
  }

  if (!user) {
    return <Navigate to={loginPath} replace state={{ from: location.pathname }} />;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-cream px-4 text-center">
        <div className="max-w-md rounded-3xl border border-cream-border bg-white p-8 shadow-card">
          <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-danger-tint text-danger">
            <ShieldAlert className="h-7 w-7" />
          </div>
          <h1 className="font-display text-2xl font-extrabold text-forest">Access Restricted</h1>
          <p className="mt-2 text-sm text-charcoal-muted">
            Your account (<span className="font-semibold text-forest">{user.role}</span>) does not have
            permission to view this portal.
          </p>
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            <Button asChild variant="default" className="rounded-full">
              <Link to={user.role === "ADMIN" ? "/admin" : "/student"}>Go to My Portal</Link>
            </Button>
            <Button asChild variant="outline" className="rounded-full">
              <Link to="/">Home</Link>
            </Button>
          </div>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
