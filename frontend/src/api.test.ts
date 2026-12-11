import { afterEach, expect, test, vi } from 'vitest'
import { apiFetch } from './api'

afterEach(() => {
  vi.unstubAllGlobals()
  document.cookie = 'semantic_hub_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT'
})

function stubFetch() {
  const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }))
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

function sentHeaders(fetchMock: ReturnType<typeof stubFetch>): Headers {
  const init = fetchMock.mock.calls[0][1] as RequestInit
  return new Headers(init.headers)
}

test('sends no CSRF token with reading requests', async () => {
  const fetchMock = stubFetch()
  document.cookie = 'semantic_hub_csrf=abc123'
  await apiFetch('/api/auth/me')
  expect(fetchMock.mock.calls[0][0]).toBe('/api/auth/me')
  expect(sentHeaders(fetchMock).has('X-CSRF-Token')).toBe(false)
})

test('sends the CSRF token from the cookie with changing requests', async () => {
  const fetchMock = stubFetch()
  document.cookie = 'semantic_hub_csrf=abc123'
  await apiFetch('/api/auth/logout', { method: 'POST' })
  expect(sentHeaders(fetchMock).get('X-CSRF-Token')).toBe('abc123')
})