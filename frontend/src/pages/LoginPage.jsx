import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import AlertBanner from "../components/AlertBanner.jsx";
import { useAuth } from "../context/AuthContext.jsx";

function resolvePostLoginPath(role, fromLocation) {
  const fromPath = fromLocation?.pathname;
  if (role === "Admin") {
    if (fromPath && (fromPath === "/admin" || fromPath.startsWith("/events/"))) {
      return fromPath;
    }
    return "/admin";
  }

  if (
    fromPath &&
    fromPath !== "/" &&
    fromPath !== "/login" &&
    fromPath !== "/register" &&
    fromPath !== "/admin"
  ) {
    return fromPath;
  }
  return "/dashboard";
}

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [email, setEmail] = useState(location.state?.registeredEmail ?? "");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [fieldErrors, setFieldErrors] = useState({});
  const [submitting, setSubmitting] = useState(false);

  const successBanner = location.state?.message ?? "";

  function clearFieldError(field) {
    if (fieldErrors[field]) {
      setFieldErrors((prev) => ({ ...prev, [field]: false }));
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setFieldErrors({});

    const trimmedEmail = email.trim();
    if (!trimmedEmail || !password) {
      setFieldErrors({
        email: !trimmedEmail,
        password: !password,
      });
      setError("Please enter both your email and password.");
      return;
    }

    setSubmitting(true);
    try {
      const authenticatedUser = await login({ email: trimmedEmail, password });
      const destination = resolvePostLoginPath(
        authenticatedUser?.role,
        location.state?.from
      );
      navigate(destination, { replace: true });
    } catch (err) {
      if (err?.status === 401) {
        setFieldErrors({ email: true, password: true });
      }
      setError(err?.message || "Unable to sign in. Please check your credentials.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="mx-auto max-w-md py-4 sm:py-8">
      <div className="overflow-hidden rounded-2xl border border-border bg-surface shadow-sm">
        <div
          aria-hidden="true"
          className="h-1.5 w-full bg-gradient-to-r from-coral via-yellow to-mint"
        />
        <div className="p-6 sm:p-8">
          <div className="mb-6">
            <img
              src="/images/eventis-logo.png"
              alt="Eventis"
              className="mb-5 h-[94px] w-auto object-contain sm:h-[110px]"
            />
            <span className="inline-flex items-center gap-1.5 rounded-full bg-butter px-3 py-1 text-xs font-semibold text-ink">
              Welcome back
            </span>
            <h1 className="mt-3 text-2xl font-bold tracking-tight text-ink">
              Sign in to Eventis
            </h1>
            <p className="mt-1 text-sm text-muted">
              Access your bookings and reserve tickets in seconds.
            </p>
          </div>

          <AlertBanner variant="success" className="mb-4">
            {successBanner}
          </AlertBanner>

          <AlertBanner id="login-error" variant="error" className="mb-4">
            {error}
          </AlertBanner>

          <form onSubmit={handleSubmit} className="space-y-4" noValidate>
            <div>
              <label htmlFor="login-email" className="block text-sm font-medium text-ink">
                Email
              </label>
              <input
                id="login-email"
                type="email"
                autoComplete="email"
                required
                aria-invalid={fieldErrors.email ? "true" : undefined}
                aria-describedby={error ? "login-error" : undefined}
                value={email}
                onChange={(e) => {
                  setEmail(e.target.value);
                  clearFieldError("email");
                }}
                placeholder="you@example.com"
                className="mt-1.5 w-full rounded-xl border border-border bg-bg px-3.5 py-2.5 text-sm text-ink transition-colors placeholder:text-muted focus:border-coral focus:bg-surface focus:outline-none aria-[invalid=true]:border-coral"
              />
            </div>

            <div>
              <label htmlFor="login-password" className="block text-sm font-medium text-ink">
                Password
              </label>
              <input
                id="login-password"
                type="password"
                autoComplete="current-password"
                required
                aria-invalid={fieldErrors.password ? "true" : undefined}
                aria-describedby={error ? "login-error" : undefined}
                value={password}
                onChange={(e) => {
                  setPassword(e.target.value);
                  clearFieldError("password");
                }}
                placeholder="Enter your password"
                className="mt-1.5 w-full rounded-xl border border-border bg-bg px-3.5 py-2.5 text-sm text-ink transition-colors placeholder:text-muted focus:border-coral focus:bg-surface focus:outline-none aria-[invalid=true]:border-coral"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-xl bg-coral px-4 py-2.5 text-sm font-semibold text-white shadow-xs transition-all hover:opacity-90 active:scale-[0.99] disabled:cursor-not-allowed disabled:bg-disabled disabled:text-muted cursor-pointer"
            >
              {submitting ? "Signing in..." : "Sign In"}
            </button>
          </form>

          <p className="mt-6 border-t border-border pt-5 text-center text-sm text-muted">
            New to Eventis?{" "}
            <Link to="/register" className="font-semibold text-coral hover:underline">
              Create an account
            </Link>
          </p>
        </div>
      </div>
    </section>
  );
}
