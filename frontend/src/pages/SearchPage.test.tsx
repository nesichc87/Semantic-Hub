import { cleanup, fireEvent, screen, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { callsTo, jsonResponse, renderAt } from '../test-utils'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

// Real answers of the hub for vec:GrommetType (16.12.2026).
const VEC_PROVENANCE = {
  source: 'vec',
  locations: ['https://ecad-wiki.prostep.org/specifications/vec/v220/vec-2.2.0-ontology.ttl'],
  loaded_at: '2026-12-16T08:03:46.184473+00:00',
  license: 'MIT (VEC, prostep ivip e.V.)',
}

const GROMMET_ORIGINAL = {
  semantic_id: 'vec:GrommetType',
  format: 'original',
  result: {
    semantic_id: 'vec:GrommetType',
    source: 'vec',
    name: 'GrommetType',
    description: null,
    data_type: null,
    properties: [
      {
        semantic_id: 'vec:enumLiteral',
        name: 'enumLiteral',
        description: 'Defines the literal value of an enumeration as represented in the model.',
        data_type: 'xs:string',
        unit: null,
        provenance: { ...VEC_PROVENANCE, source_reference: 'vec:enumLiteral' },
      },
    ],
    provenance: { ...VEC_PROVENANCE, source_reference: 'vec:GrommetType' },
  },
}

const GROMMET_IEC = {
  semantic_id: 'vec:GrommetType',
  format: 'iec61360',
  result: {
    semantic_id: 'vec:GrommetType',
    preferred_name: 'GrommetType',
    definition: null,
    source_of_definition: 'vec',
    properties: [
      {
        semantic_id: 'vec:enumLiteral',
        preferred_name: 'enumLiteral',
        definition: 'Defines the literal value of an enumeration as represented in the model.',
        data_type: 'STRING',
        unit: null,
        source_of_definition: 'vec',
      },
    ],
    data_type: null,
  },
}

const ORIGINAL_URL = '/api/resolve/vec%3AGrommetType?format=original'
const IEC_URL = '/api/resolve/vec%3AGrommetType?format=iec61360'

const FOUND = {
  [ORIGINAL_URL]: () => jsonResponse(200, GROMMET_ORIGINAL),
  [IEC_URL]: () => jsonResponse(200, GROMMET_IEC),
}

function enter(id: string) {
  fireEvent.change(screen.getByLabelText('Semantic ID'), { target: { value: id } })
}

function clickResolve() {
  fireEvent.click(screen.getByRole('button', { name: 'Resolve' }))
}

/** The value shown for a key in one of the two views. */
async function valueIn(view: string, key: string): Promise<string | null | undefined> {
  const article = await screen.findByRole('article', { name: view })
  const term = within(article).getByText(key, { selector: 'dt' })
  return term.nextElementSibling?.textContent
}

/** Number of requests that resolve an ID. */
function resolveCalls(): number {
  return vi.mocked(fetch).mock.calls.filter(([url]) => String(url).startsWith('/api/resolve/')).length
}

test('resolves an ID in both formats', async () => {
  renderAt('/', FOUND)
  enter('vec:GrommetType')
  clickResolve()
  expect(await screen.findByRole('heading', { level: 3, name: 'vec:GrommetType' })).toBeDefined()
  expect(await valueIn('format=original', 'name')).toBe('GrommetType')
  expect(await valueIn('format=original', 'source')).toBe('vec')
  expect(await valueIn('format=original', 'provenance')).toBe('vec:GrommetType')
  expect(await valueIn('format=original', 'properties')).toBe('1 property')
  expect(await valueIn('format=iec61360', 'preferred_name')).toBe('GrommetType')
  expect(await valueIn('format=iec61360', 'source_of_definition')).toBe('vec')
  expect(callsTo(ORIGINAL_URL)).toBe(1)
  expect(callsTo(IEC_URL)).toBe(1)
})

test('resolves when the search form is submitted with Enter', async () => {
  renderAt('/', FOUND)
  enter('vec:GrommetType')
  fireEvent.submit(screen.getByRole('search'))
  expect(await screen.findByRole('heading', { level: 3, name: 'vec:GrommetType' })).toBeDefined()
})

test('shows null for values the source does not give', async () => {
  renderAt('/', FOUND)
  enter('vec:GrommetType')
  clickResolve()
  expect(await valueIn('format=original', 'description')).toBe('null')
  expect(await valueIn('format=iec61360', 'definition')).toBe('null')
})

test('ignores spaces around the entered ID', async () => {
  renderAt('/', FOUND)
  enter('  vec:GrommetType  ')
  clickResolve()
  expect(await screen.findByRole('heading', { level: 3, name: 'vec:GrommetType' })).toBeDefined()
})

test('sends no request for an empty field', () => {
  renderAt('/')
  enter('   ')
  clickResolve()
  expect(resolveCalls()).toBe(0)
})


test('lists the properties with both data types', async () => {
  renderAt('/', FOUND)
  enter('vec:GrommetType')
  clickResolve()
  const table = await screen.findByRole('table', { name: 'Properties (1)' })
  const rows = within(table).getAllByRole('row')
  expect(rows).toHaveLength(2)
  const cells = within(rows[1]).getAllByRole('cell').map((cell) => cell.textContent)
  expect(cells).toEqual(['vec:enumLiteral', 'xs:string', 'STRING', 'null'])
})

test('shows no property table when the term has none', async () => {
  const withoutProperties = (answer: { result: object }) => ({
    ...answer,
    result: { ...answer.result, properties: [] },
  })
  renderAt('/', {
    [ORIGINAL_URL]: () => jsonResponse(200, withoutProperties(GROMMET_ORIGINAL)),
    [IEC_URL]: () => jsonResponse(200, withoutProperties(GROMMET_IEC)),
  })
  enter('vec:GrommetType')
  clickResolve()
  await screen.findByRole('heading', { level: 3, name: 'vec:GrommetType' })
  expect(screen.queryByRole('table')).toBeNull()
})