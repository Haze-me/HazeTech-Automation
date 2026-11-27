import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, setSignedOutHandler } from "../lib/api";
import { useTheme } from "./ThemeContext";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const queryClient = useQueryClient();
  const { setTheme } = useTheme();
  const [state, setState] = useState({ status: "loading", user: null, error: null });

  const signedIn = useCallback((user) => {
    if (user.preferences?.theme) setTheme(user.preferences.theme);
    setState({ status: "in", user, error: null });
  }, [setTheme]);

  const signedOut = useCallback(() => {
    queryClient.clear(); // never leave one session's records in memory
    setState({ status: "out", user: null, error: null });
  }, [queryClient]);

  const check = useCallback(() => {
    api.get("/auth/me").then(signedIn).catch((error) => {
      if (error.status === 401) signedOut();
      else setState({ status: "error", user: null, error });
    });
  }, [signedIn, signedOut]);

  useEffect(() => {
    setSignedOutHandler(signedOut);
    check();
  }, [check, signedOut]);

  const value = {
    ...state,
    retry: () => {
      setState({ status: "loading", user: null, error: null });
      check();
    },
    login: async (email, password) => signedIn(await api.post("/auth/login", { email, password })),
    logout: async () => {
      try {
        await api.post("/auth/logout");
      } catch (error) {
        // An already expired session counts as signed out; anything else must be shown.
        if (error.status !== 401) throw error;
      }
      signedOut();
    },
    setUser: (user) => setState((s) => ({ ...s, user })),
  };
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
