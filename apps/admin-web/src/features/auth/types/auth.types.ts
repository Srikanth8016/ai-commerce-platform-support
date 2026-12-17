export type RoleName = "customer" | "admin" | "support_agent";

export type PermissionName =
  | "profile:read"
  | "profile:update"
  | "support:ticket:read"
  | "support:ticket:respond"
  | "admin:dashboard:read"
  | "admin:users:manage"
  | "inventory:read"
  | "inventory:manage"
  | "orders:read"
  | "orders:manage"
  | "payments:read"
  | "payments:reconcile"
  | "shipping:read"
  | "shipping:manage"
  | "returns:read"
  | "returns:manage"
  | "refunds:read"
  | "refunds:issue"
  | "reviews:read"
  | "reviews:moderate";

export interface UserProfile {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  phone_number: string | null;
  is_active: boolean;
  is_verified: boolean;
  roles: string[];
  permissions: string[];
  created_at: string;
  updated_at: string;
}

export interface TokenPairResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface MessageResponse {
  message: string;
}

export interface RoleAccessTestResponse {
  message: string;
  user_id: string;
  roles: string[];
}

export interface LoginPayload {
  email: string;
  password: string;
}
