import { cleanup, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, expect, test, vi } from 'vitest'
import App from './App'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

const ANONYMOUS = () => jsonResponse(401, { detail: 'Not authenticated' })
const ALICE = () => jsonResponse(200, { username: 'alice', role: 'admin' })

function renderAt(path: string, me: () => Response = ANONYMOUS) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation(async (url: string) =>
      url === '/api/auth/me' ? me() : jsonResponse(404, { detail: 'Not Found' }),
    ),
  )
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  )
}

test('shows the application title as main heading', () => {
  renderAt('/sources')
  expect(screen.getByRole('heading', { level: 1, name: 'Semantic Hub' })).toBeDefined()
})

test('links to the sources page in the navigation', () => {
  renderAt('/sources')
  const nav = screen.getByRole('navigation')
  const link = within(nav).getByRole('link', { name: 'Sources' })
  expect(link.getAttribute('href')).toBe('/sources')
})

test('redirects the start page to the sources page', () => {
  renderAt('/')
  expect(screen.getByRole('heading', { level: 2, name: 'Sources' })).toBeDefined()
})

test('shows the logged-in user and a logout button', async () => {
  renderAt('/sources', ALICE)
  const header = screen.getByRole('banner')
  expect(await within(header).findByText('alice')).toBeDefined()
  expect(within(header).getByRole('button', { name: 'Log out' })).toBeDefined()
})

test('offers a login link when nobody is logged in', async () => {
  renderAt('/sources')
  const header = screen.getByRole('banner')
  const link = await within(header).findByRole('link', { name: 'Log in' })
  expect(link.getAttribute('href')).toBe('/login')
})