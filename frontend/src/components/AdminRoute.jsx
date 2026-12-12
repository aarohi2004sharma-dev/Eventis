import { Link, Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";
import { isTokenExpired } from "../utils/jwt.js";

export default function AdminRoute() {
  const { isAuthenticated, token, user } = useAuth();
  const location = useLocation();

  if (!isAuthenticated || !token || isTokenExpired(token)) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  if (user?.role !== "Admin") {
    return (
      <section className="mx-auto max-w-lg rounded-2xl border border-coral bg-surface p-8 text-center shadow-xs">
        <span className="inline-block rounded-full bg-coral/15 px-3 py-1 text-xs font-semibold text-coral">
          403 Forbidden
        </span>
        <h1 className="mt-4 text-2xl font-bold text-ink">
          Access Denied — Admin Access Required
        </h1>
        <p className="mt-2 text-sm text-muted">
          Your account does not have administrator permissions to view this page.
        </p>
        <Link
          to="/dashboard"
          className="mt-6 inline-block rounded-xl bg-coral px-5 py-2.5 text-sm font-semibold text-white transition-opacity hover:opacity-90"
        >
          Back to Upcoming Events
        </Link>
      </section>
    );
  }

  return <Outlet />;
}
