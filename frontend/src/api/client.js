import { clearStoredToken, getStoredToken } from "../utils/jwt.js";

const SEARCH_PARAM_KEYS = [
  "name",
  "venue",
  "category",
  "start_date",
  "end_date",
  "min_price",
  "max_price",
];

export class ApiError extends Error {
  constructor(message, status = 500, data = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}

function extractErrorMessage(data, status) {
  if (data && typeof data === "object") {
    if (typeof data.detail === "string" && data.detail.trim()) {
      return data.detail;
    }
    if (Array.isArray(data.detail) && data.detail.length > 0) {
      const messages = data.detail
        .map((item) => (typeof item?.msg === "string" ? item.msg : null))
        .filter(Boolean);
      if (messages.length > 0) {
        return messages.join("; ");
      }
    }
  }
  return `Request failed with status ${status}`;
}

export async function apiRequest(path, options = {}) {
  const { method = "GET", body, headers = {}, token } = options;
  const authToken = token !== undefined ? token : getStoredToken();

  const requestHeaders = {
    Accept: "application/json",
    ...headers,
  };

  if (body !== undefined) {
    requestHeaders["Content-Type"] = "application/json";
  }

  if (authToken) {
    requestHeaders.Authorization = `Bearer ${authToken}`;
  }

  const fetchOptions = {
    method,
    headers: requestHeaders,
  };

  if (body !== undefined) {
    fetchOptions.body = typeof body === "string" ? body : JSON.stringify(body);
  }

  const response = await fetch(path, fetchOptions);

  if (response.status === 204) {
    return null;
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    if (
      response.status === 401 &&
      Boolean(authToken) &&
      !path.startsWith("/api/auth/")
    ) {
      clearStoredToken();
      if (typeof window !== "undefined") {
        window.dispatchEvent(new CustomEvent("eventis:unauthorized"));
      }
    }
    throw new ApiError(extractErrorMessage(data, response.status), response.status, data);
  }

  return data;
}

export const authApi = {
  register: ({ name, email, password }) =>
    apiRequest("/api/auth/register", {
      method: "POST",
      body: { name, email, password },
      token: null,
    }),

  login: ({ email, password }) =>
    apiRequest("/api/auth/login", {
      method: "POST",
      body: { email, password },
      token: null,
    }),
};

function assertPositiveInteger(value, label) {
  if (typeof value !== "number" || !Number.isInteger(value) || value < 1) {
    throw new ApiError(`${label} must be a positive whole number`, 422);
  }
}

export const eventsApi = {
  listUpcoming: () => apiRequest("/api/events"),

  search: (filters = {}) => {
    const params = new URLSearchParams();
    for (const key of SEARCH_PARAM_KEYS) {
      const raw = filters[key];
      if (raw !== undefined && raw !== null) {
        const cleaned = String(raw).trim();
        if (cleaned) {
          params.set(key, cleaned);
        }
      }
    }
    const query = params.toString();
    return apiRequest(query ? `/api/events/search?${query}` : "/api/events/search");
  },

  create: (eventData) =>
    apiRequest("/api/events", {
      method: "POST",
      body: eventData,
    }),

  update: (eventId, eventData) =>
    apiRequest(`/api/events/${eventId}`, {
      method: "PUT",
      body: eventData,
    }),

  remove: (eventId) =>
    apiRequest(`/api/events/${eventId}`, {
      method: "DELETE",
    }),

  addSeats: async (eventId, seats) => {
    assertPositiveInteger(seats, "Seats");
    return apiRequest(`/api/events/${eventId}/add-seats`, {
      method: "POST",
      body: { seats },
    });
  },
};

export const bookingsApi = {
  bookEvent: async (eventId, tickets) => {
    assertPositiveInteger(tickets, "Tickets");
    return apiRequest(`/api/events/${eventId}/book`, {
      method: "POST",
      body: { tickets },
    });
  },

  getMyBookings: () => apiRequest("/api/bookings/me"),

  cancelBooking: (bookingId) =>
    apiRequest(`/api/bookings/${bookingId}/cancel`, {
      method: "POST",
    }),
};
