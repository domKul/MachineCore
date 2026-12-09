export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

function readCookie(name: string): string | undefined {
  if (typeof document === "undefined") return undefined;
  const prefix = `${name}=`;
  const value = document.cookie
    .split(";")
    .map((item) => item.trim())
    .find((item) => item.startsWith(prefix));
  return value ? decodeURIComponent(value.slice(prefix.length)) : undefined;
}

async function ensureCsrfCookie(): Promise<string> {
  await fetch("/api/v1/auth/csrf/", { credentials: "same-origin" });
  return readCookie("csrftoken") ?? "";
}

export async function apiRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method ?? "GET").toUpperCase();
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (init.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  if (!["GET", "HEAD", "OPTIONS", "TRACE"].includes(method)) {
    headers.set("X-CSRFToken", await ensureCsrfCookie());
  }

  const response = await fetch(path, {
    ...init,
    method,
    headers,
    credentials: "same-origin",
    cache: "no-store",
  });
  const payload = response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) {
    const fieldError = payload && typeof payload === "object"
      ? Object.values(payload as Record<string, unknown>)
          .flatMap((value) => Array.isArray(value) ? value : [value])
          .find((value) => typeof value === "string")
      : undefined;
    const detail = typeof payload?.detail === "string" ? payload.detail : typeof fieldError === "string" ? fieldError : "Wystąpił błąd.";
    throw new ApiError(String(detail), response.status);
  }
  return payload as T;
}
