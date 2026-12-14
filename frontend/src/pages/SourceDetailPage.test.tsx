import { cleanup, screen, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { ALICE, jsonResponse, renderAt } from '../test-utils'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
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
