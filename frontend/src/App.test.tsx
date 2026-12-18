import { cleanup, fireEvent, screen, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import {
  ALICE,
  ANONYMOUS,
  BOB,
  callsTo,
  jsonResponse,
  NO_CONTENT,
  renderAt,
  requestTo,
} from './test-utils'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  localStorage.clear()
})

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

test('shows the search page at the start', () => {
  renderAt('/')
  expect(screen.getByRole('heading', { level: 2, name: 'Search' })).toBeDefined()
})

test('links to the search page in the navigation', () => {
  renderAt('/sources')
  const nav = screen.getByRole('navigation')
  const link = within(nav).getByRole('link', { name: 'Search' })
  expect(link.getAttribute('href')).toBe('/')
})

test('links the title to the start page', () => {
  renderAt('/sources')
  const title = screen.getByRole('heading', { level: 1, name: 'Semantic Hub' })
  expect(within(title).getByRole('link').getAttribute('href')).toBe('/')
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

function submitLoginInGerman(username: string, password: string) {
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  const main = screen.getByRole('main')
  fireEvent.change(within(main).getByLabelText('Benutzername'), { target: { value: username } })
  fireEvent.change(within(main).getByLabelText('Passwort'), { target: { value: password } })
  fireEvent.click(within(main).getByRole('button', { name: 'Anmelden' }))
}

test('shows the login form and wrong credentials in German', async () => {
  renderAt('/login', {
    '/api/auth/login': () => jsonResponse(401, { detail: 'Invalid username or password' }),
  })
  submitLoginInGerman('alice', 'wrong')
  expect(within(screen.getByRole('main')).getByRole('heading', { level: 2, name: 'Anmelden' })).toBeDefined()
  expect((await screen.findByRole('alert')).textContent).toBe('Benutzername oder Passwort ist falsch.')
})

test('reports too many failed attempts in German', async () => {
  renderAt('/login', {
    '/api/auth/login': () => jsonResponse(429, { detail: 'Too many failed login attempts' }),
  })
  submitLoginInGerman('alice', 'wrong')
  expect((await screen.findByRole('alert')).textContent).toBe(
    'Zu viele fehlgeschlagene Anmeldeversuche. Bitte versuchen Sie es später erneut.',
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

test('lists the catalog sources', async () => {
  renderAt('/sources', { '/api/sources': SOURCES })
  const table = await screen.findByRole('table')
  const rows = within(table).getAllByRole('row')
  expect(rows).toHaveLength(2)
  const cells = within(rows[1]).getAllByRole('cell').map((cell) => cell.textContent)
  expect(cells).toEqual(['ucum', 'table', 'ucum', 'active', 'UCUM License 1.1'])
})

test('links each source to its details', async () => {
  renderAt('/sources', { '/api/sources': SOURCES })
  const link = await screen.findByRole('link', { name: 'ucum' })
  expect(link.getAttribute('href')).toBe('/sources/ucum')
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


test('shows the add source link to logged-in users', async () => {
  renderAt('/sources', { '/api/auth/me': BOB })
  const nav = screen.getByRole('navigation')
  const link = await within(nav).findByRole('link', { name: 'Add source' })
  expect(link.getAttribute('href')).toBe('/sources/new')
})

test('hides the add source link when nobody is logged in', async () => {
  renderAt('/sources', { '/api/auth/me': ANONYMOUS })
  await within(screen.getByRole('banner')).findByRole('link', { name: 'Log in' })
  const nav = screen.getByRole('navigation')
  expect(within(nav).queryByRole('link', { name: 'Add source' })).toBeNull()
})

test('points admins to the seed sources when the catalog is empty', async () => {
  renderAt('/sources', { '/api/auth/me': ALICE, '/api/sources': () => jsonResponse(200, []) })
  const main = screen.getByRole('main')
  const link = await within(main).findByRole('link', { name: 'Seed sources' })
  expect(link.getAttribute('href')).toBe('/seed-sources')
})

test('does not point other users to the seed sources', async () => {
  renderAt('/sources', { '/api/auth/me': BOB, '/api/sources': () => jsonResponse(200, []) })
  const main = screen.getByRole('main')
  await within(main).findByText('No sources in the catalog yet.')
  expect(within(main).queryByRole('link', { name: 'Seed sources' })).toBeNull()
})

test('shows the overlaps link to admins', async () => {
  renderAt('/sources', { '/api/auth/me': ALICE, '/api/sources': SOURCES })
  expect((await screen.findByRole('link', { name: 'Overlaps' })).getAttribute('href')).toBe('/overlaps')
})

test('hides the overlaps link from other users', async () => {
  renderAt('/sources', { '/api/auth/me': BOB, '/api/sources': SOURCES })
  await screen.findByText('bob')
  expect(screen.queryByRole('link', { name: 'Overlaps' })).toBeNull()
})

test('shows the settings link to admins', async () => {
  renderAt('/sources', { '/api/auth/me': ALICE, '/api/sources': SOURCES })
  expect((await screen.findByRole('link', { name: 'Settings' })).getAttribute('href')).toBe('/settings')
})

test('hides the settings link from other users', async () => {
  renderAt('/sources', { '/api/auth/me': BOB, '/api/sources': SOURCES })
  await screen.findByText('bob')
  expect(screen.queryByRole('link', { name: 'Settings' })).toBeNull()
})

test('lists the catalog sources in German', async () => {
  renderAt('/sources', { '/api/sources': SOURCES })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(screen.getByRole('heading', { level: 2, name: 'Quellen' })).toBeDefined()
  expect(screen.getByText('Wird geladen …')).toBeDefined()
  const table = await screen.findByRole('table')
  const headers = within(table).getAllByRole('columnheader').map((header) => header.textContent)
  expect(headers).toEqual(['ID', 'Typ', 'Präfixe', 'Status', 'Lizenz'])
})

test('says in German that the catalog is empty and points admins to the seed sources', async () => {
  renderAt('/sources', { '/api/auth/me': ALICE, '/api/sources': () => jsonResponse(200, []) })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  const main = screen.getByRole('main')
  expect(await within(main).findByText('Noch keine Quellen im Katalog.')).toBeDefined()
  const link = await within(main).findByRole('link', { name: 'Seed-Quellen' })
  expect(link.closest('p')?.textContent).toBe('Mitgelieferte Quellen aktivieren Sie auf der Seite Seed-Quellen.')
})

test('reports in German when the source list cannot be loaded', async () => {
  renderAt('/sources', {
    '/api/sources': () => jsonResponse(503, { detail: 'Source catalog is unavailable' }),
  })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect((await screen.findByRole('alert')).textContent).toBe('Die Quellenliste konnte nicht geladen werden.')
})