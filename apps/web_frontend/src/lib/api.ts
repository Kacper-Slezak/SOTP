// src/lib/api.ts
import { useAuthStore } from "@/lib/auth";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

// ─── Types ────────────────────────────────────────────────────────────────────

export type DeviceType = "router" | "switch" | "server" | "firewall";
export type DeviceStatus = "Online" | "Offline" | "Warning";

export interface Device {
  id: number;
  name: string;
  ip_address: string;
  device_type: DeviceType;
  vendor: string;
  model: string;
  os_version: string;
  location: string | null;
  is_active: boolean;
  status?: DeviceStatus;
  created_at?: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total_count: number;
  limit: number;
  offset: number;
}

export interface LoginResponse {
  access_token: string;
  refresh_token: string;
}

export interface CreateDeviceInput {
  name: string;
  ip_address: string;
  device_type: string;
  vendor: string;
  model: string;
  os_version: string;
  location: string;
  is_active: boolean;
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string
  ) {
    super(message);
    this.name = "ApiError";
  }
}

// FastAPI sends {"detail": "text"}, or a list of errors for a 422
async function errorMessage(res: Response): Promise<string> {
  const body = await res.json().catch(() => null);
  return typeof body?.detail === "string"
    ? body.detail
    : `API error ${res.status}`;
}

async function apiFetch(path: string, options?: RequestInit): Promise<Response> {
  const token = useAuthStore.getState().accessToken;

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
  });

  if (!res.ok) {
    // The session is over. AuthGuard sees the empty store and opens /login.
    if (res.status === 401) useAuthStore.getState().clear();
    throw new ApiError(res.status, await errorMessage(res));
  }

  return res;
}

async function apiJson<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await apiFetch(path, options);
  return res.json() as Promise<T>;
}

// ─── Auth ─────────────────────────────────────────────────────────────────────

export const login = (email: string, password: string): Promise<LoginResponse> =>
  apiJson<LoginResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });

// ─── Devices ──────────────────────────────────────────────────────────────────

export const fetchDevices = (
  limit: number,
  offset: number
): Promise<PaginatedResponse<Device>> =>
  apiJson<PaginatedResponse<Device>>(
    `/devices/?limit=${limit}&offset=${offset}`
  );

export const fetchDevice = (id: number): Promise<Device> =>
  apiJson<Device>(`/devices/${id}`);

export const createDevice = (data: CreateDeviceInput): Promise<Device> =>
  apiJson<Device>("/devices/", {
    method: "POST",
    body: JSON.stringify(data),
  });

// Answers with plain text, not JSON
export const deleteDevice = async (id: number): Promise<void> => {
  await apiFetch(`/devices/${id}`, { method: "DELETE" });
};
