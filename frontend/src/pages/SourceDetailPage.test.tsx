import { cleanup, screen, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { jsonResponse, renderAt } from '../test-utils'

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
