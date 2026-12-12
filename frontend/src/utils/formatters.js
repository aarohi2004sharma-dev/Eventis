export const CURRENCY_SYMBOL = "₹";
export const CURRENCY_CODE = "INR";

const INR_WHOLE_FORMATTER = new Intl.NumberFormat("en-IN");

function toCents(value) {
  if (typeof value === "number") {
    if (!Number.isFinite(value) || value < 0) {
      return null;
    }
    return Math.round(value * 100);
  }

  if (typeof value === "string") {
    const trimmed = value.trim();
    const match = /^(\d+)(?:\.(\d+))?$/.exec(trimmed);
    if (!match) {
      return null;
    }
    const whole = Number(match[1]);
    const fracRaw = match[2] ?? "";
    const padded = (fracRaw + "000").slice(0, 3);
    const twoDigits = Number(padded.slice(0, 2));
    const roundUp = Number(padded[2]) >= 5 ? 1 : 0;
    return whole * 100 + twoDigits + roundUp;
  }

  return null;
}

function formatCents(cents) {
  const whole = Math.floor(cents / 100);
  const remainder = cents % 100;
  const formattedWhole = INR_WHOLE_FORMATTER.format(whole);
  if (remainder === 0) {
    return `${CURRENCY_SYMBOL}${formattedWhole}`;
  }
  return `${CURRENCY_SYMBOL}${formattedWhole}.${String(remainder).padStart(2, "0")}`;
}

export function formatPrice(value) {
  const cents = toCents(value);
  if (cents === null) {
    return `${CURRENCY_SYMBOL}0`;
  }
  return formatCents(cents);
}

export function calculateTotalPrice(unitPrice, tickets) {
  const cents = toCents(unitPrice);
  const qty = parseTicketQuantity(tickets);
  if (cents === null || qty === null) {
    return `${CURRENCY_SYMBOL}0`;
  }
  return formatCents(cents * qty);
}

export function parseTicketQuantity(value) {
  if (typeof value === "boolean" || value === null || value === undefined) {
    return null;
  }

  if (typeof value === "number") {
    return Number.isInteger(value) && value >= 1 ? value : null;
  }

  if (typeof value === "string") {
    const trimmed = value.trim();
    if (!/^[1-9]\d*$/.test(trimmed)) {
      return null;
    }
    const parsed = Number(trimmed);
    return Number.isSafeInteger(parsed) && parsed >= 1 ? parsed : null;
  }

  return null;
}

export function isEventInPast(eventDate, now = new Date()) {
  if (!eventDate) {
    return true;
  }
  const eventTime = new Date(eventDate).getTime();
  if (Number.isNaN(eventTime)) {
    return true;
  }
  return eventTime <= now.getTime();
}

export function formatEventDate(value) {
  if (!value) {
    return "Date TBD";
  }
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return String(value);
  }
  return new Intl.DateTimeFormat("en-US", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(parsed);
}
