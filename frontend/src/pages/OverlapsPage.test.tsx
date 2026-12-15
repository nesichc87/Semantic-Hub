import { cleanup, screen, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { ALICE, BOB, callsTo, jsonResponse, renderAt } from '../test-utils'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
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