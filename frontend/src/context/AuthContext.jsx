import { createContext, useContext, useEffect, useState } from "react";
import authService from "../services/authService.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [sessionError, setSessionError] = useState("");
  const [logoutError, setLogoutError] = useState("");

  useEffect(() => {
    let active = true;
    if (!authService.getToken()) {
      setLoading(false);
      return () => {
        active = false;
      };
    }

    authService
      .profile()
      .then((profile) => {
        if (active) setUser(profile);
      }).catch((error) => {
        if (error.response?.status === 401) {
          authService.clearToken();
        } else if (active) {
          setSessionError(
            "We couldn't verify your saved sign-in. Check your connection and try again.",
          );
        }
        if (active) setUser(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  async function login(credentials) {
    const result = await authService.login(credentials);
    authService.saveToken(result.token);
    setUser(result.user);
    setSessionError("");
    setLogoutError("");
    return result.user;
  }

  async function register(details) {
    return authService.register(details);
  }

  async function logout() {
    setLogoutError("");
    try {
      if (authService.getToken()) await authService.logout();
    } catch (error) {
      setLogoutError(
        "You were signed out on this device, but the server could not confirm token revocation.",
      );
      throw error;
    } finally {
      authService.clearToken();
      setUser(null);
    }
  }

  return (
    <AuthContext.Provider
      value={{ user, loading, login, register, logout, sessionError, logoutError }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }
  return context;
}
