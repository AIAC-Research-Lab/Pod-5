import type { UserId } from "@/shared/types/id";

export type UserRole = "CUSTOMER" | "MANAGER";

export interface UserProfile {
  userId: UserId;
  email: string;
  fullName: string;
  role: UserRole;
  linkedPolicyNumber: string | null;
  createdAt: string | null;
}

export interface AuthTokenPayload {
  accessToken: string;
  tokenType: string;
  user: UserProfile;
}

export interface LoginCredentials {
  email: string;
  password: string;
}

