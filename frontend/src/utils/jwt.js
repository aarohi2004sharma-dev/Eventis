export const TOKEN_STORAGE_KEY = "eventis_access_token";

const ALLOWED_ROLES = new Set(["User", "Admin"]);

function decodeBase64Url(segment) {
  const normalized = segment.replace(/-/g, "+").replace(/_/g, "/");
  const padding = normalized.length % 4;
  const padded = padding === 0 ? normalized : normalized + "=".repeat(4 - padding);
  const binary = atob(padded);
  const bytes = Uint8Array.from(binary, (char) => char.charCodeAt(0));
  return new TextDecoder().decode(bytes);
}

export function decodeJwtPayload(token) {
  if (typeof token !== "string" || !token.trim()) {
    return null;
  }

  const parts = token.split(".");
  if (parts.length !== 3 || !parts[1]) {
    return null;
  }

  try {
    const json = decodeBase64Url(parts[1]);
    const payload = JSON.parse(json);
    if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
      return null;
    }
    return payload;
  } catch {
    return null;
  }
}

export function isTokenExpired(token, nowSeconds = Date.now() / 1000) {
  const payload = decodeJwtPayload(token);
  if (!payload || typeof payload.exp !== "number" || !Number.isFinite(payload.exp)) {
    return true;
  }
  return payload.exp <= nowSeconds;
}

export function getAuthUserFromToken(token, nowSeconds = Date.now() / 1000) {
  const payload = decodeJwtPayload(token);
  if (!payload) {
    return null;
  }

  const { sub, role, exp } = payload;
  if (typeof sub !== "string" || !sub.trim()) {
    return null;
  }
  if (typeof role !== "string" || !ALLOWED_ROLES.has(role)) {
    return null;
  }
  if (typeof exp !== "number" || !Number.isFinite(exp) || exp <= nowSeconds) {
    return null;
  }

  return {
    email: sub.trim(),
    role,
    exp,
  };
}

export function getStoredToken() {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token) {
  try {
    if (typeof token === "string" && token) {
      localStorage.setItem(TOKEN_STORAGE_KEY, token);
    }
  } catch {
    // Ignore storage errors in restricted environments
  }
}

export function clearStoredToken() {
  try {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    // Ignore storage errors in restricted environments
  }
}
