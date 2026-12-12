import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import {
  ALICE,
  BOB,
  callsTo,
  jsonResponse,
  renderAt,
  requestTo,
  type Responses,
} from '../test-utils'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const PROPOSALS_ON = () => jsonResponse(200, { user_proposals_enabled: true })
const PROPOSALS_OFF = () => jsonResponse(200, { user_proposals_enabled: false })
const DPPO_LOCATION = 'https://liusemweb.github.io/DPPO/ontology/dpp-core/0.1/dpp-core.ttl'

/** Open the page as admin and wait for the form. */
async function openForm(responses: Responses = {}) {
  renderAt('/sources/new', { '/api/auth/me': ALICE, ...responses })
  await screen.findByRole('textbox', { name: 'Location' })
}

function fill(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } })
}

/** Wait for the preview request and return its options. */
async function previewRequest(): Promise<RequestInit | undefined> {
  await waitFor(() => expect(callsTo('/api/sources/preview')).toBe(1))
  return requestTo('/api/sources/preview')
}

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

test('sends the location and the chosen fields to the preview', async () => {
  await openForm()
  fill('Location', DPPO_LOCATION)
  fill('Format', 'turtle')
  fill('Source ID', 'dpp-core')
  fill('Prefix', 'dpp-core:')
  fireEvent.click(screen.getByRole('button', { name: 'Preview' }))
  const init = await previewRequest()
  expect(init?.method).toBe('POST')
  expect(JSON.parse(init?.body as string)).toEqual({
    location: DPPO_LOCATION,
    format: 'turtle',
    source_id: 'dpp-core',
    prefix: 'dpp-core:',
  })
})

test('leaves out empty optional fields', async () => {
  await openForm()
  fill('Location', DPPO_LOCATION)
  fireEvent.click(screen.getByRole('button', { name: 'Preview' }))
  const init = await previewRequest()
  expect(JSON.parse(init?.body as string)).toEqual({ location: DPPO_LOCATION })
})