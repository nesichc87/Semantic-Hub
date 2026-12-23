import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { ALICE, BOB, callsTo, jsonResponse, renderAt, requestsTo, requestTo } from '../test-utils'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  localStorage.clear()
})

const REJECTED = {
  id: 'ucum',
  type: 'table',
  config: { id: 'ucum', prefix: 'ucum:' },
  prefixes: ['ucum:'],
  status: 'rejected',
  status_reason: 'Duplicate of units',
  license: 'UCUM License 1.1',
  created_at: '2026-12-01T10:00:00Z',
  updated_at: '2026-12-02T09:30:00Z',
  proposed_by: 'bob',
}

const ACTIVE = { ...REJECTED, status: 'active', status_reason: null, license: null, proposed_by: null }

/** Text next to a term of the details list. */
function field(term: string): string | null | undefined {
  return screen.getByText(term, { selector: 'dt' }).nextElementSibling?.textContent
}

test('shows the details of a source', async () => {
  renderAt('/sources/ucum', { '/api/sources/ucum': () => jsonResponse(200, REJECTED) })
  expect(screen.getByRole('heading', { level: 2, name: 'Source ucum' })).toBeDefined()
  await screen.findByText('Type', { selector: 'dt' })
  expect(field('Type')).toBe('table')
  expect(field('Prefixes')).toBe('ucum:')
  expect(field('Status')).toBe('rejected')
  expect(field('Status reason')).toBe('Duplicate of units')
  expect(field('License')).toBe('UCUM License 1.1')
  expect(field('Proposed by')).toBe('bob')
  expect(field('Created')).toBe('2026-12-01T10:00:00Z')
  expect(field('Updated')).toBe('2026-12-02T09:30:00Z')
  const config = screen.getByText('Configuration').closest('details')
  expect(config).not.toBeNull()
  expect(within(config!).getByText(/"prefix": "ucum:"/)).toBeDefined()
})

test('leaves out reason and proposer when the API does not send them', async () => {
  renderAt('/sources/ucum', { '/api/sources/ucum': () => jsonResponse(200, ACTIVE) })
  await screen.findByText('Type', { selector: 'dt' })
  expect(screen.queryByText('Status reason', { selector: 'dt' })).toBeNull()
  expect(screen.queryByText('Proposed by', { selector: 'dt' })).toBeNull()
  expect(field('License')).toBe('–')
})

test('says so when the source is unknown or hidden', async () => {
  renderAt('/sources/ucum')
  expect(await screen.findByText('Source not found.')).toBeDefined()
})

test('reports when the source cannot be loaded', async () => {
  renderAt('/sources/ucum', { '/api/sources/ucum': () => jsonResponse(500, {}) })
  expect((await screen.findByRole('alert')).textContent).toBe('The source could not be loaded.')
})

const LOADS = [
  {
    started_at: '2026-12-02T09:30:00Z',
    finished_at: '2026-12-02T09:30:05Z',
    outcome: 'ok',
    message: null,
    from_cache: true,
  },
  {
    started_at: '2026-12-01T10:00:00Z',
    finished_at: '2026-12-01T10:00:09Z',
    outcome: 'error',
    message: 'Timeout',
    from_cache: false,
  },
]

test('shows the latest load attempts to admins', async () => {
  renderAt('/sources/ucum', {
    '/api/auth/me': ALICE,
    '/api/sources/ucum': () => jsonResponse(200, { ...ACTIVE, loads: LOADS }),
  })
  expect(await screen.findByRole('heading', { level: 3, name: 'Load attempts' })).toBeDefined()
  const rows = within(screen.getByRole('table')).getAllByRole('row')
  expect(rows).toHaveLength(3)
  const cells = (row: HTMLElement) => within(row).getAllByRole('cell').map((cell) => cell.textContent)
  expect(cells(rows[1])).toEqual(['2026-12-02T09:30:00Z', '2026-12-02T09:30:05Z', 'ok', '–', 'yes'])
  expect(cells(rows[2])).toEqual(['2026-12-01T10:00:00Z', '2026-12-01T10:00:09Z', 'error', 'Timeout', 'no'])
})

