const SERVER_API_BASE = process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

function messageFromError(data: unknown, fallback: string): string {
  if (typeof data !== "object" || data === null) return fallback;
  if (
    "error" in data &&
    typeof data.error === "object" &&
    data.error !== null &&
    "message" in data.error
  ) {
    return String((data.error as { message: unknown }).message);
  }
  if ("detail" in data) {
    const detail = (data as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      const messages = detail
        .map((item) =>
          typeof item === "object" && item !== null && "msg" in item
            ? String((item as { msg: unknown }).msg)
            : null,
        )
        .filter((item): item is string => Boolean(item));
      if (messages.length > 0) return messages.join(", ");
    }
  }
  return fallback;
}

async function parseResponse<T>(response: Response): Promise<T> {
  const text = await response.text();
  let data: unknown = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }
  if (!response.ok) {
    throw new ApiError(
      messageFromError(data, response.statusText || "The request failed."),
      response.status,
    );
  }
  return data as T;
}

export async function serverFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${SERVER_API_BASE}/api${path}`, {
    ...init,
    cache: "no-store",
    headers: {
      Accept: "application/json",
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...init?.headers,
    },
  });
  return parseResponse<T>(response);
}

export async function safeServerFetch<T>(
  path: string,
): Promise<{ data: T | null; error: string | null; status: number | null }> {
  try {
    return { data: await serverFetch<T>(path), error: null, status: 200 };
  } catch (error) {
    return {
      data: null,
      error: error instanceof Error ? error.message : "The BusFeed API is not responding.",
      status: error instanceof ApiError ? error.status : null,
    };
  }
}

export async function clientFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/backend${path}`, {
    ...init,
    headers: {
      Accept: "application/json",
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...init?.headers,
    },
  });
  return parseResponse<T>(response);
}

export async function clientUpload<T>(
  path: string,
  formData: FormData,
): Promise<T> {
  const response = await fetch(`/backend${path}`, {
    method: "POST",
    body: formData,
    headers: { Accept: "application/json" },
  });
  return parseResponse<T>(response);
}
