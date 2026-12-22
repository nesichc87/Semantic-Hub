import { cleanup, fireEvent, screen, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { ALICE, BOB, callsTo, jsonResponse, renderAt } from '../test-utils'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  localStorage.clear()
})

const REPORT = {
  confirmed: [{ source_a: 'qudt2', a: 'qudt2:M', source_b: 'ucum', b: 'ucum:m' }],
  external: [{ namespace: 'http://example.org/units/', references: 2 }],
  candidates: [{ name: 'gram', source_a: 'qudt2', a: 'qudt2:GM', source_b: 'ucum', b: 'ucum:g' }],
  skipped: [{ source: 'kbl', reason: 'unsupported' }],
}

const EMPTY = { confirmed: [], external: [], candidates: [], skipped: [] }

/** Texts of the cells in the first body row of the table with the given caption. */
function firstRow(caption: string): (string | null)[] {
  const rows = within(screen.getByRole('table', { name: caption })).getAllByRole('row')
  return within(rows[1]).getAllByRole('cell').map((cell) => cell.textContent)
}

test('shows the overlap report of all sources to admins', async () => {
  renderAt('/overlaps', { '/api/auth/me': ALICE, '/api/overlaps': () => jsonResponse(200, REPORT) })
  expect(screen.getByRole('heading', { level: 2, name: 'Overlaps' })).toBeDefined()
  await screen.findByRole('table', { name: 'Confirmed overlaps' })
  expect(firstRow('Confirmed overlaps')).toEqual(['qudt2', 'qudt2:M', 'ucum', 'ucum:m'])
  expect(firstRow('Candidates')).toEqual(['gram', 'qudt2', 'qudt2:GM', 'ucum', 'ucum:g'])
  expect(firstRow('External namespaces')).toEqual(['http://example.org/units/', '2'])
  expect(screen.getByText('kbl: unsupported')).toBeDefined()
})

test('says when no overlaps were found', async () => {
  renderAt('/overlaps', { '/api/auth/me': ALICE, '/api/overlaps': () => jsonResponse(200, EMPTY) })
  expect(await screen.findByText('No overlaps found.')).toBeDefined()
})

test('shows that the overlaps are being checked', async () => {
  renderAt('/overlaps', {
    '/api/auth/me': ALICE,
    '/api/overlaps': () => new Promise<Response>(() => undefined) as unknown as Response,
  })
  expect(await screen.findByText('Checking overlaps…')).toBeDefined()
})

test('reports when the overlap report cannot be loaded', async () => {
  renderAt('/overlaps', { '/api/auth/me': ALICE, '/api/overlaps': () => jsonResponse(500, {}) })
  expect((await screen.findByRole('alert')).textContent).toBe('The overlap report could not be loaded.')
})

test('tells other users that only admins can see the report', async () => {
  renderAt('/overlaps', { '/api/auth/me': BOB, '/api/overlaps': () => jsonResponse(200, REPORT) })
  expect(await screen.findByText('Only admins can see the overlap report.')).toBeDefined()
  expect(callsTo('/api/overlaps')).toBe(0)
})

/** Answers in the given order, one per request. */
function inTurn(...answers: (() => Response)[]): () => Response {
  let calls = 0
  return () => answers[calls++]()
}

test('checks the overlaps again on request', async () => {
  renderAt('/overlaps', {
    '/api/auth/me': ALICE,
    '/api/overlaps': inTurn(
      () => jsonResponse(200, REPORT),
      () => jsonResponse(200, EMPTY),
    ),
  })
  fireEvent.click(await screen.findByRole('button', { name: 'Check again' }))
  expect(await screen.findByText('No overlaps found.')).toBeDefined()
  expect(callsTo('/api/overlaps')).toBe(2)
})

test('keeps the report and blocks checking again while the overlaps are checked', async () => {
  renderAt('/overlaps', {
    '/api/auth/me': ALICE,
    '/api/overlaps': inTurn(
      () => jsonResponse(200, REPORT),
      () => new Promise<Response>(() => undefined) as unknown as Response,
    ),
  })
  const button = (await screen.findByRole('button', { name: 'Check again' })) as HTMLButtonElement
  fireEvent.click(button)
  expect(await screen.findByText('Checking overlaps…')).toBeDefined()
  expect(button.disabled).toBe(true)
  expect(screen.getByRole('table', { name: 'Confirmed overlaps' })).toBeDefined()
})

