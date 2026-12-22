export class ApiError extends Error {
  status: number
  detail: unknown
  hint?: string

  constructor(status: number, message: string, detail?: unknown, hint?: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
    this.hint = hint
  }
}

const BASE = '/api'

function reportServerUnreachable(): void {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('learner:server-error', {
      detail: 'The local server is not reachable. Is Learner Agent still running?',
    }))
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(BASE + path, {
      ...init,
      headers: {
        ...(init?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
        ...(init?.headers ?? {}),
      },
    })
  } catch {
    reportServerUnreachable()
    throw new ApiError(0, 'The local server is not reachable. Is Learner Agent running?')
  }
  const contentType = response.headers.get('content-type') ?? ''
  const payload = contentType.includes('application/json') ? await response.json() : await response.text()
  if (!response.ok) {
    const detail = (payload as { detail?: unknown })?.detail ?? payload
    const hint = (payload as { hint?: string })?.hint
    const message =
      typeof detail === 'string'
        ? detail
        : Array.isArray(detail)
          ? detail.map((entry: { msg?: string }) => entry.msg ?? 'Invalid value').join('; ')
          : `Request failed (${response.status})`
    throw new ApiError(response.status, message, detail, hint)
  }
  return payload as T
}

export async function streamChat(
  path: string,
  body: unknown,
  onEvent: (event: Record<string, unknown> & { type: string }) => void,
  signal?: AbortSignal,
): Promise<void> {
  let response: Response
  try {
    response = await fetch(BASE + path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal,
    })
  } catch (error) {
    if ((error as Error).name !== 'AbortError') reportServerUnreachable()
    throw error
  }
  if (!response.ok) {
    let payload: { detail?: unknown; hint?: string } = {}
    try { payload = await response.json() } catch { /* non-JSON error */ }
    const detail = payload.detail
    throw new ApiError(
      response.status,
      typeof detail === 'string' ? detail : `Request failed (${response.status})`,
      detail,
      payload.hint,
    )
  }
  if (!response.body) throw new ApiError(0, 'Streaming is not supported by this browser')
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  try {
    for (;;) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      let boundary = buffer.indexOf('\n\n')
      while (boundary >= 0) {
        const block = buffer.slice(0, boundary)
        buffer = buffer.slice(boundary + 2)
        let eventName = 'message'
        const data: string[] = []
        for (const line of block.split('\n')) {
          if (line.startsWith('event:')) eventName = line.slice(6).trim()
          else if (line.startsWith('data:')) data.push(line.slice(5).trim())
        }
        if (data.length) {
          try {
            onEvent({ ...JSON.parse(data.join('\n')), type: eventName })
          } catch {
            // A malformed event is ignored rather than corrupting the stream.
          }
        }
        boundary = buffer.indexOf('\n\n')
      }
    }
  } finally {
    reader.releaseLock()
  }
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) }),
  patch: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: 'PATCH', body: body === undefined ? undefined : JSON.stringify(body) }),
  put: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: 'PUT', body: body === undefined ? undefined : JSON.stringify(body) }),
  delete: <T>(path: string) => request<T>(path, { method: 'DELETE' }),
  upload: <T>(path: string, form: FormData) => request<T>(path, { method: 'POST', body: form }),
}
