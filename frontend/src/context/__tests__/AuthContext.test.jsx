import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "../AuthContext.jsx";
import ProtectedRoute from "../../components/ProtectedRoute.jsx";
import { authApi } from "../../api/client.js";
import { TOKEN_STORAGE_KEY } from "../../utils/jwt.js";

function makeJwt(payload) {
  const encode = (obj) =>
    btoa(JSON.stringify(obj))
      .replace(/\+/g, "-")
      .replace(/\//g, "_")
      .replace(/=+$/, "");
  return `${encode({ alg: "HS256", typ: "JWT" })}.${encode(payload)}.sig`;
}

function AuthStatusProbe() {
  const { user, isAuthenticated, login, logout } = useAuth();
  return (
    <div>
      <span data-testid="auth-state">{isAuthenticated ? "logged-in" : "logged-out"}</span>
      <span data-testid="user-email">{user?.email ?? "none"}</span>
      <button onClick={() => login({ email: "alex@example.com", password: "Password123!" })}>
        Do Login
      </button>
      <button onClick={logout}>Do Logout</button>
    </div>
  );
}

describe("AuthContext and ProtectedRoute", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("clears expired token on startup and stays unauthenticated", () => {
    const expired = makeJwt({ sub: "old@example.com", role: "User", exp: 100 });
    localStorage.setItem(TOKEN_STORAGE_KEY, expired);

    render(
      <MemoryRouter>
        <AuthProvider>
          <AuthStatusProbe />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(screen.getByTestId("auth-state")).toHaveTextContent("logged-out");
    expect(localStorage.getItem(TOKEN_STORAGE_KEY)).toBeNull();
  });

  it("loads valid JWT from storage, supports login and logout", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    const token = makeJwt({ sub: "alex@example.com", role: "User", exp: futureExp });
    vi.spyOn(authApi, "login").mockResolvedValueOnce({
      access_token: token,
      token_type: "bearer",
    });

    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <AuthProvider>
          <AuthStatusProbe />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(screen.getByTestId("auth-state")).toHaveTextContent("logged-out");
    await user.click(screen.getByRole("button", { name: "Do Login" }));

    await waitFor(() => {
      expect(screen.getByTestId("auth-state")).toHaveTextContent("logged-in");
    });
    expect(screen.getByTestId("user-email")).toHaveTextContent("alex@example.com");
    expect(localStorage.getItem(TOKEN_STORAGE_KEY)).toBe(token);

    await user.click(screen.getByRole("button", { name: "Do Logout" }));
    expect(screen.getByTestId("auth-state")).toHaveTextContent("logged-out");
    expect(localStorage.getItem(TOKEN_STORAGE_KEY)).toBeNull();
  });

  it("redirects unauthenticated users from ProtectedRoute to /login", () => {
    render(
      <MemoryRouter initialEntries={["/my-bookings"]}>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<div>Login Screen</div>} />
            <Route element={<ProtectedRoute />}>
              <Route path="/my-bookings" element={<div>Secret Bookings</div>} />
            </Route>
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    );

    expect(screen.getByText("Login Screen")).toBeInTheDocument();
    expect(screen.queryByText("Secret Bookings")).not.toBeInTheDocument();
  });

  it("renders protected route content when authenticated", () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    const token = makeJwt({ sub: "maya@example.com", role: "User", exp: futureExp });
    localStorage.setItem(TOKEN_STORAGE_KEY, token);

    render(
      <MemoryRouter initialEntries={["/my-bookings"]}>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<div>Login Screen</div>} />
            <Route element={<ProtectedRoute />}>
              <Route path="/my-bookings" element={<div>Secret Bookings</div>} />
            </Route>
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    );

    expect(screen.getByText("Secret Bookings")).toBeInTheDocument();
  });

  it("logs out automatically when token expiration timer elapses", () => {
    vi.useFakeTimers();
    const nowSeconds = Math.floor(Date.now() / 1000);
    const shortLivedToken = makeJwt({
      sub: "maya@example.com",
      role: "User",
      exp: nowSeconds + 5,
    });
    localStorage.setItem(TOKEN_STORAGE_KEY, shortLivedToken);

    render(
      <MemoryRouter>
        <AuthProvider>
          <AuthStatusProbe />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(screen.getByTestId("auth-state")).toHaveTextContent("logged-in");

    act(() => {
      vi.advanceTimersByTime(6000);
    });

    expect(screen.getByTestId("auth-state")).toHaveTextContent("logged-out");
    expect(localStorage.getItem(TOKEN_STORAGE_KEY)).toBeNull();
  });

  it("logs out and redirects ProtectedRoute to /login when eventis:unauthorized fires", () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    const token = makeJwt({ sub: "maya@example.com", role: "User", exp: futureExp });
    localStorage.setItem(TOKEN_STORAGE_KEY, token);

    render(
      <MemoryRouter initialEntries={["/my-bookings"]}>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<div>Login Screen</div>} />
            <Route element={<ProtectedRoute />}>
              <Route path="/my-bookings" element={<div>Secret Bookings</div>} />
            </Route>
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    );

    expect(screen.getByText("Secret Bookings")).toBeInTheDocument();

    act(() => {
      window.dispatchEvent(new CustomEvent("eventis:unauthorized"));
    });

    expect(screen.getByText("Login Screen")).toBeInTheDocument();
    expect(localStorage.getItem(TOKEN_STORAGE_KEY)).toBeNull();
  });
});
