import { Link, Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";
import { isTokenExpired } from "../utils/jwt.js";

export default function ProtectedRoute({ allowedRoles = null }) {
  const { isAuthenticated, token, user } = useAuth();
  const location = useLocation();

  if (!isAuthenticated || !token || isTokenExpired(token)) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  if (Array.isArray(allowedRoles) && !allowedRoles.includes(user?.role)) {
    const isAdmin = user?.role === "Admin";
    return (
      <section className="mx-auto max-w-lg rounded-2xl border border-border bg-surface p-8 text-center shadow-xs">
        <span className="inline-block rounded-full bg-butter px-3 py-1 text-xs font-semibold text-ink">
          User Account Required
        </span>
        <h1 className="mt-4 text-2xl font-bold text-ink">
          Standard User Accounts Only
        </h1>
        <p className="mt-2 text-sm text-muted">
          This area is reserved for attendee accounts. Use your role dashboard to manage events.
        </p>
        <Link
          to={isAdmin ? "/admin" : "/dashboard"}
          className="mt-6 inline-block rounded-xl bg-coral px-5 py-2.5 text-sm font-semibold text-white transition-opacity hover:opacity-90"
        >
          {isAdmin ? "Go to Admin Dashboard" : "Go to User Dashboard"}
        </Link>
      </section>
    );
  }

  return <Outlet />;
}
