import { cleanup, screen, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { ALICE, BOB, callsTo, jsonResponse, renderAt } from '../test-utils'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const PROPOSALS_ON = () => jsonResponse(200, { user_proposals_enabled: true })
const PROPOSALS_OFF = () => jsonResponse(200, { user_proposals_enabled: false })

test('asks visitors to log in', async () => {
  renderAt('/sources/new')
  const main = screen.getByRole('main')
  const link = await within(main).findByRole('link', { name: 'Log in' })
  expect(link.getAttribute('href')).toBe('/login')
})

test('tells users when proposing sources is disabled', async () => {
  renderAt('/sources/new', { '/api/auth/me': BOB, '/api/settings': PROPOSALS_OFF })
  expect(await screen.findByText('Proposing sources is currently disabled.')).toBeTruthy()
  expect(screen.queryByRole('textbox', { name: 'Location' })).toBeNull()
})

test('shows the form to users when proposing sources is enabled', async () => {
  renderAt('/sources/new', { '/api/auth/me': BOB, '/api/settings': PROPOSALS_ON })
  expect(await screen.findByRole('textbox', { name: 'Location' })).toBeTruthy()
})

test('shows the form to admins without reading the settings', async () => {
  renderAt('/sources/new', { '/api/auth/me': ALICE })
  expect(await screen.findByRole('textbox', { name: 'Location' })).toBeTruthy()
  expect(callsTo('/api/settings')).toBe(0)
})

test('reports when the settings cannot be loaded', async () => {
  renderAt('/sources/new', {
    '/api/auth/me': BOB,
    '/api/settings': () => jsonResponse(503, { detail: 'Unavailable' }),
  })
  const alert = await screen.findByRole('alert')
  expect(alert.textContent).toBe('The settings could not be loaded.')
})