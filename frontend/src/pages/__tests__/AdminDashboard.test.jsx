import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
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

const existingEvents = [
  {
    id: 1,
    event_code: "EVT-101",
    name: "Sunset Jazz Festival",
    venue: "Blue Note Arena",
    category: "Music",
    event_date: "2099-06-15T19:00:00Z",
    ticket_price: "49.99",
    total_seats: 100,
    available_seats: 24,
    created_at: "2026-01-01T00:00:00Z",
  },
];

function renderAdminDashboard() {
  const futureExp = Math.floor(Date.now() / 1000) + 3600;
  localStorage.setItem(
    TOKEN_STORAGE_KEY,
    makeJwt({ sub: "admin@eventis.test", role: "Admin", exp: futureExp })
  );

  return render(
    <MemoryRouter initialEntries={["/admin"]}>
      <AuthProvider>
        <AdminDashboardPage />
      </AuthProvider>
    </MemoryRouter>
  );
}

describe("AdminDashboardPage event and seat management", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("validates create event form and handles 409 duplicate event code", async () => {
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValueOnce(existingEvents);
    const createSpy = vi
      .spyOn(eventsApi, "create")
      .mockRejectedValueOnce(
        new ApiError("An event with this event code already exists", 409)
      )
      .mockResolvedValueOnce({
        id: 2,
        event_code: "EVT-202",
        name: "Spring Design Expo",
        venue: "Design Center",
        category: "Workshop",
        event_date: "2099-08-10T14:00:00Z",
        ticket_price: "35.00",
        total_seats: 80,
        available_seats: 80,
        created_at: "2026-12-12T10:00:00Z",
      });

    const user = userEvent.setup();
    renderAdminDashboard();

    expect(await screen.findByText("Sunset Jazz Festival")).toBeInTheDocument();

    // Missing required fields triggers client-side validation without API call
    await user.click(screen.getByRole("button", { name: /create event/i }));
    expect(createSpy).not.toHaveBeenCalled();

    await user.type(screen.getByLabelText(/event code/i), "EVT-101");
    await user.type(screen.getByLabelText(/event name/i), "Spring Design Expo");
    await user.type(screen.getByLabelText(/venue/i), "Design Center");
    await user.type(screen.getByLabelText(/category/i), "Workshop");
    await user.type(screen.getByLabelText(/event date/i), "2099-08-10T14:00");
    await user.type(screen.getByLabelText(/ticket price/i), "35.00");
    await user.type(screen.getByLabelText(/total seats/i), "80");
    await user.type(screen.getByLabelText(/available seats/i), "90");

    // Rejects available_seats > total_seats client-side
    await user.click(screen.getByRole("button", { name: /create event/i }));
    expect(
      await screen.findByText(/available seats cannot exceed total seats/i)
    ).toBeInTheDocument();
    expect(createSpy).not.toHaveBeenCalled();

    await user.clear(screen.getByLabelText(/available seats/i));
    await user.type(screen.getByLabelText(/available seats/i), "80");
    await user.click(screen.getByRole("button", { name: /create event/i }));

    expect(
      await screen.findByText(/an event with this event code already exists/i)
    ).toBeInTheDocument();

    await user.clear(screen.getByLabelText(/event code/i));
    await user.type(screen.getByLabelText(/event code/i), "EVT-202");
    await user.click(screen.getByRole("button", { name: /create event/i }));

    await waitFor(() => {
      expect(createSpy).toHaveBeenCalledTimes(2);
    });
    expect(await screen.findByText("Spring Design Expo")).toBeInTheDocument();
  });

  it("populates edit form with existing event data and saves updates", async () => {
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValueOnce(existingEvents);
    const updateSpy = vi.spyOn(eventsApi, "update").mockResolvedValueOnce({
      ...existingEvents[0],
      name: "Sunset Jazz Gala",
      ticket_price: "59.99",
    });

    const user = userEvent.setup();
    renderAdminDashboard();

    expect(await screen.findByText("Sunset Jazz Festival")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /^edit$/i }));

    const nameInput = screen.getByLabelText(/event name/i);
    expect(nameInput).toHaveValue("Sunset Jazz Festival");
    expect(screen.getByLabelText(/event code/i)).toHaveValue("EVT-101");

    await user.clear(nameInput);
    await user.type(nameInput, "Sunset Jazz Gala");
    await user.clear(screen.getByLabelText(/ticket price/i));
    await user.type(screen.getByLabelText(/ticket price/i), "59.99");

    await user.click(screen.getByRole("button", { name: /save changes|update event/i }));

    await waitFor(() => {
      expect(updateSpy).toHaveBeenCalledWith(
        1,
        expect.objectContaining({
          name: "Sunset Jazz Gala",
          ticket_price: "59.99",
        })
      );
    });
    expect(await screen.findByText("Sunset Jazz Gala")).toBeInTheDocument();
  });

  it("requires delete confirmation and surfaces 409 deletion conflicts", async () => {
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValueOnce(existingEvents);
    const removeSpy = vi
      .spyOn(eventsApi, "remove")
      .mockRejectedValueOnce(
        new ApiError("Cannot delete event with existing bookings", 409)
      )
      .mockResolvedValueOnce(null);

    const user = userEvent.setup();
    renderAdminDashboard();

    expect(await screen.findByText("Sunset Jazz Festival")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /^delete$/i }));
    expect(removeSpy).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: /confirm delete/i }));
    expect(
      await screen.findByText(/cannot delete event with existing bookings/i)
    ).toBeInTheDocument();
    expect(screen.getByText("Sunset Jazz Festival")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /^delete$/i }));
    await user.click(screen.getByRole("button", { name: /confirm delete/i }));

    await waitFor(() => {
      expect(removeSpy).toHaveBeenCalledTimes(2);
    });
    expect(screen.queryByText("Sunset Jazz Festival")).not.toBeInTheDocument();
  });

  it("adds seats with positive integer validation and updates availability", async () => {
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValueOnce(existingEvents);
    const addSeatsSpy = vi
      .spyOn(eventsApi, "addSeats")
      .mockResolvedValueOnce({
        ...existingEvents[0],
        total_seats: 120,
        available_seats: 44,
      });

    const user = userEvent.setup();
    renderAdminDashboard();

    const eventCard = (await screen.findByText("Sunset Jazz Festival")).closest(
      "article"
    );
    expect(eventCard).not.toBeNull();

    const seatsInput = within(eventCard).getByLabelText(/seats to add/i);
    await user.clear(seatsInput);
    await user.type(seatsInput, "1.5");
    await user.click(within(eventCard).getByRole("button", { name: /add seats/i }));

    expect(
      await screen.findByText(/positive whole number of seats/i)
    ).toBeInTheDocument();
    expect(addSeatsSpy).not.toHaveBeenCalled();

    await user.clear(seatsInput);
    await user.type(seatsInput, "20");
    await user.click(within(eventCard).getByRole("button", { name: /add seats/i }));

    await waitFor(() => {
      expect(addSeatsSpy).toHaveBeenCalledWith(1, 20);
    });
    expect(await within(eventCard).findByText(/44\s*\/\s*120 seats/i)).toBeInTheDocument();
  });

  it("surfaces API errors when seat addition fails", async () => {
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValueOnce(existingEvents);
    vi.spyOn(eventsApi, "addSeats").mockRejectedValueOnce(
      new ApiError("Admin privileges required", 403)
    );

    const user = userEvent.setup();
    renderAdminDashboard();

    const eventCard = (await screen.findByText("Sunset Jazz Festival")).closest(
      "article"
    );
    const seatsInput = within(eventCard).getByLabelText(/seats to add/i);
    await user.clear(seatsInput);
    await user.type(seatsInput, "10");
    await user.click(within(eventCard).getByRole("button", { name: /add seats/i }));

    expect(
      await screen.findByText(/admin privileges required/i)
    ).toBeInTheDocument();
  });
});
