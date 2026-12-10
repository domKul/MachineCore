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

export function apiUpload<T>(
  path: string,
  formData: FormData,
  onProgress: (percentage: number) => void,
): Promise<T> {
  return ensureCsrfCookie().then(
    (token) =>
      new Promise<T>((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open("POST", path);
    request.withCredentials = true;
    request.setRequestHeader("Accept", "application/json");
    if (token) request.setRequestHeader("X-CSRFToken", token);
    request.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(Math.round((event.loaded / event.total) * 100));
    };
    request.onerror = () => reject(new RequestError("Nie udało się przesłać pliku."));
    request.onload = () => {
      let data: (T & ApiError) | undefined;
      try {
        data = JSON.parse(request.responseText) as T & ApiError;
      } catch {
        data = undefined;
      }
      if (request.status >= 200 && request.status < 300 && data) resolve(data);
      else {
        reject(
          new RequestError(
            data?.error?.message ?? data?.message ?? "Nie udało się przesłać pliku.",
            data?.error?.code,
            data?.error?.fields,
          ),
        );
      }
    };
    request.send(formData);
      }),
  );
}

export function apiErrorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Wystąpił nieoczekiwany błąd.";
}
