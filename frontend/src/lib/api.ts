export type ApiError = {
  error?: {
    code?: string;
    message?: string;
    fields?: Record<string, unknown>;
  };
  message?: string;
};

export class RequestError extends Error {
  code: string;
  fields: Record<string, unknown>;

  constructor(message: string, code = "request_failed", fields: Record<string, unknown> = {}) {
    super(message);
    this.name = "RequestError";
    this.code = code;
    this.fields = fields;
  }
}

function csrfToken(): string | null {
  if (typeof document === "undefined") return null;
  const entry = document.cookie.split(";").map((part) => part.trim()).find((part) => part.startsWith("csrftoken="));
  return entry ? decodeURIComponent(entry.slice("csrftoken=".length)) : null;
}

async function ensureCsrfCookie(): Promise<string | null> {
  const current = csrfToken();
  if (current) return current;
  await fetch("/api/v1/auth/csrf/", { credentials: "same-origin", cache: "no-store" });
  return csrfToken();
}

export async function apiRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method ?? "GET").toUpperCase();
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    const token = await ensureCsrfCookie();
    if (token) headers.set("X-CSRFToken", token);
  }

  const response = await fetch(path, {
    ...init,
    method,
    headers,
    credentials: "same-origin",
    cache: "no-store",
  });
  if (response.status === 204) return undefined as T;
  const data = (await response.json().catch(() => ({}))) as T & ApiError;
  if (!response.ok) {
    const error = data as ApiError;
    throw new RequestError(
      error.error?.message ?? error.message ?? "Nie udało się wykonać żądania.",
      error.error?.code,
      error.error?.fields,
    );
  }
  return data;
}

export function apiErrorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Wystąpił nieoczekiwany błąd.";
}
