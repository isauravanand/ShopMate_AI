import { BACKEND_URL } from "../constants";

export interface ApiErrorResponse {
  detail?: string | Array<{ msg: string; loc?: string[] }>;
  message?: string;
}

export class ApiError extends Error {
  status: number;
  data?: any;

  constructor(status: number, message: string, data?: any) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}

/**
 * Centralized fetch client for all ShopMate backend API communications.
 * Automatically attaches Bearer JWT token when available and handles token expiry.
 */
export async function apiClient<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const token = localStorage.getItem("accessToken");
  const headers = new Headers(options.headers || {});

  // Set default Content-Type if not body of type FormData or URLSearchParams
  if (!headers.has("Content-Type") && !(options.body instanceof FormData) && !(options.body instanceof URLSearchParams)) {
    headers.set("Content-Type", "application/json");
  }

  // Attach Authorization Bearer token if present
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  // Normalize endpoint path to avoid double slashes
  const cleanEndpoint = endpoint.startsWith("/") ? endpoint : `/${endpoint}`;
  const url = `${BACKEND_URL}${cleanEndpoint}`;

  try {
    const response = await fetch(url, {
      ...options,
      headers,
    });

    if (response.status === 401) {
      // If a protected request was unauthorized, token might be expired
      if (token) {
        localStorage.removeItem("accessToken");
        window.dispatchEvent(new Event("shopmate_auth_logout"));
      }
    }

    if (!response.ok) {
      let errorMessage = `HTTP ${response.status} Error`;
      let errorData: any = null;

      try {
        errorData = await response.json();
        if (errorData) {
          if (typeof errorData.detail === "string") {
            errorMessage = errorData.detail;
          } else if (Array.isArray(errorData.detail) && errorData.detail.length > 0) {
            errorMessage = errorData.detail.map((e: any) => e.msg || JSON.stringify(e)).join(", ");
          } else if (errorData.message) {
            errorMessage = errorData.message;
          }
        }
      } catch {
        // Response was not JSON
      }

      throw new ApiError(response.status, errorMessage, errorData);
    }

    // Handle 204 No Content
    if (response.status === 204) {
      return {} as T;
    }

    return (await response.json()) as T;
  } catch (err: any) {
    if (err instanceof ApiError) {
      throw err;
    }
    throw new ApiError(0, err.message || "Network request failed. Is the backend server running?");
  }
}
