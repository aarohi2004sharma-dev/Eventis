import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { authApi } from "../api/client.js";
import {
  clearStoredToken,
  getAuthUserFromToken,
  getStoredToken,
  setStoredToken,
} from "../utils/jwt.js";

export const AuthContext = createContext(null);

function readInitialAuthState() {
  const storedToken = getStoredToken();
  if (!storedToken) {
    return { token: null, user: null };
  }

  const parsedUser = getAuthUserFromToken(storedToken);
  if (!parsedUser) {
    clearStoredToken();
    return { token: null, user: null };
  }

  return { token: storedToken, user: parsedUser };
}

export function AuthProvider({ children }) {
  const [authState, setAuthState] = useState(() => readInitialAuthState());

  const logout = useCallback(() => {
    clearStoredToken();
    setAuthState({ token: null, user: null });
  }, []);

  const login = useCallback(async (credentials) => {
    const response = await authApi.login(credentials);
    const accessToken = response?.access_token;
    const parsedUser = getAuthUserFromToken(accessToken);

    if (!parsedUser) {
      clearStoredToken();
      throw new Error("Received an invalid or expired authentication token");
    }

    setStoredToken(accessToken);
    setAuthState({ token: accessToken, user: parsedUser });
    return parsedUser;
  }, []);

  const register = useCallback(async (userData) => {
    return authApi.register(userData);
  }, []);

  useEffect(() => {
    if (!authState.user?.exp) {
      return undefined;
    }

    const msUntilExpiry = authState.user.exp * 1000 - Date.now();
    if (msUntilExpiry <= 0) {
      logout();
      return undefined;
    }

    // Cap timeout delay to 24h to avoid 32-bit signed int overflow in setTimeout
    const delay = Math.min(msUntilExpiry, 24 * 60 * 60 * 1000);
    const timer = window.setTimeout(() => {
      const current = getAuthUserFromToken(authState.token);
      if (!current) {
        logout();
      }
    }, delay);

    return () => window.clearTimeout(timer);
  }, [authState.token, authState.user, logout]);

  useEffect(() => {
    function handleUnauthorized() {
      logout();
    }

    window.addEventListener("eventis:unauthorized", handleUnauthorized);
    return () => {
      window.removeEventListener("eventis:unauthorized", handleUnauthorized);
    };
  }, [logout]);

  const value = useMemo(
    () => ({
      token: authState.token,
      user: authState.user,
      isAuthenticated: Boolean(authState.user),
      login,
      register,
      logout,
    }),
    [authState.token, authState.user, login, register, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
