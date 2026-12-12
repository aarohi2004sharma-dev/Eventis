import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, eventsApi } from "../client.js";
import { TOKEN_STORAGE_KEY } from "../../utils/jwt.js";

describe("Admin events API contracts", () => {
  const fetchMock = vi.fn();

  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem(TOKEN_STORAGE_KEY, "admin-jwt-token");
    fetchMock.mockReset();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("creates an event via POST /api/events with Bearer JWT", async () => {
    const payload = {
      event_code: "EVT-900",
      name: "Autumn Tech Forum",
      venue: "Metro Hall",
      category: "Conference",
      event_date: "2099-10-12T18:00:00Z",
      ticket_price: "75.00",
      total_seats: 120,
      available_seats: 120,
    };

    fetchMock.mockResolvedValueOnce({
      ok: true,
      status: 201,
      json: async () => ({ id: 42, ...payload }),
    });

    const created = await eventsApi.create(payload);
    expect(created.id).toBe(42);
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/events",
      expect.objectContaining({
        method: "POST",
        headers: expect.objectContaining({
          Authorization: "Bearer admin-jwt-token",
          "Content-Type": "application/json",
        }),
        body: JSON.stringify(payload),
      })
    );
  });

  it("updates an event via PUT /api/events/{event_id} with Bearer JWT", async () => {
    const updates = {
      name: "Autumn Tech Forum (Updated)",
      ticket_price: "85.00",
      total_seats: 150,
    };

    fetchMock.mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => ({ id: 42, ...updates }),
    });

    const updated = await eventsApi.update(42, updates);
    expect(updated.name).toBe("Autumn Tech Forum (Updated)");
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/events/42",
      expect.objectContaining({
        method: "PUT",
        headers: expect.objectContaining({
          Authorization: "Bearer admin-jwt-token",
        }),
        body: JSON.stringify(updates),
      })
    );
  });

  it("deletes an event via DELETE /api/events/{event_id} and handles 204", async () => {
    fetchMock.mockResolvedValueOnce({
      ok: true,
      status: 204,
    });

    const result = await eventsApi.remove(42);
    expect(result).toBeNull();
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/events/42",
      expect.objectContaining({
        method: "DELETE",
        headers: expect.objectContaining({
          Authorization: "Bearer admin-jwt-token",
        }),
      })
    );
  });

  it("enforces StrictInt positive seats on POST /api/events/{event_id}/add-seats", async () => {
    await expect(eventsApi.addSeats(42, 0)).rejects.toBeInstanceOf(ApiError);
    await expect(eventsApi.addSeats(42, -5)).rejects.toThrow();
    await expect(eventsApi.addSeats(42, 1.5)).rejects.toThrow();
    await expect(eventsApi.addSeats(42, "10")).rejects.toThrow();
    expect(fetchMock).not.toHaveBeenCalled();

    fetchMock.mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => ({ id: 42, total_seats: 145, available_seats: 145 }),
    });

    const updated = await eventsApi.addSeats(42, 25);
    expect(updated.total_seats).toBe(145);
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/events/42/add-seats",
      expect.objectContaining({
        method: "POST",
        headers: expect.objectContaining({
          Authorization: "Bearer admin-jwt-token",
        }),
        body: JSON.stringify({ seats: 25 }),
      })
    );
  });
});
