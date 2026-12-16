import { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  fetchCsrfCookie,
  getAuthConfig,
  getMe,
  loginUser,
  logoutUser,
  registerUser,
  setUnauthorizedHandler,
} from "../api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [allowRegistration, setAllowRegistration] = useState(true);
  const [sessionMessage, setSessionMessage] = useState("");

  useEffect(() => {
    setUnauthorizedHandler(() => {
      setUser(null);
      setSessionMessage("Your session expired. Please log in again.");
    });
    return () => setUnauthorizedHandler(null);
  }, []);

  useEffect(() => {
    let active = true;
    async function initAuth() {
      try {
        await fetchCsrfCookie();
        const cfg = await getAuthConfig();
        if (active) {
          setAllowRegistration(Boolean(cfg.allow_registration));
        }
        const me = await getMe();
        if (active) {
          setUser(me.user);
        }
      } catch {
        if (active) {
          setUser(null);
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }
    initAuth();
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (credentials) => {
    const res = await loginUser(credentials);
    setUser(res.user);
    setSessionMessage("");
    return res.user;
  }, []);

  const register = useCallback(async (payload) => {
    const res = await registerUser(payload);
    setUser(res.user);
    setSessionMessage("");
    return res.user;
  }, []);

  const logout = useCallback(async () => {
    try {
      await logoutUser();
    } finally {
      setUser(null);
    }
  }, []);

  const clearSessionMessage = useCallback(() => {
    setSessionMessage("");
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        allowRegistration,
        sessionMessage,
        login,
        register,
        logout,
        clearSessionMessage,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return ctx;
}
