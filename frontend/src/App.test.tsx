import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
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
const NO_CONTENT = () => new Response(null, { status: 204 })

type Responses = Record<string, () => Response>

function renderAt(path: string, responses: Responses = {}) {
  const all: Responses = { '/api/auth/me': ANONYMOUS, ...responses }
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation(async (url: string) =>
      url in all ? all[url]() : jsonResponse(404, { detail: 'Not Found' }),
    ),
  )
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  )
}

function requestTo(url: string): RequestInit | undefined {
  const call = vi.mocked(fetch).mock.calls.find(([called]) => called === url)
  return call?.[1]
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
  renderAt('/sources', { '/api/auth/me': ALICE })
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

test('logs out and then offers the login link', async () => {
  renderAt('/sources', { '/api/auth/me': ALICE, '/api/auth/logout': NO_CONTENT })
  const header = screen.getByRole('banner')
  fireEvent.click(await within(header).findByRole('button', { name: 'Log out' }))
  expect(await within(header).findByRole('link', { name: 'Log in' })).toBeDefined()
  expect(requestTo('/api/auth/logout')?.method).toBe('POST')
})

test('treats an expired session on logout as logged out', async () => {
  renderAt('/sources', { '/api/auth/me': ALICE, '/api/auth/logout': ANONYMOUS })
  const header = screen.getByRole('banner')
  fireEvent.click(await within(header).findByRole('button', { name: 'Log out' }))
  expect(await within(header).findByRole('link', { name: 'Log in' })).toBeDefined()
})

function submitLogin(username: string, password: string) {
  const main = screen.getByRole('main')
  fireEvent.change(within(main).getByLabelText('Username'), { target: { value: username } })
  fireEvent.change(within(main).getByLabelText('Password'), { target: { value: password } })
  fireEvent.click(within(main).getByRole('button', { name: 'Log in' }))
}

test('logs in and goes to the sources page', async () => {
  renderAt('/login', { '/api/auth/login': ALICE })
  submitLogin('alice', 'secret')
  expect(await screen.findByRole('heading', { level: 2, name: 'Sources' })).toBeDefined()
  expect(within(screen.getByRole('banner')).getByText('alice')).toBeDefined()
  const request = requestTo('/api/auth/login')
  expect(request?.method).toBe('POST')
  expect(JSON.parse(String(request?.body))).toEqual({ username: 'alice', password: 'secret' })
})

test('reports wrong credentials', async () => {
  renderAt('/login', {
    '/api/auth/login': () => jsonResponse(401, { detail: 'Invalid username or password' }),
  })
  submitLogin('alice', 'wrong')
  expect((await screen.findByRole('alert')).textContent).toBe('Invalid username or password.')
})

test('reports too many failed attempts', async () => {
  renderAt('/login', {
    '/api/auth/login': () => jsonResponse(429, { detail: 'Too many failed login attempts' }),
  })
  submitLogin('alice', 'wrong')
  expect((await screen.findByRole('alert')).textContent).toBe(
    'Too many failed login attempts. Please try again later.',
  )
})


const UCUM = {
  id: 'ucum',
  type: 'table',
  config: {},
  prefixes: ['ucum'],
  status: 'active',
  status_reason: null,
  license: 'UCUM License 1.1',
  created_at: '2026-12-01T10:00:00Z',
  updated_at: '2026-12-01T10:00:00Z',
  proposed_by: null,
}

const SOURCES = () => jsonResponse(200, [UCUM])

function callsTo(url: string): number {
  return vi.mocked(fetch).mock.calls.filter(([called]) => called === url).length
}

test('lists the catalog sources', async () => {
  renderAt('/sources', { '/api/sources': SOURCES })
  const table = await screen.findByRole('table')
  const rows = within(table).getAllByRole('row')
  expect(rows).toHaveLength(2)
  const cells = within(rows[1]).getAllByRole('cell').map((cell) => cell.textContent)
  expect(cells).toEqual(['ucum', 'table', 'ucum', 'active', 'UCUM License 1.1'])
})

test('says so when the catalog is empty', async () => {
  renderAt('/sources', { '/api/sources': () => jsonResponse(200, []) })
  expect(await screen.findByText('No sources in the catalog yet.')).toBeDefined()
})

test('reports when the source list cannot be loaded', async () => {
  renderAt('/sources', {
    '/api/sources': () => jsonResponse(503, { detail: 'Source catalog is unavailable' }),
  })
  expect((await screen.findByRole('alert')).textContent).toBe(
    'The source list could not be loaded.',
  )
})

test('loads the source list again after logout', async () => {
  renderAt('/sources', {
    '/api/auth/me': ALICE,
    '/api/auth/logout': NO_CONTENT,
    '/api/sources': SOURCES,
  })
  const header = screen.getByRole('banner')
  fireEvent.click(await within(header).findByRole('button', { name: 'Log out' }))
  await within(header).findByRole('link', { name: 'Log in' })
  await vi.waitFor(() => expect(callsTo('/api/sources')).toBe(2))
})

const BOB = () => jsonResponse(200, { username: 'bob', role: 'user' })

test('shows the seed sources link to admins', async () => {
  renderAt('/sources', { '/api/auth/me': ALICE })
  const nav = screen.getByRole('navigation')
  const link = await within(nav).findByRole('link', { name: 'Seed sources' })
  expect(link.getAttribute('href')).toBe('/seed-sources')
})

test('hides the seed sources link from other users', async () => {
  renderAt('/sources', { '/api/auth/me': BOB })
  await within(screen.getByRole('banner')).findByText('bob')
  const nav = screen.getByRole('navigation')
  expect(within(nav).queryByRole('link', { name: 'Seed sources' })).toBeNull()
})