test('says so when there are no load attempts yet', async () => {
  renderAt('/sources/ucum', {
    '/api/auth/me': ALICE,
    '/api/sources/ucum': () => jsonResponse(200, { ...ACTIVE, loads: [] }),
  })
  expect(await screen.findByText('No load attempts yet.')).toBeDefined()
  expect(screen.queryByRole('table')).toBeNull()
})

test('shows no load attempts when the API does not send them', async () => {
  renderAt('/sources/ucum', { '/api/sources/ucum': () => jsonResponse(200, { ...ACTIVE, loads: null }) })
  await screen.findByText('Type', { selector: 'dt' })
  expect(screen.queryByRole('heading', { level: 3 })).toBeNull()
  expect(screen.queryByText('No load attempts yet.')).toBeNull()
})

const PROPOSED = { ...REJECTED, status: 'proposed', status_reason: null, license: 'MIT', loads: [] }

/** Render the page for `user` with the given source. */
function renderSource(user: () => Response, source: object, responses: Record<string, () => Response> = {}) {
  renderAt('/sources/ucum', {
    '/api/auth/me': user,
    '/api/sources/ucum': () => jsonResponse(200, source),
    ...responses,
  })
}

test('offers admins to approve a proposed source with its license', async () => {
  renderSource(ALICE, PROPOSED)
  const license = (await screen.findByRole('textbox', { name: 'License' })) as HTMLInputElement
  expect(screen.getByRole('heading', { level: 3, name: 'Approve' })).toBeDefined()
  expect(license.value).toBe('MIT')
  expect(license.required).toBe(true)
  expect((screen.getByRole('button', { name: 'Approve' }) as HTMLButtonElement).disabled).toBe(false)
})

test('offers admins to approve a disabled source again', async () => {
  renderSource(ALICE, { ...PROPOSED, status: 'disabled' })
  expect(await screen.findByRole('button', { name: 'Approve' })).toBeDefined()
})

test('does not offer approving to other users', async () => {
  renderSource(BOB, { ...PROPOSED, loads: null })
  await screen.findByText('Type', { selector: 'dt' })
  expect(screen.queryByRole('button', { name: 'Approve' })).toBeNull()
})

test('does not offer approving an active source', async () => {
  renderSource(ALICE, { ...ACTIVE, loads: [] })
  await screen.findByText('Type', { selector: 'dt' })
  expect(screen.queryByRole('button', { name: 'Approve' })).toBeNull()
})

test('needs a license to approve', async () => {
  renderSource(ALICE, { ...PROPOSED, license: null })
  const license = await screen.findByRole('textbox', { name: 'License' })
  const button = screen.getByRole('button', { name: 'Approve' }) as HTMLButtonElement
  expect(button.disabled).toBe(true)
  fireEvent.change(license, { target: { value: 'MIT' } })
  expect(button.disabled).toBe(false)
})

