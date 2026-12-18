import { cleanup, fireEvent, screen } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { ALICE, BOB, callsTo, jsonResponse, renderAt, requestsTo } from '../test-utils'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  localStorage.clear()
})

/** Answers in the given order, one per request. */
function inTurn(...answers: (() => Response)[]): () => Response {
  let calls = 0
  return () => answers[calls++]()
}

const OFF = () => jsonResponse(200, { user_proposals_enabled: false })
const ON = () => jsonResponse(200, { user_proposals_enabled: true })

async function proposalsBox(): Promise<HTMLInputElement> {
  return (await screen.findByRole('checkbox', { name: 'Users may propose sources' })) as HTMLInputElement
}

function saveButton(): HTMLButtonElement {
  return screen.getByRole('button', { name: 'Save' }) as HTMLButtonElement
}

test('shows the settings to admins', async () => {
  renderAt('/settings', { '/api/auth/me': ALICE, '/api/settings': OFF })
  expect(screen.getByRole('heading', { level: 2, name: 'Settings' })).toBeDefined()
  expect((await proposalsBox()).checked).toBe(false)
  expect(saveButton().disabled).toBe(true)
})

test('saves a changed setting and shows the stored state', async () => {
  renderAt('/settings', { '/api/auth/me': ALICE, '/api/settings': inTurn(OFF, ON) })
  const box = await proposalsBox()
  fireEvent.click(box)
  expect(saveButton().disabled).toBe(false)
  fireEvent.click(saveButton())
  expect((await screen.findByRole('status')).textContent).toBe('The settings were saved.')
  const patch = requestsTo('/api/settings')[1]
  expect(patch?.method).toBe('PATCH')
  expect(JSON.parse(String(patch?.body))).toEqual({ user_proposals_enabled: true })
  expect(box.checked).toBe(true)
  expect(saveButton().disabled).toBe(true)
})

test('reports a failed save', async () => {
  renderAt('/settings', {
    '/api/auth/me': ALICE,
    '/api/settings': inTurn(OFF, () =>
      jsonResponse(422, {
        detail: [{ loc: ['body', 'user_proposals_enabled'], msg: 'Input should be a valid boolean' }],
      }),
    ),
  })
  fireEvent.click(await proposalsBox())
  fireEvent.click(saveButton())
  expect((await screen.findByRole('alert')).textContent).toBe(
    'Saving the settings failed: user_proposals_enabled: Input should be a valid boolean',
  )
})

test('reports when the settings cannot be loaded', async () => {
  renderAt('/settings', { '/api/auth/me': ALICE, '/api/settings': () => jsonResponse(500, {}) })
  expect((await screen.findByRole('alert')).textContent).toBe('The settings could not be loaded.')
})

test('tells other users that only admins can change the settings', async () => {
  renderAt('/settings', { '/api/auth/me': BOB, '/api/settings': OFF })
  expect(await screen.findByText('Only admins can change the settings.')).toBeDefined()
  expect(callsTo('/api/settings')).toBe(0)
})

test('shows the settings in German', async () => {
  renderAt('/settings', { '/api/auth/me': ALICE, '/api/settings': OFF })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(screen.getByRole('heading', { level: 2, name: 'Einstellungen' })).toBeDefined()
  const box = (await screen.findByRole('checkbox', { name: 'Benutzer dürfen Quellen vorschlagen' })) as HTMLInputElement
  expect(box.checked).toBe(false)
  expect((screen.getByRole('button', { name: 'Speichern' }) as HTMLButtonElement).disabled).toBe(true)
})

async function saveInGerman() {
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  fireEvent.click(await screen.findByRole('checkbox', { name: 'Benutzer dürfen Quellen vorschlagen' }))
  fireEvent.click(screen.getByRole('button', { name: 'Speichern' }))
}

test('reports a saved setting in German', async () => {
  renderAt('/settings', { '/api/auth/me': ALICE, '/api/settings': inTurn(OFF, ON) })
  await saveInGerman()
  expect((await screen.findByRole('status')).textContent).toBe('Die Einstellungen wurden gespeichert.')
})

test('reports a failed save in German', async () => {
  renderAt('/settings', {
    '/api/auth/me': ALICE,
    '/api/settings': inTurn(OFF, () =>
      jsonResponse(422, {
        detail: [{ loc: ['body', 'user_proposals_enabled'], msg: 'Input should be a valid boolean' }],
      }),
    ),
  })
  await saveInGerman()
  expect((await screen.findByRole('alert')).textContent).toBe(
    'Das Speichern der Einstellungen ist fehlgeschlagen: user_proposals_enabled: Input should be a valid boolean',
  )
})

test('reports in German when the server cannot be reached during saving', async () => {
  renderAt('/settings', {
    '/api/auth/me': ALICE,
    '/api/settings': inTurn(OFF, () => {
      throw new TypeError('Failed to fetch')
    }),
  })
  await saveInGerman()
  expect((await screen.findByRole('alert')).textContent).toBe(
    'Das Speichern der Einstellungen ist fehlgeschlagen: Der Server ist nicht erreichbar.',
  )
})

test('reports in German when the settings cannot be loaded', async () => {
  renderAt('/settings', { '/api/auth/me': ALICE, '/api/settings': () => jsonResponse(500, {}) })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect((await screen.findByRole('alert')).textContent).toBe('Die Einstellungen konnten nicht geladen werden.')
})

test('tells other users in German that only admins can change the settings', async () => {
  renderAt('/settings', { '/api/auth/me': BOB, '/api/settings': OFF })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(await screen.findByText('Nur Admins können die Einstellungen ändern.')).toBeDefined()
})
