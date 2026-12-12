import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";

function navLinkClass({ isActive }) {
  return `rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
    isActive
      ? "bg-butter text-ink font-semibold"
      : "text-ink/80 hover:bg-butter/50 hover:text-ink"
  }`;
}

export default function Layout() {
  const { isAuthenticated, user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const menuButtonRef = useRef(null);

  useEffect(() => {
    setMobileMenuOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!mobileMenuOpen) {
      return undefined;
    }

    function handleKeyDown(event) {
      if (event.key === "Escape") {
        setMobileMenuOpen(false);
        menuButtonRef.current?.focus();
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [mobileMenuOpen]);

  function handleLogout() {
    setMobileMenuOpen(false);
    logout();
    navigate("/login", { replace: true });
  }

  function closeMobileMenu() {
    setMobileMenuOpen(false);
  }

  const isAdmin = isAuthenticated && user?.role === "Admin";
  const homePath = isAdmin ? "/admin" : isAuthenticated ? "/dashboard" : "/login";

  return (
    <div className="min-h-screen flex flex-col bg-bg text-ink">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-lg focus:bg-coral focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white focus:shadow-md"
      >
        Skip to main content
      </a>

      <header className="sticky top-0 z-20 border-b border-border bg-surface/95 backdrop-blur-xs">
        <div
          aria-hidden="true"
          className="h-1 w-full bg-gradient-to-r from-coral via-yellow to-mint"
        />
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 py-1.5 sm:px-6 sm:py-2 lg:px-8">
          <Link to={homePath} onClick={closeMobileMenu} className="group flex shrink-0 items-center">
            <img
              src="/images/eventis-logo.png"
              alt="Eventis"
              className="h-[78px] w-auto max-w-[170px] object-contain transition-transform duration-200 group-hover:scale-[1.02] sm:h-[86px] sm:max-w-none lg:h-[94px]"
            />
          </Link>

          <button
            ref={menuButtonRef}
            type="button"
            onClick={() => setMobileMenuOpen((prev) => !prev)}
            aria-expanded={mobileMenuOpen}
            aria-controls="primary-navigation"
            aria-label="Toggle navigation menu"
            className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-border bg-surface px-3 py-2 text-sm font-medium text-ink transition-colors hover:bg-butter/60 md:hidden cursor-pointer"
          >
            {mobileMenuOpen ? "Close" : "Menu"}
          </button>

          <nav
            id="primary-navigation"
            aria-label="Primary navigation"
            className={`${
              mobileMenuOpen ? "flex" : "hidden"
            } w-full flex-col gap-2 border-t border-border pt-3 md:flex md:w-auto md:flex-row md:flex-wrap md:items-center md:border-t-0 md:pt-0`}
          >
            {isAuthenticated ? (
              isAdmin ? (
                <>
                  <NavLink to="/admin" className={navLinkClass} onClick={closeMobileMenu}>
                    Admin Dashboard
                  </NavLink>
                  <span className="inline-flex max-w-full self-start items-center truncate rounded-full border border-yellow/60 bg-yellow/45 px-3 py-1 text-xs font-semibold text-ink md:max-w-[220px] md:self-auto">
                    Admin · {user?.email}
                  </span>
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="rounded-lg border border-border bg-surface px-3 py-2 text-left text-sm font-medium text-ink transition-colors hover:border-coral/40 hover:bg-butter/60 md:text-center cursor-pointer"
                  >
                    Logout
                  </button>
                </>
              ) : (
                <>
                  <NavLink to="/dashboard" className={navLinkClass} onClick={closeMobileMenu}>
                    User Dashboard
                  </NavLink>
                  <NavLink to="/my-bookings" className={navLinkClass} onClick={closeMobileMenu}>
                    My Bookings
                  </NavLink>
                  <span className="inline-flex max-w-full self-start items-center truncate rounded-full border border-butter bg-butter/80 px-3 py-1 text-xs font-medium text-ink md:max-w-[220px] md:self-auto">
                    {user?.email}
                  </span>
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="rounded-lg border border-border bg-surface px-3 py-2 text-left text-sm font-medium text-ink transition-colors hover:border-coral/40 hover:bg-butter/60 md:text-center cursor-pointer"
                  >
                    Logout
                  </button>
                </>
              )
            ) : (
              <>
                <NavLink to="/login" className={navLinkClass} onClick={closeMobileMenu}>
                  Sign In
                </NavLink>
                <Link
                  to="/register"
                  onClick={closeMobileMenu}
                  className="rounded-lg bg-coral px-3.5 py-2 text-center text-sm font-semibold text-white shadow-2xs transition-all hover:opacity-90"
                >
                  Register
                </Link>
              </>
            )}
          </nav>
        </div>
      </header>

      <main
        id="main-content"
        tabIndex={-1}
        className="eventis-page-enter mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 lg:px-8 focus:outline-none"
      >
        <Outlet />
      </main>

      <footer className="border-t border-border bg-surface py-6">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-2 px-4 text-xs text-muted sm:flex-row sm:px-6 lg:px-8">
          <div className="flex items-center gap-2">
            <span className="inline-block h-2 w-2 rounded-full bg-coral" aria-hidden="true" />
            <p className="font-semibold text-ink">Eventis Ticket Booking</p>
          </div>
          <p>Discover upcoming events, reserve seats, and manage your bookings.</p>
        </div>
      </footer>
    </div>
  );
}