test('approves with the confirmed license and shows the new status', async () => {
  let approved = false
  renderAt('/sources/ucum', {
    '/api/auth/me': ALICE,
    '/api/sources/ucum': () => jsonResponse(200, approved ? { ...PROPOSED, status: 'approved' } : PROPOSED),
    '/api/sources/ucum/approve': () => {
      approved = true
      return jsonResponse(202, { ...PROPOSED, status: 'approved' })
    },
  })
  fireEvent.change(await screen.findByRole('textbox', { name: 'License' }), {
    target: { value: ' CC BY 4.0 ' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Approve' }))
  expect((await screen.findByRole('status')).textContent).toBe(
    'The source was approved and queued for loading.',
  )
  await waitFor(() => expect(field('Status')).toBe('approved'))
  const init = requestTo('/api/sources/ucum/approve')
  expect(init?.method).toBe('POST')
  expect(JSON.parse(String(init?.body))).toEqual({ license: 'CC BY 4.0' })
  expect(callsTo('/api/sources/ucum')).toBe(2)
  expect(screen.queryByRole('button', { name: 'Approve' })).toBeNull()
})

test('reports a failed approval', async () => {
  renderSource(ALICE, PROPOSED, {
    '/api/sources/ucum/approve': () => jsonResponse(409, { detail: 'Status change not allowed' }),
  })
  fireEvent.click(await screen.findByRole('button', { name: 'Approve' }))
  expect((await screen.findByRole('alert')).textContent).toBe(
    'The approval failed: Status change not allowed',
  )
})


test('offers admins to reject a proposed source with a reason', async () => {
  renderSource(ALICE, PROPOSED)
  const reason = (await screen.findByRole('textbox', { name: 'Reason' })) as HTMLInputElement
  expect(screen.getByRole('heading', { level: 3, name: 'Reject' })).toBeDefined()
  expect(reason.value).toBe('')
  const button = screen.getByRole('button', { name: 'Reject' }) as HTMLButtonElement
  expect(button.disabled).toBe(true)
  fireEvent.change(reason, { target: { value: 'Duplicate' } })
  expect(button.disabled).toBe(false)
})

test('does not offer rejecting a disabled source', async () => {
  renderSource(ALICE, { ...PROPOSED, status: 'disabled' })
  await screen.findByRole('button', { name: 'Approve' })
  expect(screen.queryByRole('button', { name: 'Reject' })).toBeNull()
})

test('does not offer rejecting to other users', async () => {
  renderSource(BOB, { ...PROPOSED, loads: null })
  await screen.findByText('Type', { selector: 'dt' })
  expect(screen.queryByRole('button', { name: 'Reject' })).toBeNull()
})

test('rejects with the given reason and shows the new status', async () => {
  let rejected = false
  renderAt('/sources/ucum', {
    '/api/auth/me': ALICE,
    '/api/sources/ucum': () =>
      jsonResponse(200, rejected ? { ...PROPOSED, status: 'rejected', status_reason: 'Duplicate' } : PROPOSED),
    '/api/sources/ucum/reject': () => {
      rejected = true
      return jsonResponse(200, { ...PROPOSED, status: 'rejected', status_reason: 'Duplicate' })
    },
  })
  fireEvent.change(await screen.findByRole('textbox', { name: 'Reason' }), {
    target: { value: ' Duplicate ' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Reject' }))
  expect((await screen.findByRole('status')).textContent).toBe('The source was rejected.')
  await waitFor(() => expect(field('Status')).toBe('rejected'))
  expect(field('Status reason')).toBe('Duplicate')
  const init = requestTo('/api/sources/ucum/reject')
  expect(init?.method).toBe('POST')
  expect(JSON.parse(String(init?.body))).toEqual({ reason: 'Duplicate' })
  expect(screen.queryByRole('button', { name: 'Reject' })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Approve' })).toBeNull()
})

test('reports a failed rejection', async () => {
  renderSource(ALICE, PROPOSED, {
    '/api/sources/ucum/reject': () => jsonResponse(409, { detail: 'Status change not allowed' }),
  })
  fireEvent.change(await screen.findByRole('textbox', { name: 'Reason' }), {
    target: { value: 'Duplicate' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Reject' }))
  expect((await screen.findByRole('alert')).textContent).toBe(
    'The rejection failed: Status change not allowed',
  )
})


test('offers admins to reload and disable an active source', async () => {
  renderSource(ALICE, { ...ACTIVE, loads: [] })
  expect(await screen.findByRole('heading', { level: 3, name: 'Maintenance' })).toBeDefined()
  expect(screen.getByRole('button', { name: 'Reload' })).toBeDefined()
  expect(screen.getByRole('button', { name: 'Disable' })).toBeDefined()
})

test('offers only disabling for an approved source', async () => {
  renderSource(ALICE, { ...PROPOSED, status: 'approved' })
  expect(await screen.findByRole('button', { name: 'Disable' })).toBeDefined()
  expect(screen.queryByRole('button', { name: 'Reload' })).toBeNull()
})

test('offers no maintenance for a proposed source', async () => {
  renderSource(ALICE, PROPOSED)
  await screen.findByRole('button', { name: 'Approve' })
  expect(screen.queryByRole('heading', { level: 3, name: 'Maintenance' })).toBeNull()
})

test('offers no maintenance to other users', async () => {
  renderSource(BOB, { ...ACTIVE, loads: null })
  await screen.findByText('Type', { selector: 'dt' })
  expect(screen.queryByRole('heading', { level: 3, name: 'Maintenance' })).toBeNull()
})

test('reloads a source and loads its details again', async () => {
  renderSource(ALICE, { ...ACTIVE, loads: [] }, {
    '/api/sources/ucum/reload': () => jsonResponse(202, ACTIVE),
  })
  fireEvent.click(await screen.findByRole('button', { name: 'Reload' }))
  expect((await screen.findByRole('status')).textContent).toBe(
    'The source was queued for loading again.',
  )
  expect(requestTo('/api/sources/ucum/reload')?.method).toBe('POST')
  await waitFor(() => expect(callsTo('/api/sources/ucum')).toBe(2))
})

test('disables a source and shows the new status', async () => {
  let disabled = false
  renderAt('/sources/ucum', {
    '/api/auth/me': ALICE,
    '/api/sources/ucum': () => jsonResponse(200, { ...ACTIVE, status: disabled ? 'disabled' : 'active', loads: [] }),
    '/api/sources/ucum/disable': () => {
      disabled = true
      return jsonResponse(200, { ...ACTIVE, status: 'disabled' })
    },
  })
  fireEvent.click(await screen.findByRole('button', { name: 'Disable' }))
  expect((await screen.findByRole('status')).textContent).toBe('The source was disabled.')
  await waitFor(() => expect(field('Status')).toBe('disabled'))
  expect(requestTo('/api/sources/ucum/disable')?.method).toBe('POST')
  expect(screen.queryByRole('heading', { level: 3, name: 'Maintenance' })).toBeNull()
  expect(screen.getByRole('button', { name: 'Approve' })).toBeDefined()
})

test('reports a failed reload', async () => {
  renderSource(ALICE, { ...ACTIVE, loads: [] }, {
    '/api/sources/ucum/reload': () =>
      jsonResponse(409, { detail: "Source 'ucum' cannot be loaded in status loading" }),
  })
  fireEvent.click(await screen.findByRole('button', { name: 'Reload' }))
  expect((await screen.findByRole('alert')).textContent).toBe(
    "The reload failed: Source 'ucum' cannot be loaded in status loading",
  )
})

test('shows the details of a source in German', async () => {
  renderAt('/sources/ucum', { '/api/sources/ucum': () => jsonResponse(200, REJECTED) })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(screen.getByRole('heading', { level: 2, name: 'Quelle ucum' })).toBeDefined()
  expect(screen.getByText('Wird geladen …')).toBeDefined()
  await screen.findByText('Typ', { selector: 'dt' })
  expect(field('Typ')).toBe('table')
  expect(field('Präfixe')).toBe('ucum:')
  expect(field('Status')).toBe('rejected')
  expect(field('Statusgrund')).toBe('Duplicate of units')
  expect(field('Lizenz')).toBe('UCUM License 1.1')
  expect(field('Vorgeschlagen von')).toBe('bob')
  expect(field('Angelegt')).toBe('2026-12-01T10:00:00Z')
  expect(field('Geändert')).toBe('2026-12-02T09:30:00Z')
  expect(screen.getByText('Konfiguration').closest('details')).not.toBeNull()
})

test('shows the load attempts in German', async () => {
  renderAt('/sources/ucum', {
    '/api/auth/me': ALICE,
    '/api/sources/ucum': () => jsonResponse(200, { ...ACTIVE, loads: LOADS }),
  })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(await screen.findByRole('heading', { level: 3, name: 'Ladeversuche' })).toBeDefined()
  const table = screen.getByRole('table')
  const headers = within(table).getAllByRole('columnheader').map((header) => header.textContent)
  expect(headers).toEqual(['Begonnen', 'Beendet', 'Ergebnis', 'Meldung', 'Aus dem Cache'])
  const rows = within(table).getAllByRole('row')
  expect(within(rows[1]).getAllByRole('cell')[4].textContent).toBe('ja')
  expect(within(rows[2]).getAllByRole('cell')[4].textContent).toBe('nein')
})

test('says in German when there are no load attempts yet', async () => {
  renderAt('/sources/ucum', {
    '/api/auth/me': ALICE,
    '/api/sources/ucum': () => jsonResponse(200, { ...ACTIVE, loads: [] }),
  })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(await screen.findByText('Noch keine Ladeversuche.')).toBeDefined()
})

test('says in German when the source is unknown or hidden', async () => {
  renderAt('/sources/ucum')
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(await screen.findByText('Quelle nicht gefunden.')).toBeDefined()
})

test('reports in German when the source cannot be loaded', async () => {
  renderAt('/sources/ucum', { '/api/sources/ucum': () => jsonResponse(500, {}) })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect((await screen.findByRole('alert')).textContent).toBe('Die Quelle konnte nicht geladen werden.')
})

test('offers approving and rejecting in German', async () => {
  renderSource(ALICE, PROPOSED)
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(await screen.findByRole('heading', { level: 3, name: 'Freigeben' })).toBeDefined()
  expect((screen.getByRole('textbox', { name: 'Lizenz' }) as HTMLInputElement).value).toBe('MIT')
  expect(screen.getByRole('button', { name: 'Freigeben' })).toBeDefined()
  expect(screen.getByRole('heading', { level: 3, name: 'Ablehnen' })).toBeDefined()
  expect(screen.getByRole('textbox', { name: 'Begründung' })).toBeDefined()
  expect(screen.getByRole('button', { name: 'Ablehnen' })).toBeDefined()
})

test('approves in German', async () => {
  renderSource(ALICE, PROPOSED, {
    '/api/sources/ucum/approve': () => jsonResponse(202, { ...PROPOSED, status: 'approved' }),
  })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Freigeben' }))
  expect((await screen.findByRole('status')).textContent).toBe(
    'Die Quelle wurde freigegeben und zum Laden eingereiht.',
  )
})

test('reports a failed approval in German', async () => {
  renderSource(ALICE, PROPOSED, {
    '/api/sources/ucum/approve': () => jsonResponse(409, { detail: 'Status change not allowed' }),
  })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Freigeben' }))
  expect((await screen.findByRole('alert')).textContent).toBe(
    'Die Freigabe ist fehlgeschlagen: Status change not allowed',
  )
})

test('says in German that only admins can change sources', async () => {
  renderSource(ALICE, PROPOSED, {
    '/api/sources/ucum/approve': () => jsonResponse(403, { detail: 'Admin role required' }),
  })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Freigeben' }))
  expect((await screen.findByRole('alert')).textContent).toBe('Nur Admins können Quellen ändern.')
})

test('reports in German when the server cannot be reached during approval', async () => {
  renderSource(ALICE, PROPOSED, {
    '/api/sources/ucum/approve': () => {
      throw new TypeError('Failed to fetch')
    },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Freigeben' }))
  expect((await screen.findByRole('alert')).textContent).toBe(
    'Die Freigabe ist fehlgeschlagen: Der Server ist nicht erreichbar.',
  )
})

test('rejects in German', async () => {
  renderSource(ALICE, PROPOSED, {
    '/api/sources/ucum/reject': () => jsonResponse(200, { ...PROPOSED, status: 'rejected', status_reason: 'Duplicate' }),
  })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  fireEvent.change(await screen.findByRole('textbox', { name: 'Begründung' }), {
    target: { value: 'Duplicate' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Ablehnen' }))
  expect((await screen.findByRole('status')).textContent).toBe('Die Quelle wurde abgelehnt.')
})

test('reports a failed rejection in German', async () => {
  renderSource(ALICE, PROPOSED, {
    '/api/sources/ucum/reject': () => jsonResponse(409, { detail: 'Status change not allowed' }),
  })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  fireEvent.change(await screen.findByRole('textbox', { name: 'Begründung' }), {
    target: { value: 'Duplicate' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Ablehnen' }))
  expect((await screen.findByRole('alert')).textContent).toBe(
    'Die Ablehnung ist fehlgeschlagen: Status change not allowed',
  )
})

test('offers the maintenance in German', async () => {
  renderSource(ALICE, { ...ACTIVE, loads: [] })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(await screen.findByRole('heading', { level: 3, name: 'Wartung' })).toBeDefined()
  expect(screen.getByRole('button', { name: 'Neu laden' })).toBeDefined()
  expect(screen.getByRole('button', { name: 'Deaktivieren' })).toBeDefined()
})

test('reloads in German', async () => {
  renderSource(ALICE, { ...ACTIVE, loads: [] }, {
    '/api/sources/ucum/reload': () => jsonResponse(202, ACTIVE),
  })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Neu laden' }))
  expect((await screen.findByRole('status')).textContent).toBe(
    'Die Quelle wurde erneut zum Laden eingereiht.',
  )
})

test('reports a failed reload in German', async () => {
  renderSource(ALICE, { ...ACTIVE, loads: [] }, {
    '/api/sources/ucum/reload': () =>
      jsonResponse(409, { detail: "Source 'ucum' cannot be loaded in status loading" }),
  })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Neu laden' }))
  expect((await screen.findByRole('alert')).textContent).toBe(
    "Das Neuladen ist fehlgeschlagen: Source 'ucum' cannot be loaded in status loading",
  )
})

test('disables in German', async () => {
  renderSource(ALICE, { ...ACTIVE, loads: [] }, {
    '/api/sources/ucum/disable': () => jsonResponse(200, { ...ACTIVE, status: 'disabled' }),
  })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Deaktivieren' }))
  expect((await screen.findByRole('status')).textContent).toBe('Die Quelle wurde deaktiviert.')
})

test('reports a failed disabling in German', async () => {
  renderSource(ALICE, { ...ACTIVE, loads: [] }, {
    '/api/sources/ucum/disable': () => jsonResponse(500, { detail: 'Internal Server Error' }),
  })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Deaktivieren' }))
  expect((await screen.findByRole('alert')).textContent).toBe(
    'Das Deaktivieren ist fehlgeschlagen (Status 500).',
  )
})

const DUPLICATE = "Location 'https://data.example/ucum.csv' is already used by source 'units'"

/** Renders a proposed source whose first approval is refused because of the same location. */
function renderDuplicateApproval() {
  let calls = 0
  let approved = false
  renderAt('/sources/ucum', {
    '/api/auth/me': ALICE,
    '/api/sources/ucum': () => jsonResponse(200, approved ? { ...PROPOSED, status: 'approved' } : PROPOSED),
    '/api/sources/ucum/approve': () => {
      calls += 1
      if (calls === 1) {
        return jsonResponse(409, { detail: { message: 'Same location', duplicates: [DUPLICATE] } })
      }
      approved = true
      return jsonResponse(202, { ...PROPOSED, status: 'approved' })
    },
  })
}

test('asks to confirm an approval when another source uses the same location', async () => {
  renderDuplicateApproval()
  fireEvent.click(await screen.findByRole('button', { name: 'Approve' }))

  expect((await screen.findByRole('alert')).textContent).toBe(
    `Another source uses the same location:${DUPLICATE}`,
  )
  const button = screen.getByRole('button', { name: 'Approve' }) as HTMLButtonElement
  expect(button.disabled).toBe(true)
  fireEvent.click(screen.getByRole('checkbox', { name: 'Use the same location anyway' }))
  expect(button.disabled).toBe(false)
  fireEvent.click(button)

  expect((await screen.findByRole('status')).textContent).toBe(
    'The source was approved and queued for loading.',
  )
  expect(requestsTo('/api/sources/ucum/approve').map((init) => JSON.parse(String(init?.body)))).toEqual([
    { license: 'MIT' },
    { license: 'MIT', confirm_duplicate: true },
  ])
})

test('asks in German to confirm an approval with a used location', async () => {
  renderDuplicateApproval()
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Freigeben' }))

  expect((await screen.findByRole('alert')).textContent).toBe(
    `Eine andere Quelle nutzt denselben Ort:${DUPLICATE}`,
  )
  expect(screen.getByRole('checkbox', { name: 'Gleichen Ort trotzdem verwenden' })).toBeDefined()
})

const DISABLED = { ...PROPOSED, status: 'disabled' }

/** Render a source; GET answers with it, DELETE (the same address) with `answer`. */
function renderDeletable(answer: () => Response, source: object = DISABLED) {
  let calls = 0
  renderAt('/sources/ucum', {
    '/api/auth/me': ALICE,
    '/api/sources/ucum': () => (calls++ === 0 ? jsonResponse(200, source) : answer()),
  })
}

const noContent = () => new Response(null, { status: 204 })

test('asks before deleting a disabled source', async () => {
  renderDeletable(noContent)
  fireEvent.click(await screen.findByRole('button', { name: 'Delete' }))
  expect(screen.getByText(/^Delete the source ucum permanently\?/)).toBeDefined()
  expect(screen.queryByRole('button', { name: 'Delete' })).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
  expect(screen.getByRole('button', { name: 'Delete' })).toBeDefined()
  expect(callsTo('/api/sources/ucum')).toBe(1)
})

test('deletes a source after the confirmation and links to the list', async () => {
  renderDeletable(noContent)
  fireEvent.click(await screen.findByRole('button', { name: 'Delete' }))
  fireEvent.click(screen.getByRole('button', { name: 'Delete permanently' }))
  expect((await screen.findByRole('status')).textContent).toBe('The source ucum was deleted.')
  expect(requestsTo('/api/sources/ucum').map((init) => init?.method ?? 'GET')).toEqual(['GET', 'DELETE'])
  expect(screen.queryByText('Type', { selector: 'dt' })).toBeNull()
  expect(screen.queryByText('Source not found.')).toBeNull()
  expect(screen.getByRole('link', { name: 'Back to the sources' }).getAttribute('href')).toBe('/sources')
})

test('offers deleting a rejected source', async () => {
  renderSource(ALICE, { ...REJECTED, loads: [] })
  expect(await screen.findByRole('button', { name: 'Delete' })).toBeDefined()
})

test.each(['proposed', 'approved', 'loading', 'active', 'error'])(
  'does not offer deleting a source with the status %s',
  async (status) => {
    renderSource(ALICE, { ...PROPOSED, status })
    await screen.findByText('Type', { selector: 'dt' })
    expect(screen.queryByRole('button', { name: 'Delete' })).toBeNull()
  },
)

test('does not offer deleting to other users', async () => {
  renderSource(BOB, { ...REJECTED, loads: null })
  await screen.findByText('Type', { selector: 'dt' })
  expect(screen.queryByRole('button', { name: 'Delete' })).toBeNull()
})

test('says that an active source has to be disabled before it can be deleted', async () => {
  renderSource(ALICE, { ...ACTIVE, loads: [] })
  expect(await screen.findByText('To delete the source, disable it first.')).toBeDefined()
})

test.each([409, 500])('reports a failed deletion (%i) and keeps the source', async (status) => {
  renderDeletable(() => jsonResponse(status, { detail: 'the source was not deleted' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Delete' }))
  fireEvent.click(screen.getByRole('button', { name: 'Delete permanently' }))
  expect((await screen.findByRole('alert')).textContent).toBe(
    'The deletion failed: the source was not deleted',
  )
  expect(field('Status')).toBe('disabled')
})

test('deletes in German', async () => {
  renderDeletable(noContent)
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Löschen' }))
  expect(screen.getByText(/^Die Quelle ucum endgültig löschen\?/)).toBeDefined()
  expect(screen.getByRole('button', { name: 'Abbrechen' })).toBeDefined()
  fireEvent.click(screen.getByRole('button', { name: 'Endgültig löschen' }))
  expect((await screen.findByRole('status')).textContent).toBe('Die Quelle ucum wurde gelöscht.')
  expect(screen.getByRole('link', { name: 'Zurück zu den Quellen' })).toBeDefined()
})
