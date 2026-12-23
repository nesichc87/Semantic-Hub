import { render } from '@testing-library/react'
import { createElement } from 'react'
import { MemoryRouter } from 'react-router'
import { vi } from 'vitest'
import App from './App'

export function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

export const ANONYMOUS = () => jsonResponse(401, { detail: 'Not authenticated' })
export const ALICE = () => jsonResponse(200, { username: 'alice', role: 'admin' })
export const BOB = () => jsonResponse(200, { username: 'bob', role: 'user' })
export const NO_CONTENT = () => new Response(null, { status: 204 })

export type Responses = Record<string, () => Response>

/**
 * Render the whole application at a path. fetch answers from `responses`
 * by URL; /api/auth/me defaults to "not logged in", unknown URLs get 404.
 */
export function renderAt(path: string, responses: Responses = {}) {
  const all: Responses = { '/api/auth/me': ANONYMOUS, ...responses }
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation(async (url: string) =>
      url in all ? all[url]() : jsonResponse(404, { detail: 'Not Found' }),
    ),
  )
  return render(createElement(MemoryRouter, { initialEntries: [path] }, createElement(App)))
}

/** Options of the first request to a URL. */
export function requestTo(url: string): RequestInit | undefined {
  const call = vi.mocked(fetch).mock.calls.find(([called]) => called === url)
  return call?.[1]
}


/** Options of all requests to a URL, in order. */
export function requestsTo(url: string): (RequestInit | undefined)[] {
  return vi
    .mocked(fetch)
    .mock.calls.filter(([called]) => called === url)
    .map(([, init]) => init)
}

/** Number of requests to a URL. */
export function callsTo(url: string): number {
  return vi.mocked(fetch).mock.calls.filter(([called]) => called === url).length
}