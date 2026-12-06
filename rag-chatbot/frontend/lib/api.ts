import { API_URL } from "./config";

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

const MESSAGES: Record<string, string> = {
  LOGIN_BAD_CREDENTIALS: "Email or password is incorrect.",
  REGISTER_USER_ALREADY_EXISTS: "An account with this email already exists. Log in instead.",
};

function toMessage(status: number, detail: unknown): string {
  if (status === 429) return "Too many attempts. Wait a minute and try again.";
  if (typeof detail === "string") return MESSAGES[detail] ?? detail;
  if (detail && typeof detail === "object" && "reason" in detail) return String((detail as { reason: string }).reason);
  if (Array.isArray(detail)) return "Check the email address and try again.";
  return "Something went wrong. Try again.";
}

export async function api<T = void>(path: string, init: RequestInit = {}): Promise<T> {
  const isRaw = init.body instanceof FormData || init.body instanceof URLSearchParams;
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      credentials: "include",
      ...init,
      headers: { ...(init.body && !isRaw ? { "Content-Type": "application/json" } : {}), ...init.headers },
    });
  } catch (e) {
    if (e instanceof DOMException) throw e; // timeouts/aborts are handled by the caller
    throw new ApiError(0, "Could not reach the server. Check your connection and try again.");
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new ApiError(res.status, toMessage(res.status, body.detail));
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}