test('offers checking again after a failure', async () => {
  renderAt('/overlaps', {
    '/api/auth/me': ALICE,
    '/api/overlaps': inTurn(
      () => jsonResponse(500, {}),
      () => jsonResponse(200, REPORT),
    ),
  })
  await screen.findByRole('alert')
  fireEvent.click(screen.getByRole('button', { name: 'Check again' }))
  expect(await screen.findByRole('table', { name: 'Confirmed overlaps' })).toBeDefined()
  expect(screen.queryByRole('alert')).toBeNull()
})

/** Texts of the column headers of the table with the given caption. */
function headers(caption: string): (string | null)[] {
  const table = screen.getByRole('table', { name: caption })
  return within(table).getAllByRole('columnheader').map((header) => header.textContent)
}

test('shows the overlap report in German', async () => {
  renderAt('/overlaps', { '/api/auth/me': ALICE, '/api/overlaps': () => jsonResponse(200, REPORT) })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(screen.getByRole('heading', { level: 2, name: 'Überschneidungen' })).toBeDefined()
  await screen.findByRole('table', { name: 'Bestätigte Überschneidungen' })
  expect(headers('Bestätigte Überschneidungen')).toEqual(['Quelle', 'Begriff', 'Andere Quelle', 'Anderer Begriff'])
  expect(headers('Kandidaten')).toEqual(['Name', 'Quelle', 'Begriff', 'Andere Quelle', 'Anderer Begriff'])
  expect(headers('Externe Namensräume')).toEqual(['Namensraum', 'Verweise'])
  expect(within(screen.getByRole('list', { name: 'Nicht verglichen' })).getByText('kbl: unsupported')).toBeDefined()
  expect(screen.getByRole('button', { name: 'Erneut prüfen' })).toBeDefined()
})

test('counts the candidates that are not listed in German', async () => {
  const candidates = Array.from({ length: 21 }, (_, index) => ({
    name: `unit ${index}`,
    source_a: 'qudt2',
    a: `qudt2:U${index}`,
    source_b: 'ucum',
    b: `ucum:u${index}`,
  }))
  renderAt('/overlaps', {
    '/api/auth/me': ALICE,
    '/api/overlaps': () => jsonResponse(200, { ...EMPTY, candidates }),
  })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(await screen.findByText('und 1 weitere')).toBeDefined()
})

test('says in German when no overlaps were found', async () => {
  renderAt('/overlaps', { '/api/auth/me': ALICE, '/api/overlaps': () => jsonResponse(200, EMPTY) })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(await screen.findByText('Keine Überschneidungen gefunden.')).toBeDefined()
})

test('shows in German that the overlaps are being checked', async () => {
  renderAt('/overlaps', {
    '/api/auth/me': ALICE,
    '/api/overlaps': () => new Promise<Response>(() => undefined) as unknown as Response,
  })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(await screen.findByText('Überschneidungen werden geprüft …')).toBeDefined()
})

test('reports in German when the overlap report cannot be loaded', async () => {
  renderAt('/overlaps', { '/api/auth/me': ALICE, '/api/overlaps': () => jsonResponse(500, {}) })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect((await screen.findByRole('alert')).textContent).toBe(
    'Der Überschneidungsbericht konnte nicht geladen werden.',
  )
})

test('tells other users in German that only admins can see the report', async () => {
  renderAt('/overlaps', { '/api/auth/me': BOB, '/api/overlaps': () => jsonResponse(200, REPORT) })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(await screen.findByText('Nur Admins können den Überschneidungsbericht sehen.')).toBeDefined()
})

/** 21 pairs of other sources in front of the pairs of "si", so that these are not listed at first. */
const MANY = {
  confirmed: [
    { source_a: 'dppo', a: 'dppo:Unit', source_b: 'vec', b: 'vec:Unit' },
    { source_a: 'qudt', a: 'qudt:unit:A', source_b: 'si', b: 'si:ampere' },
  ],
  external: [{ namespace: 'http://example.org/units/', references: 2 }],
  candidates: [
    ...Array.from({ length: 21 }, (_, index) => ({
      name: `part ${index}`,
      source_a: 'kbl',
      a: `kbl:P${index}`,
      source_b: 'vec',
      b: `vec:P${index}`,
    })),
    { name: 'gram', source_a: 'qudt', a: 'qudt:unit:GM', source_b: 'si', b: 'si:gram' },
  ],
  skipped: [{ source: 'mock', reason: 'unsupported' }],
}

