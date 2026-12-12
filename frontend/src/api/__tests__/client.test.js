import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import viteConfig from "../../../vite.config.js";
import {
  ApiError,
  apiRequest,
  authApi,
  bookingsApi,
  eventsApi,
} from "../client.js";
import { TOKEN_STORAGE_KEY } from "../../utils/jwt.js";

describe("API client and endpoint contracts", () => {
  const fetchMock = vi.fn();

  beforeEach(() => {
    localStorage.clear();
    fetchMock.mockReset();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("attaches Bearer token from storage and returns parsed JSON", async () => {
    localStorage.setItem(TOKEN_STORAGE_KEY, "jwt-token-123");
    fetchMock.mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => [{ id: 1 }],
    });

    const data = await apiRequest("/api/bookings/me");
    expect(data).toEqual([{ id: 1 }]);
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/bookings/me",
      expect.objectContaining({
        headers: expect.objectContaining({
          Authorization: "Bearer jwt-token-123",
        }),
      })
    );
  });

  it("extracts FastAPI detail string or 422 error array into ApiError", async () => {
    fetchMock.mockResolvedValueOnce({
      ok: false,
      status: 409,
      json: async () => ({ detail: "Not enough available seats" }),
    });

    await expect(apiRequest("/api/events/1/book", { method: "POST" })).rejects.toMatchObject({
      name: "ApiError",
      status: 409,
      message: "Not enough available seats",
    });

    fetchMock.mockResolvedValueOnce({
      ok: false,
      status: 422,
      json: async () => ({
        detail: [{ loc: ["body", "tickets"], msg: "Input should be a valid integer" }],
      }),
    });

    await expect(apiRequest("/api/events/1/book", { method: "POST" })).rejects.toBeInstanceOf(
      ApiError
    );
  });

  it("registers public user without sending any role field", async () => {
    fetchMock.mockResolvedValueOnce({
      ok: true,
      status: 201,
      json: async () => ({ id: 10, name: "Jane", email: "jane@example.com", role: "User" }),
    });

    await authApi.register({
      name: "Jane",
      email: "jane@example.com",
      password: "Password123!",
    });

    const [url, options] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/auth/register");
    expect(options.method).toBe("POST");
    const parsedBody = JSON.parse(options.body);
    expect(parsedBody).toEqual({
      name: "Jane",
      email: "jane@example.com",
      password: "Password123!",
    });
    expect(parsedBody.role).toBeUndefined();
  });

  it("logs in via /api/auth/login", async () => {
    fetchMock.mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => ({ access_token: "tok", token_type: "bearer" }),
    });

    const result = await authApi.login({
      email: "jane@example.com",
      password: "Password123!",
    });

    expect(result).toEqual({ access_token: "tok", token_type: "bearer" });
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/auth/login",
      expect.objectContaining({ method: "POST" })
    );
  });

  it("lists upcoming events and builds search query params cleanly", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => [],
    });

    await eventsApi.listUpcoming();
    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      "/api/events",
      expect.any(Object)
    );

    await eventsApi.search({
      name: "Jazz",
      venue: "",
      category: "Music",
      start_date: "2099-06-01",
      end_date: "2099-06-30",
      min_price: "25.00",
      max_price: "",
    });

    const searchUrl = fetchMock.mock.calls[1][0];
    expect(searchUrl).toContain("/api/events/search?");
    expect(searchUrl).toContain("name=Jazz");
    expect(searchUrl).toContain("category=Music");
    expect(searchUrl).toContain("start_date=2099-06-01");
    expect(searchUrl).toContain("end_date=2099-06-30");
    expect(searchUrl).toContain("min_price=25.00");
    expect(searchUrl).not.toContain("venue=");
    expect(searchUrl).not.toContain("max_price=");
  });

  it("enforces StrictInt tickets in bookingsApi.bookEvent and calls booking endpoints", async () => {
    await expect(bookingsApi.bookEvent(5, 1.5)).rejects.toThrow();
    await expect(bookingsApi.bookEvent(5, "2")).rejects.toThrow();
    expect(fetchMock).not.toHaveBeenCalled();

    fetchMock.mockResolvedValue({
      ok: true,
      status: 201,
      json: async () => ({ id: 9, event_id: 5, tickets: 2, status: "Confirmed" }),
    });

    await bookingsApi.bookEvent(5, 2);
    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      "/api/events/5/book",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ tickets: 2 }),
      })
    );

    await bookingsApi.getMyBookings();
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      "/api/bookings/me",
      expect.any(Object)
    );

    await bookingsApi.cancelBooking(9);
    expect(fetchMock).toHaveBeenNthCalledWith(
      3,
      "/api/bookings/9/cancel",
      expect.objectContaining({ method: "POST" })
    );
  });

  it("configures Vite dev proxy for /api to http://127.0.0.1:8000", () => {
    expect(viteConfig.server?.proxy?.["/api"]).toEqual({
      target: "http://127.0.0.1:8000",
      changeOrigin: true,
    });
  });

  it("omits Authorization on auth endpoints, omits Content-Type on bodyless requests, and handles 204 and non-JSON errors", async () => {
    localStorage.setItem(TOKEN_STORAGE_KEY, "stale-token");
    fetchMock
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => ({ access_token: "fresh", token_type: "bearer" }),
      })
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => [],
      })
      .mockResolvedValueOnce({
        ok: true,
        status: 204,
      })
      .mockResolvedValueOnce({
        ok: false,
        status: 500,
        json: async () => {
          throw new SyntaxError("Unexpected token <");
        },
      });

    await authApi.login({ email: "jane@example.com", password: "Password123!" });
    const [, loginInit] = fetchMock.mock.calls[0];
    expect(loginInit.headers.Authorization).toBeUndefined();
    expect(loginInit.headers.Accept).toBe("application/json");
    expect(loginInit.headers["Content-Type"]).toBe("application/json");

    await eventsApi.search({ name: "   ", venue: "" });
    const [searchUrl, searchInit] = fetchMock.mock.calls[1];
    expect(searchUrl).toBe("/api/events/search");
    expect(searchInit.headers["Content-Type"]).toBeUndefined();

    const noContent = await apiRequest("/api/events/99", { method: "DELETE" });
    expect(noContent).toBeNull();

    await expect(apiRequest("/api/events")).rejects.toMatchObject({
      name: "ApiError",
      status: 500,
      message: "Request failed with status 500",
    });
  });

  it("clears stored token and dispatches unauthorized event on 401 for authenticated requests, but not on login", async () => {
    const unauthorizedListener = vi.fn();
    window.addEventListener("eventis:unauthorized", unauthorizedListener);

    try {
      fetchMock.mockResolvedValueOnce({
        ok: false,
        status: 401,
        json: async () => ({ detail: "Invalid email or password" }),
      });

      await expect(
        authApi.login({ email: "jane@example.com", password: "wrong" })
      ).rejects.toMatchObject({ status: 401 });
      expect(unauthorizedListener).not.toHaveBeenCalled();

      localStorage.setItem(TOKEN_STORAGE_KEY, "expired-server-token");
      fetchMock.mockResolvedValueOnce({
        ok: false,
        status: 401,
        json: async () => ({ detail: "Could not validate credentials" }),
      });

      await expect(bookingsApi.getMyBookings()).rejects.toMatchObject({ status: 401 });
      expect(localStorage.getItem(TOKEN_STORAGE_KEY)).toBeNull();
      expect(unauthorizedListener).toHaveBeenCalledTimes(1);
    } finally {
      window.removeEventListener("eventis:unauthorized", unauthorizedListener);
    }
  });

  it("does NOT clear stored token or dispatch unauthorized event on 403 Forbidden", async () => {
    const unauthorizedListener = vi.fn();
    window.addEventListener("eventis:unauthorized", unauthorizedListener);

    try {
      localStorage.setItem(TOKEN_STORAGE_KEY, "valid-user-token");
      fetchMock.mockResolvedValueOnce({
        ok: false,
        status: 403,
        json: async () => ({ detail: "Admin privileges required" }),
      });

      await expect(
        eventsApi.create({ name: "Unauthorized" })
      ).rejects.toMatchObject({
        status: 403,
        message: "Admin privileges required",
      });
      expect(localStorage.getItem(TOKEN_STORAGE_KEY)).toBe("valid-user-token");
      expect(unauthorizedListener).not.toHaveBeenCalled();
    } finally {
      window.removeEventListener("eventis:unauthorized", unauthorizedListener);
    }
  });
});
