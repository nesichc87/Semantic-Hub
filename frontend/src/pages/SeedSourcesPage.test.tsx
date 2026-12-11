import { cleanup, screen, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { ALICE, BOB, callsTo, jsonResponse, renderAt } from '../test-utils'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const ALPHA = {
  id: 'alpha',
  description: 'Alpha vocabulary',
  license: 'CC BY 4.0',
  entry: { type: 'rdf', config: {} },
  in_catalog: false,
}

const BETA = {
  id: 'beta',
  description: 'Beta schema',
  license: 'MIT',
  entry: { type: 'xsd', config: {} },
  in_catalog: true,
}

const SEEDS = () => jsonResponse(200, [ALPHA, BETA])

test('lists the seed sources for admins', async () => {
  renderAt('/seed-sources', { '/api/auth/me': ALICE, '/api/seed-sources': SEEDS })
  expect(screen.getByRole('heading', { level: 2, name: 'Seed sources' })).toBeDefined()
  const table = await screen.findByRole('table')
  const rows = within(table).getAllByRole('row')
  expect(rows).toHaveLength(3)
  const alpha = within(rows[1]).getAllByRole('cell').map((cell) => cell.textContent)
  expect(alpha.slice(0, 3)).toEqual(['alpha', 'Alpha vocabulary', 'CC BY 4.0'])
  expect(within(rows[2]).getAllByRole('cell')[3].textContent).toBe('In catalog')
})

test('tells other users that only admins can use the page', async () => {
  renderAt('/seed-sources', { '/api/auth/me': BOB, '/api/seed-sources': SEEDS })
  expect(await screen.findByText('Only admins can activate seed sources.')).toBeDefined()
  expect(callsTo('/api/seed-sources')).toBe(0)
})

test('says so when no seed sources are shipped', async () => {
  renderAt('/seed-sources', {
    '/api/auth/me': ALICE,
    '/api/seed-sources': () => jsonResponse(200, []),
  })
  expect(
    await screen.findByText('No seed sources are shipped with this installation.'),
  ).toBeDefined()
})

test('reports when the seed list cannot be loaded', async () => {
  renderAt('/seed-sources', {
    '/api/auth/me': ALICE,
    '/api/seed-sources': () => jsonResponse(503, { detail: 'Seed list is unavailable' }),
  })
  expect((await screen.findByRole('alert')).textContent).toBe('The seed list could not be loaded.')
})