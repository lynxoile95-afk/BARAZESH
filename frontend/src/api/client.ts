import { Lang } from "../i18n/formatters";

const ACCESS_TOKEN_KEY = "arena_stf_access_token";
const REFRESH_TOKEN_KEY = "arena_stf_refresh_token";

// In-memory primary token store so cross-site iframes with strict storage blocking still work 100%
let memoryAccessToken: string | null = null;
let memoryRefreshToken: string | null = null;

function safeReadStorage(key: string): string | null {
  try {
    return sessionStorage.getItem(key) || localStorage.getItem(key);
  } catch {
    return null;
  }
}

function safeWriteStorage(key: string, value: string | null): void {
  try {
    if (value) {
      sessionStorage.setItem(key, value);
      localStorage.setItem(key, value);
    } else {
      sessionStorage.removeItem(key);
      localStorage.removeItem(key);
    }
  } catch {
    // Ignore storage quota / third-party iframe restrictions; memory store remains active
  }
}

export function getStoredToken(): string | null {
  if (memoryAccessToken) return memoryAccessToken;
  const fromDisk = safeReadStorage(ACCESS_TOKEN_KEY);
  if (fromDisk) memoryAccessToken = fromDisk;
  return memoryAccessToken;
}

export function getStoredRefreshToken(): string | null {
  if (memoryRefreshToken) return memoryRefreshToken;
  const fromDisk = safeReadStorage(REFRESH_TOKEN_KEY);
  if (fromDisk) memoryRefreshToken = fromDisk;
  return memoryRefreshToken;
}

export function setStoredToken(token: string | null, refreshToken?: string | null): void {
  memoryAccessToken = token;
  safeWriteStorage(ACCESS_TOKEN_KEY, token);
  if (refreshToken !== undefined) {
    memoryRefreshToken = refreshToken;
    safeWriteStorage(REFRESH_TOKEN_KEY, refreshToken);
  } else if (token === null) {
    memoryRefreshToken = null;
    safeWriteStorage(REFRESH_TOKEN_KEY, null);
  }
}

export class ApiError extends Error {
  status: number;
  messageFa: string;
  messageEn: string;
  field?: string;

  constructor(status: number, messageFa: string, messageEn: string, field?: string) {
    super(messageFa || messageEn);
    this.status = status;
    this.messageFa = messageFa;
    this.messageEn = messageEn;
    this.field = field;
  }

  localized(lang: Lang): string {
    return lang === "fa" ? this.messageFa || this.messageEn : this.messageEn || this.messageFa;
  }
}

async function tryRefreshAccessToken(): Promise<string | null> {
  try {
    const refreshHeaders = new Headers();
    const rt = getStoredRefreshToken();
    if (rt) {
      refreshHeaders.set("X-Arena-Refresh-Token", rt);
    }
    const res = await fetch("/api/auth/refresh", {
      method: "POST",
      headers: refreshHeaders,
      credentials: "include",
    });
    if (!res.ok) return null;
    const data = await res.json();
    if (data?.access_token) {
      setStoredToken(data.access_token, data.refresh_token);
      return data.access_token;
    }
    return null;
  } catch {
    return null;
  }
}

export async function apiFetch<T = any>(
  path: string,
  options: RequestInit = {},
  allowRetry = true
): Promise<T> {
  const url = path.startsWith("/api") ? path : `/api${path.startsWith("/") ? "" : "/"}${path}`;
  const headers = new Headers(options.headers || {});
  const token = getStoredToken();
  if (token) {
    // Attach both proxy-safe X-Arena-Token and standard Authorization header
    if (!headers.has("X-Arena-Token")) {
      headers.set("X-Arena-Token", token);
    }
    if (!headers.has("Authorization")) {
      headers.set("Authorization", `Bearer ${token}`);
    }
  }
  if (!(options.body instanceof FormData) && options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(url, {
    ...options,
    headers,
    credentials: "include",
  });

  if (
    res.status === 401 &&
    allowRetry &&
    !url.includes("/auth/login") &&
    !url.includes("/auth/refresh") &&
    !url.includes("/auth/register")
  ) {
    // Fallback 1: If an intermediary proxy stripped custom/auth headers, retry once with query token
    if (token && !url.includes("access_token=")) {
      const sep = url.includes("?") ? "&" : "?";
      const qUrl = `${url}${sep}access_token=${encodeURIComponent(token)}`;
      const qRes = await fetch(qUrl, { ...options, headers, credentials: "include" });
      if (qRes.ok) {
        const qCt = qRes.headers.get("content-type") || "";
        return qCt.includes("application/json")
          ? ((await qRes.json()) as T)
          : ((await qRes.text()) as unknown as T);
      }
    }
    // Fallback 2: Refresh expired access token
    const refreshed = await tryRefreshAccessToken();
    if (refreshed) {
      return apiFetch<T>(path, options, false);
    }
  }

  if (!res.ok) {
    let messageFa = "خطایی در ارتباط با سرور رخ داد.";
    let messageEn = "An unexpected server error occurred.";
    let field: string | undefined;
    try {
      const errBody = await res.json();
      const det = errBody?.detail;
      if (det && typeof det === "object") {
        messageFa = det.message_fa || det.fa || messageFa;
        messageEn = det.message_en || det.en || messageEn;
        field = det.field;
      } else if (typeof det === "string") {
        messageFa = det;
        messageEn = det;
      }
    } catch {
      // keep fallback
    }
    throw new ApiError(res.status, messageFa, messageEn, field);
  }

  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) {
    return (await res.json()) as T;
  }
  return (await res.text()) as unknown as T;
}

export function buildAuthorizedUrl(path: string): string {
  const url = path.startsWith("/api") ? path : `/api${path}`;
  const token = getStoredToken();
  if (!token) return url;
  const sep = url.includes("?") ? "&" : "?";
  return `${url}${sep}access_token=${encodeURIComponent(token)}`;
}
