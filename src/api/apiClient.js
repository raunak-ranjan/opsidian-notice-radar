const MUTATING_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE']);
const CSRF_COOKIE_NAME = 'nr_csrf';
const CSRF_HEADER_NAME = 'X-CSRF-Token';

let unauthorizedHandler = null;

export class ApiError extends Error {
  constructor(message, status, payload = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.payload = payload;
  }
}

export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = handler;
}

export function getCookie(name, cookieSource) {
  const rawCookies =
    typeof cookieSource === 'string'
      ? cookieSource
      : typeof document !== 'undefined'
        ? document.cookie
        : '';

  if (!rawCookies) return null;

  const prefix = `${name}=`;
  const parts = rawCookies.split(';');
  for (const part of parts) {
    const trimmed = part.trim();
    if (trimmed.startsWith(prefix)) {
      const value = trimmed.slice(prefix.length);
      try {
        return decodeURIComponent(value);
      } catch {
        return value;
      }
    }
  }
  return null;
}

function extractErrorMessage(payload, status) {
  if (!payload) return `Request failed (${status})`;
  if (typeof payload.detail === 'string') return payload.detail;
  if (Array.isArray(payload.detail) && payload.detail.length > 0) {
    return payload.detail.map((d) => d.msg || String(d)).join('; ');
  }
  return `Request failed (${status})`;
}

export async function apiFetch(
  url,
  {
    method = 'GET',
    headers = {},
    body,
    skipAuthHandler = false,
  } = {}
) {
  const upperMethod = method.toUpperCase();
  const finalHeaders = { ...headers };

  if (MUTATING_METHODS.has(upperMethod)) {
    const csrfToken = getCookie(CSRF_COOKIE_NAME);
    if (csrfToken && !finalHeaders[CSRF_HEADER_NAME]) {
      finalHeaders[CSRF_HEADER_NAME] = csrfToken;
    }
  }

  const response = await fetch(url, {
    method: upperMethod,
    headers: finalHeaders,
    body,
    credentials: 'include',
  });

  const payload = await response.json().catch(() => null);

  if (response.status === 401 && !skipAuthHandler && unauthorizedHandler) {
    unauthorizedHandler();
  }

  if (!response.ok) {
    throw new ApiError(
      extractErrorMessage(payload, response.status),
      response.status,
      payload
    );
  }

  return payload;
}
