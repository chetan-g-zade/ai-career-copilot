// Auth domain TypeScript types
// Mirrors app/application/auth/schemas.py response shapes exactly

export interface User {
  id: string;
  email: string;
  full_name: string | null;
  role: "user" | "admin";
  is_active: boolean;
  is_verified: boolean;
  digest_enabled: boolean;
  created_at: string;
  last_login_at: string | null;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: "bearer";
  expires_in: number;
}

export interface AuthResponse {
  tokens: TokenResponse;
  user: User;
}

export interface RegisterRequest {
  email: string;
  password: string;
  full_name?: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface ApiError {
  error: string;
  message: string;
  correlation_id?: string;
  details?: {
    errors?: Array<{ field: string; message: string; type: string }>;
  };
}
