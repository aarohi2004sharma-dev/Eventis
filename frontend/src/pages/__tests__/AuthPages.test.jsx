import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { AuthProvider } from "../../context/AuthContext.jsx";
import LoginPage from "../LoginPage.jsx";
import RegisterPage from "../RegisterPage.jsx";
import { ApiError, authApi } from "../../api/client.js";

function makeJwt(payload) {
  const encode = (obj) =>
    btoa(JSON.stringify(obj))
      .replace(/\+/g, "-")
      .replace(/\//g, "_")
      .replace(/=+$/, "");
  return `${encode({ alg: "HS256", typ: "JWT" })}.${encode(payload)}.sig`;
}

describe("Authentication pages (Register & Login)", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("RegisterPage omits Admin role option and submits public registration", async () => {
    const registerSpy = vi.spyOn(authApi, "register").mockResolvedValueOnce({
      id: 1,
      name: "Priya",
      email: "priya@example.com",
      role: "User",
    });

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/register"]}>
        <AuthProvider>
          <Routes>
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/login" element={<div>Login Destination</div>} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    );

    expect(screen.queryByLabelText(/role/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/admin/i)).not.toBeInTheDocument();

    await user.type(screen.getByLabelText(/name/i), "Priya");
    await user.type(screen.getByLabelText(/email/i), "priya@example.com");
    await user.type(screen.getByLabelText(/password/i), "Password123!");
    await user.click(screen.getByRole("button", { name: /create account|register/i }));

    await waitFor(() => {
      expect(registerSpy).toHaveBeenCalledWith({
        name: "Priya",
        email: "priya@example.com",
        password: "Password123!",
      });
    });

    expect(await screen.findByText("Login Destination")).toBeInTheDocument();
  });

  it("RegisterPage surfaces 409 duplicate email error", async () => {
    vi.spyOn(authApi, "register").mockRejectedValueOnce(
      new ApiError("A user with this email already exists", 409)
    );

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/register"]}>
        <AuthProvider>
          <RegisterPage />
        </AuthProvider>
      </MemoryRouter>
    );

    await user.type(screen.getByLabelText(/name/i), "Priya");
    await user.type(screen.getByLabelText(/email/i), "priya@example.com");
    await user.type(screen.getByLabelText(/password/i), "Password123!");
    await user.click(screen.getByRole("button", { name: /create account|register/i }));

    expect(
      await screen.findByText(/a user with this email already exists/i)
    ).toBeInTheDocument();
  });

  it("LoginPage handles 401 error and redirects on successful login", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    const validToken = makeJwt({ sub: "priya@example.com", role: "User", exp: futureExp });

    const loginSpy = vi
      .spyOn(authApi, "login")
      .mockRejectedValueOnce(new ApiError("Invalid email or password", 401))
      .mockResolvedValueOnce({ access_token: validToken, token_type: "bearer" });

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/login"]}>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/dashboard" element={<div>User Dashboard Home</div>} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    );

    await user.type(screen.getByLabelText(/email/i), "priya@example.com");
    await user.type(screen.getByLabelText(/password/i), "wrongpass");
    await user.click(screen.getByRole("button", { name: /sign in|log in/i }));

    expect(await screen.findByText(/invalid email or password/i)).toBeInTheDocument();

    await user.clear(screen.getByLabelText(/password/i));
    await user.type(screen.getByLabelText(/password/i), "Password123!");
    await user.click(screen.getByRole("button", { name: /sign in|log in/i }));

    await waitFor(() => {
      expect(loginSpy).toHaveBeenCalledTimes(2);
    });
    expect(await screen.findByText("User Dashboard Home")).toBeInTheDocument();
  });
});
