import { createContext, useCallback, useContext, useState } from "react";
import api from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(
    () => localStorage.getItem("clover_token")
  );

  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(Boolean(token));

  async function login(email, password) {
    const formData = new URLSearchParams();

    formData.append("username", email);
    formData.append("password", password);

    const response = await api.post(
      "/auth/login",
      formData,
      {
        headers: {
          "Content-Type": "application/x-www-form-urlencoded",
        },
      }
    );

    const accessToken = response.data.access_token;

    localStorage.setItem("clover_token", accessToken);
    setToken(accessToken);

    const profile = await api.get("/auth/me");
    setUser(profile.data);

    return profile.data;
  }

  async function logout() {
    localStorage.removeItem("clover_token");
    setToken(null);
    setUser(null);
  }

  const loadUser = useCallback(async () => {
    if (!token) {
      setLoading(false);
      return;
    }

    try {
      const response = await api.get("/auth/me");
      setUser(response.data);
    } catch {
      localStorage.removeItem("clover_token");
      setToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, [token]);

  return (
    <AuthContext.Provider
      value={{ token, user, loading, login, logout, loadUser }}
    >
      {children}
    </AuthContext.Provider>
  );
}

// oxlint-disable-next-line react/only-export-components
export function useAuth() {
  return useContext(AuthContext);
}
