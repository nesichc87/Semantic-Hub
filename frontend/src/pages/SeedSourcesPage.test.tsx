import { cleanup, fireEvent, screen, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { ALICE, BOB, callsTo, jsonResponse, renderAt, requestsTo, requestTo } from '../test-utils'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  localStorage.clear()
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


async function findRow(id: string): Promise<HTMLElement> {
  const table = await screen.findByRole('table')
  const row = within(table)
    .getAllByRole('row')
    .find((candidate) => within(candidate).queryByText(id) !== null)
  if (row === undefined) {
    throw new Error(`No row for ${id}`)
  }
  return row
}

test('enables activation only after the license is accepted', async () => {
  renderAt('/seed-sources', { '/api/auth/me': ALICE, '/api/seed-sources': SEEDS })
  const row = await findRow('alpha')
  const button = within(row).getByRole('button', { name: 'Activate' }) as HTMLButtonElement
  expect(button.disabled).toBe(true)
  fireEvent.click(within(row).getByRole('checkbox', { name: 'I accept the license' }))
  expect(button.disabled).toBe(false)
})

test('activates a seed source with the confirmed license', async () => {
  renderAt('/seed-sources', {
    '/api/auth/me': ALICE,
    '/api/seed-sources': SEEDS,
    '/api/seed-sources/alpha/activate': () => jsonResponse(202, { id: 'alpha', status: 'approved' }),
  })
  const row = await findRow('alpha')
  fireEvent.click(within(row).getByRole('checkbox', { name: 'I accept the license' }))
  fireEvent.click(within(row).getByRole('button', { name: 'Activate' }))
  expect(await screen.findByText('alpha was activated and is being loaded.')).toBeDefined()
  expect(within(row).getAllByRole('cell')[3].textContent).toBe('In catalog')
  const request = requestTo('/api/seed-sources/alpha/activate')
  expect(request?.method).toBe('POST')
  expect(JSON.parse(String(request?.body))).toEqual({ license_confirmed: true })
})

test('reports a seed source that is already in the catalog', async () => {
  renderAt('/seed-sources', {
    '/api/auth/me': ALICE,
    '/api/seed-sources': SEEDS,
    '/api/seed-sources/alpha/activate': () =>
      jsonResponse(409, { detail: 'Source alpha is already in the catalog' }),
  })
  const row = await findRow('alpha')
  fireEvent.click(within(row).getByRole('checkbox', { name: 'I accept the license' }))
  fireEvent.click(within(row).getByRole('button', { name: 'Activate' }))
  expect((await screen.findByRole('alert')).textContent).toBe('alpha is already in the catalog.')
})

test('lists the seed sources in German', async () => {
  renderAt('/seed-sources', { '/api/auth/me': ALICE, '/api/seed-sources': SEEDS })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(screen.getByRole('heading', { level: 2, name: 'Seed-Quellen' })).toBeDefined()
  const table = await screen.findByRole('table')
  const headers = within(table).getAllByRole('columnheader').map((header) => header.textContent)
  expect(headers).toEqual(['ID', 'Beschreibung', 'Lizenz', 'Status'])
  const row = await findRow('alpha')
  expect(within(row).getByRole('checkbox', { name: 'Ich akzeptiere die Lizenz' })).toBeDefined()
  expect(within(row).getByRole('button', { name: 'Aktivieren' })).toBeDefined()
  expect(within(await findRow('beta')).getAllByRole('cell')[3].textContent).toBe('Im Katalog')
})

test('tells other users in German that only admins can use the page', async () => {
  renderAt('/seed-sources', { '/api/auth/me': BOB, '/api/seed-sources': SEEDS })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(await screen.findByText('Nur Admins können Seed-Quellen aktivieren.')).toBeDefined()
})

test('says in German that no seed sources are shipped', async () => {
  renderAt('/seed-sources', {
    '/api/auth/me': ALICE,
    '/api/seed-sources': () => jsonResponse(200, []),
  })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(
    await screen.findByText('Mit dieser Installation werden keine Seed-Quellen mitgeliefert.'),
  ).toBeDefined()
})

test('reports in German when the seed list cannot be loaded', async () => {
  renderAt('/seed-sources', {
    '/api/auth/me': ALICE,
    '/api/seed-sources': () => jsonResponse(503, { detail: 'Seed list is unavailable' }),
  })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect((await screen.findByRole('alert')).textContent).toBe('Die Seed-Liste konnte nicht geladen werden.')
})

async function activateInGerman(id: string) {
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  const row = await findRow(id)
  fireEvent.click(within(row).getByRole('checkbox', { name: 'Ich akzeptiere die Lizenz' }))
  fireEvent.click(within(row).getByRole('button', { name: 'Aktivieren' }))
}

test('reports the activation in German', async () => {
  renderAt('/seed-sources', {
    '/api/auth/me': ALICE,
    '/api/seed-sources': SEEDS,
    '/api/seed-sources/alpha/activate': () => jsonResponse(202, { id: 'alpha', status: 'approved' }),
  })
  await activateInGerman('alpha')
  expect(await screen.findByText('alpha wurde aktiviert und wird geladen.')).toBeDefined()
})

test('reports in German that a seed source is already in the catalog', async () => {
  renderAt('/seed-sources', {
    '/api/auth/me': ALICE,
    '/api/seed-sources': SEEDS,
    '/api/seed-sources/alpha/activate': () =>
      jsonResponse(409, { detail: 'Source alpha is already in the catalog' }),
  })
  await activateInGerman('alpha')
  expect((await screen.findByRole('alert')).textContent).toBe('alpha ist bereits im Katalog.')
})

test('reports a failed activation in German', async () => {
  renderAt('/seed-sources', {
    '/api/auth/me': ALICE,
    '/api/seed-sources': SEEDS,
    '/api/seed-sources/alpha/activate': () => jsonResponse(500, { detail: 'Internal Server Error' }),
  })
  await activateInGerman('alpha')
  expect((await screen.findByRole('alert')).textContent).toBe(
    'Das Aktivieren von alpha ist fehlgeschlagen (Status 500).',
  )
})

test('reports in German when the server cannot be reached during activation', async () => {
  renderAt('/seed-sources', {
    '/api/auth/me': ALICE,
    '/api/seed-sources': SEEDS,
    '/api/seed-sources/alpha/activate': () => {
      throw new TypeError('Failed to fetch')
    },
  })
  await activateInGerman('alpha')
  expect((await screen.findByRole('alert')).textContent).toBe(
    'Das Aktivieren von alpha ist fehlgeschlagen: Der Server ist nicht erreichbar.',
  )
})

const DUPLICATE = "Location 'https://data.example/alpha.ttl' is already used by source 'first'"

/** First answer: the location is used by another source; second answer: activated. */
function duplicateThenActivated(): () => Response {
  let calls = 0
  return () => {
    calls += 1
    return calls === 1
      ? jsonResponse(409, { detail: { message: 'Same location', duplicates: [DUPLICATE] } })
      : jsonResponse(202, { id: 'alpha', status: 'approved' })
  }
}

test('asks to confirm a seed source whose location is used by another source', async () => {
  renderAt('/seed-sources', {
    '/api/auth/me': ALICE,
    '/api/seed-sources': SEEDS,
    '/api/seed-sources/alpha/activate': duplicateThenActivated(),
  })
  const row = await findRow('alpha')
  fireEvent.click(within(row).getByRole('checkbox', { name: 'I accept the license' }))
  fireEvent.click(within(row).getByRole('button', { name: 'Activate' }))

  expect((await within(row).findByRole('alert')).textContent).toBe(
    `Another source uses the same location:${DUPLICATE}`,
  )
  expect(within(row).queryByText('In catalog')).toBeNull()
  const button = within(row).getByRole('button', { name: 'Activate' }) as HTMLButtonElement
  expect(button.disabled).toBe(true)
  fireEvent.click(within(row).getByRole('checkbox', { name: 'Use the same location anyway' }))
  expect(button.disabled).toBe(false)
  fireEvent.click(button)

  expect(await screen.findByText('alpha was activated and is being loaded.')).toBeDefined()
  expect(
    requestsTo('/api/seed-sources/alpha/activate').map((init) => JSON.parse(String(init?.body))),
  ).toEqual([{ license_confirmed: true }, { license_confirmed: true, confirm_duplicate: true }])
})

test('asks in German to confirm a used location', async () => {
  renderAt('/seed-sources', {
    '/api/auth/me': ALICE,
    '/api/seed-sources': SEEDS,
    '/api/seed-sources/alpha/activate': duplicateThenActivated(),
  })
  await activateInGerman('alpha')
  const row = await findRow('alpha')

  expect((await within(row).findByRole('alert')).textContent).toBe(
    `Eine andere Quelle nutzt denselben Ort:${DUPLICATE}`,
  )
  expect(within(row).getByRole('checkbox', { name: 'Gleichen Ort trotzdem verwenden' })).toBeDefined()
})
