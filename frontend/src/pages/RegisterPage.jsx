import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import AlertBanner from "../components/AlertBanner.jsx";
import { useAuth } from "../context/AuthContext.jsx";

export default function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [fieldErrors, setFieldErrors] = useState({});
  const [submitting, setSubmitting] = useState(false);

  function clearFieldError(field) {
    if (fieldErrors[field]) {
      setFieldErrors((prev) => ({ ...prev, [field]: false }));
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setFieldErrors({});

    const trimmedName = name.trim();
    const trimmedEmail = email.trim();

    if (!trimmedName) {
      setFieldErrors({ name: true });
      setError("Please enter your full name.");
      return;
    }
    if (!trimmedEmail) {
      setFieldErrors({ email: true });
      setError("Please enter a valid email address.");
      return;
    }
    if (password.length < 8) {
      setFieldErrors({ password: true });
      setError("Password must be at least 8 characters long.");
      return;
    }

    setSubmitting(true);
    try {
      await register({
        name: trimmedName,
        email: trimmedEmail,
        password,
      });
      navigate("/login", {
        replace: true,
        state: {
          registeredEmail: trimmedEmail,
          message: "Account created! Please sign in with your new credentials.",
        },
      });
    } catch (err) {
      if (err?.status === 409) {
        setFieldErrors({ email: true });
      }
      setError(err?.message || "Unable to create account. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="mx-auto max-w-md py-4 sm:py-8">
      <div className="overflow-hidden rounded-2xl border border-border bg-surface shadow-sm">
        <div
          aria-hidden="true"
          className="h-1.5 w-full bg-gradient-to-r from-yellow via-coral to-mint"
        />
        <div className="p-6 sm:p-8">
          <div className="mb-6">
            <img
              src="/images/eventis-logo.png"
              alt="Eventis"
              className="mb-5 h-[94px] w-auto object-contain sm:h-[110px]"
            />
            <span className="inline-block rounded-full bg-yellow/40 px-3 py-1 text-xs font-semibold text-ink">
              Join Eventis
            </span>
            <h1 className="mt-3 text-2xl font-bold tracking-tight text-ink">
              Create your account
            </h1>
            <p className="mt-1 text-sm text-muted">
              Sign up to book tickets for concerts, workshops, and live shows.
            </p>
          </div>

          <AlertBanner id="register-error" variant="error" className="mb-4">
            {error}
          </AlertBanner>

          <form onSubmit={handleSubmit} className="space-y-4" noValidate>
            <div>
              <label htmlFor="register-name" className="block text-sm font-medium text-ink">
                Full Name
              </label>
              <input
                id="register-name"
                type="text"
                autoComplete="name"
                required
                maxLength={100}
                aria-invalid={fieldErrors.name ? "true" : undefined}
                aria-describedby={error ? "register-error" : undefined}
                value={name}
                onChange={(e) => {
                  setName(e.target.value);
                  clearFieldError("name");
                }}
                placeholder="Priya Sharma"
                className="mt-1.5 w-full rounded-xl border border-border bg-bg px-3.5 py-2.5 text-sm text-ink transition-colors placeholder:text-muted focus:border-coral focus:bg-surface focus:outline-none aria-[invalid=true]:border-coral"
              />
            </div>

            <div>
              <label htmlFor="register-email" className="block text-sm font-medium text-ink">
                Email
              </label>
              <input
                id="register-email"
                type="email"
                autoComplete="email"
                required
                aria-invalid={fieldErrors.email ? "true" : undefined}
                aria-describedby={error ? "register-error" : undefined}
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
              <label htmlFor="register-password" className="block text-sm font-medium text-ink">
                Password
              </label>
              <input
                id="register-password"
                type="password"
                autoComplete="new-password"
                required
                minLength={8}
                maxLength={128}
                aria-invalid={fieldErrors.password ? "true" : undefined}
                aria-describedby={error ? "register-error" : undefined}
                value={password}
                onChange={(e) => {
                  setPassword(e.target.value);
                  clearFieldError("password");
                }}
                placeholder="At least 8 characters"
                className="mt-1.5 w-full rounded-xl border border-border bg-bg px-3.5 py-2.5 text-sm text-ink transition-colors placeholder:text-muted focus:border-coral focus:bg-surface focus:outline-none aria-[invalid=true]:border-coral"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-xl bg-coral px-4 py-2.5 text-sm font-semibold text-white shadow-xs transition-all hover:opacity-90 active:scale-[0.99] disabled:cursor-not-allowed disabled:bg-disabled disabled:text-muted cursor-pointer"
            >
              {submitting ? "Creating account..." : "Create Account"}
            </button>
          </form>

          <p className="mt-6 border-t border-border pt-5 text-center text-sm text-muted">
            Already have an account?{" "}
            <Link to="/login" className="font-semibold text-coral hover:underline">
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </section>
  );
}
