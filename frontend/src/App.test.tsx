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