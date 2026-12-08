const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:5000').replace(/\/$/, '')

export const TOKEN_STORAGE_KEY = 'jecrc_bus_token'

type ColdStartListener = (waking: boolean) => void
const coldStartListeners = new Set<ColdStartListener>()

export function subscribeColdStart(fn: ColdStartListener): () => void {
  coldStartListeners.add(fn)
  return () => {
    coldStartListeners.delete(fn)
  }
}

function notifyColdStart(waking: boolean) {
  coldStartListeners.forEach((fn) => fn(waking))
}

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY)
}

export function setStoredToken(token: string | null) {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token)
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY)
  }
}

export async function apiRequest<T = any>(
  path: string,
  options: RequestInit & { skipAuth?: boolean } = {}
): Promise<T> {
  const { skipAuth, headers: customHeaders, ...rest } = options
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(customHeaders as Record<string, string>),
  }

  if (!skipAuth) {
    const token = getStoredToken()
    if (token) {
      headers['Authorization'] = `Bearer ${token}`
    }
  }

  // Detect free-tier backend cold-start (>2.5s response latency)
  let coldTimer: ReturnType<typeof setTimeout> | null = setTimeout(() => {
    notifyColdStart(true)
  }, 2500)

  try {
    const res = await fetch(`${API_BASE}${path}`, {
      ...rest,
      headers,
    })
    const text = await res.text()
    let data: any = {}
    if (text) {
      try {
        data = JSON.parse(text)
      } catch {
        data = { message: text }
      }
    }

    if (!res.ok) {
      throw new ApiError(data?.error || data?.message || `Request failed (${res.status})`, res.status)
    }
    return data as T
  } catch (err) {
    if (err instanceof ApiError) throw err
    throw new ApiError(
      'Unable to reach the backend server. If hosted on a free tier, it may still be waking up (30–60s).',
      0
    )
  } finally {
    if (coldTimer) clearTimeout(coldTimer)
    notifyColdStart(false)
  }
}

export function getApiBaseUrl(): string {
  return API_BASE
}
