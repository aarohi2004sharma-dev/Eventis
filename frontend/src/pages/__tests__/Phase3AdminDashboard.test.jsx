import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import App from "../../App.jsx";
import { AuthProvider } from "../../context/AuthContext.jsx";
import AdminDashboardPage from "../AdminDashboardPage.jsx";
import { ApiError, eventsApi } from "../../api/client.js";
import { TOKEN_STORAGE_KEY } from "../../utils/jwt.js";

function makeJwt(payload) {
  const encode = (obj) =>
    btoa(JSON.stringify(obj))
      .replace(/\+/g, "-")
      .replace(/\//g, "_")
      .replace(/=+$/, "");
  return `${encode({ alg: "HS256", typ: "JWT" })}.${encode(payload)}.sig`;
}

function setAdminToken() {
  const futureExp = Math.floor(Date.now() / 1000) + 3600;
  localStorage.setItem(
    TOKEN_STORAGE_KEY,
    makeJwt({ sub: "admin@gmail.com", role: "Admin", exp: futureExp })
  );
}

const bookedEvent = {
  id: 10,
  event_code: "EVT-301",
  name: "Tech Summit Live",
  venue: "Convention Center",
  category: "Conference",
  event_date: "2099-11-20T15:00:00Z",
  ticket_price: "120.00",
  total_seats: 100,
  available_seats: 70, // 30 confirmed booked seats
  created_at: "2026-01-10T00:00:00Z",
};

describe("Step 3: Admin Dashboard & Event Management", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("defaults available_seats to total_seats during creation when left blank and rejects invalid price/seats", async () => {
    setAdminToken();
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValueOnce([]);
    const createSpy = vi.spyOn(eventsApi, "create").mockResolvedValueOnce({
      id: 25,
      event_code: "EVT-400",
      name: "Acoustic Evening",
      venue: "Town Hall",
      category: "Music",
      event_date: "2099-09-12T18:30:00.000Z",
      ticket_price: "45.00",
      total_seats: 60,
      available_seats: 60,
      created_at: "2026-12-12T10:00:00Z",
    });

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/admin"]}>
        <AuthProvider>
          <AdminDashboardPage />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText(/no upcoming events found/i)).toBeInTheDocument();

    await user.type(screen.getByLabelText(/event code/i), "EVT-400");
    await user.type(screen.getByLabelText(/category/i), "Music");
    await user.type(screen.getByLabelText(/event name/i), "Acoustic Evening");
    await user.type(screen.getByLabelText(/venue/i), "Town Hall");
    await user.type(screen.getByLabelText(/event date/i), "2099-09-12T18:30");
    await user.type(screen.getByLabelText(/ticket price/i), "-5");
    await user.type(screen.getByLabelText(/total seats/i), "60");
    await user.click(screen.getByRole("button", { name: /create event/i }));

    expect(
      await screen.findByText(/valid non-negative ticket price/i)
    ).toBeInTheDocument();
    expect(createSpy).not.toHaveBeenCalled();

    await user.clear(screen.getByLabelText(/ticket price/i));
    await user.type(screen.getByLabelText(/ticket price/i), "45.00");
    // Leave Available Seats blank — should default to Total Seats (60)
    await user.click(screen.getByRole("button", { name: /create event/i }));

    await waitFor(() => {
      expect(createSpy).toHaveBeenCalledWith(
        expect.objectContaining({
          event_code: "EVT-400",
          total_seats: 60,
          available_seats: 60,
        })
      );
    });
    expect(await screen.findByText("Acoustic Evening")).toBeInTheDocument();
  });

  it("shows booked seat count on edit, prevents seat updates inconsistent with confirmed bookings, and handles edit 409 errors", async () => {
    setAdminToken();
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValue([bookedEvent]);
    const updateSpy = vi
      .spyOn(eventsApi, "update")
      .mockRejectedValueOnce(
        new ApiError("An event with this event code already exists", 409)
      )
      .mockResolvedValueOnce({
        ...bookedEvent,
        total_seats: 120,
        available_seats: 90,
      });

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/admin"]}>
        <AuthProvider>
          <AdminDashboardPage />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Tech Summit Live")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /^edit$/i }));

    // Displays booked seat context (100 - 70 = 30 booked)
    expect(screen.getByText(/booked seats:\s*30/i)).toBeInTheDocument();

    // Try reducing total_seats to 80 while keeping available_seats at 70 (70 + 30 > 80)
    const totalInput = screen.getByLabelText(/total seats/i);
    await user.clear(totalInput);
    await user.type(totalInput, "80");
    await user.click(screen.getByRole("button", { name: /save changes/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /booked seats \(30\) cannot exceed total seats/i
    );
    expect(updateSpy).not.toHaveBeenCalled();

    // Valid capacity update (120 total, 90 available -> 30 booked preserved), first hitting 409 code conflict
    await user.clear(totalInput);
    await user.type(totalInput, "120");
    const availInput = screen.getByLabelText(/available seats/i);
    await user.clear(availInput);
    await user.type(availInput, "90");
    await user.click(screen.getByRole("button", { name: /save changes/i }));

    expect(
      await screen.findByText(/an event with this event code already exists/i)
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /save changes/i }));
    await waitFor(() => {
      expect(updateSpy).toHaveBeenCalledTimes(2);
    });
    expect(await screen.findByText(/90\s*\/\s*120 seats/i)).toBeInTheDocument();
  });

  it("refreshes dashboard cleanly after deletion and removes stale cards on 404 delete", async () => {
    setAdminToken();
    const listSpy = vi
      .spyOn(eventsApi, "listUpcoming")
      .mockResolvedValueOnce([bookedEvent])
      .mockResolvedValueOnce([]);
    const removeSpy = vi
      .spyOn(eventsApi, "remove")
      .mockRejectedValueOnce(new ApiError("Event not found", 404));

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/admin"]}>
        <AuthProvider>
          <AdminDashboardPage />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Tech Summit Live")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /^delete$/i }));
    await user.click(screen.getByRole("button", { name: /confirm delete/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/event not found/i);
    await waitFor(() => {
      expect(listSpy).toHaveBeenCalledTimes(2);
    });
    expect(screen.queryByText("Tech Summit Live")).not.toBeInTheDocument();
    expect(removeSpy).toHaveBeenCalledWith(10);
  });

  it("validates Add Seats rejects empty, zero, negative, and decimal quantities while preserving booked seats", async () => {
    setAdminToken();
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValueOnce([bookedEvent]);
    const addSeatsSpy = vi.spyOn(eventsApi, "addSeats").mockResolvedValueOnce({
      ...bookedEvent,
      total_seats: 125,
      available_seats: 95, // 30 booked preserved
    });

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/admin"]}>
        <AuthProvider>
          <AdminDashboardPage />
        </AuthProvider>
      </MemoryRouter>
    );

    const card = (await screen.findByText("Tech Summit Live")).closest("article");
    const seatsInput = within(card).getByLabelText(/seats to add/i);

    for (const badSeats of ["", "0", "-4", "2.5"]) {
      await user.clear(seatsInput);
      if (badSeats) {
        await user.type(seatsInput, badSeats);
      }
      await user.click(within(card).getByRole("button", { name: /add seats/i }));
      expect(await screen.findByRole("alert")).toHaveTextContent(
        /positive whole number of seats/i
      );
      expect(addSeatsSpy).not.toHaveBeenCalled();
    }

    await user.clear(seatsInput);
    await user.type(seatsInput, "25");
    await user.click(within(card).getByRole("button", { name: /add seats/i }));

    await waitFor(() => {
      expect(addSeatsSpy).toHaveBeenCalledWith(10, 25);
    });
    expect(await within(card).findByText(/95\s*\/\s*125 seats/i)).toBeInTheDocument();
  });

  it("navigates from Admin Dashboard View Details to Admin EventDetails view with Back to Admin Dashboard link", async () => {
    setAdminToken();
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValue([bookedEvent]);

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/admin"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Tech Summit Live")).toBeInTheDocument();
    await user.click(screen.getByRole("link", { name: /view details/i }));

    expect(
      await screen.findByRole("heading", { name: "Tech Summit Live" })
    ).toBeInTheDocument();
    expect(screen.getByText(/administrator view/i)).toBeInTheDocument();
    expect(screen.getByText(/70 of 100 seats available/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /book tickets/i })).not.toBeInTheDocument();

    const backLink = screen.getByRole("link", { name: /back to admin dashboard/i });
    expect(backLink).toHaveAttribute("href", "/admin");

    await user.click(backLink);
    expect(
      await screen.findByRole("heading", { name: /admin dashboard/i })
    ).toBeInTheDocument();
  });
});