/** The select field for the source, once the report is shown. */
async function sourceFilter(label = 'Source'): Promise<HTMLSelectElement> {
  return (await screen.findByLabelText(label)) as HTMLSelectElement
}

test('offers every source that has overlaps as a filter', async () => {
  renderAt('/overlaps', { '/api/auth/me': ALICE, '/api/overlaps': () => jsonResponse(200, MANY) })
  const filter = await sourceFilter()
  expect(filter.value).toBe('')
  expect(Array.from(filter.options, (option) => option.text)).toEqual([
    'All sources',
    'dppo',
    'kbl',
    'qudt',
    'si',
    'vec',
  ])
})

test('lists only the overlaps of the chosen source, without a new request', async () => {
  renderAt('/overlaps', { '/api/auth/me': ALICE, '/api/overlaps': () => jsonResponse(200, MANY) })
  const filter = await sourceFilter()
  expect(screen.queryByText('si:gram')).toBeNull()
  fireEvent.change(filter, { target: { value: 'si' } })
  expect(firstRow('Confirmed overlaps')).toEqual(['si:ampere', 'qudt', 'qudt:unit:A'])
  expect(firstRow('Candidates')).toEqual(['gram', 'si:gram', 'qudt', 'qudt:unit:GM'])
  expect(screen.queryByText('kbl:P0')).toBeNull()
  expect(screen.queryByText('and 2 more')).toBeNull()
  expect(callsTo('/api/overlaps')).toBe(1)
})

test('shows external namespaces only for all sources', async () => {
  renderAt('/overlaps', { '/api/auth/me': ALICE, '/api/overlaps': () => jsonResponse(200, MANY) })
  const filter = await sourceFilter()
  fireEvent.change(filter, { target: { value: 'si' } })
  expect(screen.queryByRole('table', { name: 'External namespaces' })).toBeNull()
  fireEvent.change(filter, { target: { value: '' } })
  expect(screen.getByRole('table', { name: 'External namespaces' })).toBeDefined()
  expect(screen.getByText('and 2 more')).toBeDefined()
})

test('keeps the chosen source when the overlaps are checked again', async () => {
  const next = { ...MANY, confirmed: [{ source_a: 'qudt', a: 'qudt:unit:M', source_b: 'si', b: 'si:metre' }] }
  renderAt('/overlaps', {
    '/api/auth/me': ALICE,
    '/api/overlaps': inTurn(
      () => jsonResponse(200, MANY),
      () => jsonResponse(200, next),
    ),
  })
  fireEvent.change(await sourceFilter(), { target: { value: 'si' } })
  fireEvent.click(screen.getByRole('button', { name: 'Check again' }))
  await screen.findByText('si:metre')
  expect((await sourceFilter()).value).toBe('si')
  expect(firstRow('Confirmed overlaps')).toEqual(['si:metre', 'qudt', 'qudt:unit:M'])
})

test('shows all sources when the chosen source has no overlaps any more', async () => {
  renderAt('/overlaps', {
    '/api/auth/me': ALICE,
    '/api/overlaps': inTurn(
      () => jsonResponse(200, MANY),
      () => jsonResponse(200, REPORT),
    ),
  })
  fireEvent.change(await sourceFilter(), { target: { value: 'si' } })
  fireEvent.click(screen.getByRole('button', { name: 'Check again' }))
  await screen.findByText('qudt2:M')
  expect((await sourceFilter()).value).toBe('')
  expect(firstRow('Confirmed overlaps')).toEqual(['qudt2', 'qudt2:M', 'ucum', 'ucum:m'])
})

test('offers the source filter in German', async () => {
  renderAt('/overlaps', { '/api/auth/me': ALICE, '/api/overlaps': () => jsonResponse(200, MANY) })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  const filter = await sourceFilter('Quelle')
  expect(filter.options[0].text).toBe('Alle Quellen')
})
