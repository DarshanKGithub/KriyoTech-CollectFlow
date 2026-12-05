import { apiClient } from "@/lib/api/client";

interface LoginCredentials {
  email: string;
  password: string;
}

interface User {
  id: string;
  email: string;
  name: string;
  role: string;
}

interface AuthResponse {
  user: User;
  token: string;
}

export const authService = {
  async login(credentials: LoginCredentials): Promise<User> {
    const response = await apiClient.post<AuthResponse>(
      "/auth/login",
      credentials,
    );
    // Store token in secure storage
    if (typeof window !== "undefined") {
      localStorage.setItem("auth_token", response.token);
    }
    return response.user;
  },

  async logout(): Promise<void> {
    await apiClient.post("/auth/logout");
    if (typeof window !== "undefined") {
      localStorage.removeItem("auth_token");
    }
  },

  async getCurrentUser(): Promise<User | null> {
    try {
      const response = await apiClient.get<User>("/auth/me");
      return response;
    } catch {
      return null;
    }
  },

  async refreshToken(): Promise<string> {
    const response = await apiClient.post<{ token: string }>("/auth/refresh");
    if (typeof window !== "undefined") {
      localStorage.setItem("auth_token", response.token);
    }
    return response.token;
  },
};
