import { beforeEach, describe, expect, it } from "vitest";
import {
  clearStoredToken,
  decodeJwtPayload,
  getAuthUserFromToken,
  getStoredToken,
  isTokenExpired,
  setStoredToken,
  TOKEN_STORAGE_KEY,
} from "../jwt.js";
import {
  calculateTotalPrice,
  formatPrice,
  isEventInPast,
  parseTicketQuantity,
} from "../formatters.js";

function makeJwt(payload) {
  const encode = (obj) =>
    btoa(JSON.stringify(obj))
      .replace(/\+/g, "-")
      .replace(/\//g, "_")
      .replace(/=+$/, "");
  return `${encode({ alg: "HS256", typ: "JWT" })}.${encode(payload)}.signature`;
}

describe("JWT utilities", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it("decodes a valid base64url JWT payload", () => {
    const token = makeJwt({ sub: "alice@example.com", role: "User", exp: 4102444800 });
    expect(decodeJwtPayload(token)).toEqual({
      sub: "alice@example.com",
      role: "User",
      exp: 4102444800,
    });
  });

  it("returns null for malformed JWT strings", () => {
    expect(decodeJwtPayload("")).toBeNull();
    expect(decodeJwtPayload("not-a-jwt")).toBeNull();
    expect(decodeJwtPayload("a.!!!.c")).toBeNull();
  });

  it("detects expired vs unexpired tokens accurately", () => {
    const expired = makeJwt({ sub: "a@b.com", role: "User", exp: 1000 });
    const active = makeJwt({ sub: "a@b.com", role: "User", exp: 2000 });

    expect(isTokenExpired(expired, 1500)).toBe(true);
    expect(isTokenExpired(active, 1500)).toBe(false);
    expect(isTokenExpired("invalid", 1500)).toBe(true);
  });

  it("extracts authenticated user only from valid non-expired token", () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    const validToken = makeJwt({
      sub: "user@eventis.test",
      role: "User",
      exp: futureExp,
    });
    const expiredToken = makeJwt({
      sub: "user@eventis.test",
      role: "User",
      exp: 100,
    });

    expect(getAuthUserFromToken(validToken)).toEqual({
      email: "user@eventis.test",
      role: "User",
      exp: futureExp,
    });
    expect(getAuthUserFromToken(expiredToken)).toBeNull();
  });

  it("stores, reads, and clears the JWT token in localStorage", () => {
    setStoredToken("abc.def.ghi");
    expect(localStorage.getItem(TOKEN_STORAGE_KEY)).toBe("abc.def.ghi");
    expect(getStoredToken()).toBe("abc.def.ghi");

    clearStoredToken();
    expect(getStoredToken()).toBeNull();
  });
});

describe("Formatters and domain validation helpers", () => {
  it("formats Decimal string and numeric ticket prices in INR with en-IN grouping", () => {
    expect(formatPrice("49.99")).toBe("₹49.99");
    expect(formatPrice("0.00")).toBe("₹0");
    expect(formatPrice(100)).toBe("₹100");
    expect(formatPrice(1200)).toBe("₹1,200");
    expect(formatPrice(12500)).toBe("₹12,500");
    expect(formatPrice(125000)).toBe("₹1,25,000");
    expect(formatPrice("1250.5")).toBe("₹1,250.50");
    expect(calculateTotalPrice("19.99", 3)).toBe("₹59.97");
    expect(calculateTotalPrice("1250.00", 10)).toBe("₹12,500");
  });

  it("enforces StrictInt ticket quantities (>= 1 integer only)", () => {
    expect(parseTicketQuantity(1)).toBe(1);
    expect(parseTicketQuantity("3")).toBe(3);

    expect(parseTicketQuantity(0)).toBeNull();
    expect(parseTicketQuantity(-2)).toBeNull();
    expect(parseTicketQuantity(1.5)).toBeNull();
    expect(parseTicketQuantity("2.5")).toBeNull();
    expect(parseTicketQuantity("abc")).toBeNull();
    expect(parseTicketQuantity("")).toBeNull();
    expect(parseTicketQuantity(true)).toBeNull();
  });

  it("identifies past or started events at or before now", () => {
    const now = new Date("2026-06-01T12:00:00Z");
    expect(isEventInPast("2026-06-01T11:59:59Z", now)).toBe(true);
    expect(isEventInPast("2026-06-01T12:00:00Z", now)).toBe(true);
    expect(isEventInPast("2026-06-01T12:00:01Z", now)).toBe(false);
  });
});
