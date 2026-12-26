// Auth utility functions
export interface User {
  id: number;
  email: string;
  full_name: string | null;
  is_active: boolean;
  created_at: string;
}

export interface LoginData {
  email: string;
  password: string;
}

export interface RegisterData {
  email: string;
  password: string;
  full_name?: string;
}

class AuthService {
  private tokenKey = 'chanakya-auth-token';

  // Set authentication token
 setToken(token: string): void {
  if (typeof window !== 'undefined') {
    localStorage.setItem(this.tokenKey, token);
    document.cookie = `auth-token=${encodeURIComponent(token)}; path=/; SameSite=Lax`;
  }
}

  // Get authentication token
  getToken(): string | null {
    if (typeof window !== 'undefined') {
      return localStorage.getItem(this.tokenKey);
    }
    return null;
  }

  // Remove authentication token (logout)
 removeToken(): void {
  if (typeof window !== 'undefined') {
    localStorage.removeItem(this.tokenKey);
    document.cookie = 'auth-token=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT; SameSite=Lax';
  }
}
  // Check if user is authenticated
  isAuthenticated(): boolean {
    return this.getToken() !== null;
  }

  // Get authorization header for API calls
  getAuthHeader(): { Authorization: string } | {} {
    const token = this.getToken();
    return token ? { Authorization: `Bearer ${token}` } : {};
  }
}

export const authService = new AuthService();