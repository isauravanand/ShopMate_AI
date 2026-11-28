import React, { createContext, useContext, useState, useEffect, ReactNode } from "react";
import { authApi, UserProfile, LoginPayload, RegisterPayload } from "../api/authApi";

interface AuthContextType {
  user: UserProfile | null;
  isAuthenticated: boolean;
  loading: boolean;
  login: (credentials: LoginPayload) => Promise<void>;
  register: (payload: RegisterPayload) => Promise<void>;
  googleLogin: (credential: string) => Promise<void>;
  logout: () => void;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType>({
  user: null,
  isAuthenticated: false,
  loading: true,
  login: async () => {},
  register: async () => {},
  googleLogin: async () => {},
  logout: () => {},
  refreshUser: async () => {},
});

export const AuthProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const refreshUser = async () => {
    if (!authApi.isAuthenticated()) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const profile = await authApi.getCurrentUser();
      setUser(profile);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refreshUser();

    const handleAuthChange = () => {
      refreshUser();
    };

    const handleLogout = () => {
      setUser(null);
    };

    window.addEventListener("shopmate_auth_change", handleAuthChange);
    window.addEventListener("shopmate_auth_logout", handleLogout);

    return () => {
      window.removeEventListener("shopmate_auth_change", handleAuthChange);
      window.removeEventListener("shopmate_auth_logout", handleLogout);
    };
  }, []);

  const login = async (credentials: LoginPayload) => {
    const res = await authApi.login(credentials);
    if (res.user) {
      setUser(res.user);
    } else {
      await refreshUser();
    }
  };

  const register = async (payload: RegisterPayload) => {
    await authApi.register(payload);
    // Automatically log in after registration
    await login({ email: payload.email, password: payload.password });
  };

  const googleLogin = async (credential: string) => {
    const res = await authApi.googleLogin(credential);
    if (res.user) {
      setUser(res.user);
    } else {
      await refreshUser();
    }
  };

  const logout = () => {
    authApi.logout();
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: Boolean(user),
        loading,
        login,
        register,
        googleLogin,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => useContext(AuthContext);
