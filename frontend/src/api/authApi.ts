import { apiClient } from "./client";

export interface UserProfile {
  uuid: string;
  id?: string;
  email: string;
  first_name?: string | null;
  last_name?: string | null;
  is_active?: boolean;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user?: UserProfile;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface RegisterPayload {
  email: string;
  password: string;
  first_name?: string;
  last_name?: string;
}

export const authApi = {
  /**
   * Log in with email and password via backend /login endpoint.
   */
  async login(payload: LoginPayload): Promise<AuthResponse> {
    const data = await apiClient<AuthResponse>("/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    if (data.access_token) {
      localStorage.setItem("accessToken", data.access_token);
      window.dispatchEvent(new Event("shopmate_auth_change"));
    }
    return data;
  },

  /**
   * Register a new user account via backend /register endpoint.
   */
  async register(payload: RegisterPayload): Promise<UserProfile> {
    return apiClient<UserProfile>("/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  /**
   * Authenticate with Google ID Token credential via backend /auth/google endpoint.
   */
  async googleLogin(credential: string): Promise<AuthResponse> {
    const data = await apiClient<AuthResponse>("/auth/google", {
      method: "POST",
      body: JSON.stringify({ credential }),
    });
    if (data.access_token) {
      localStorage.setItem("accessToken", data.access_token);
      window.dispatchEvent(new Event("shopmate_auth_change"));
    }
    return data;
  },

  /**
   * Fetch currently authenticated user profile from backend /me.
   */
  async getCurrentUser(): Promise<UserProfile | null> {
    const token = localStorage.getItem("accessToken");
    if (!token) return null;
    try {
      return await apiClient<UserProfile>("/me");
    } catch {
      localStorage.removeItem("accessToken");
      return null;
    }
  },

  /**
   * Log out user locally.
   */
  logout(): void {
    localStorage.removeItem("accessToken");
    window.dispatchEvent(new Event("shopmate_auth_change"));
    window.dispatchEvent(new Event("shopmate_auth_logout"));
  },

  /**
   * Check if token exists locally.
   */
  isAuthenticated(): boolean {
    return Boolean(localStorage.getItem("accessToken"));
  },
};
