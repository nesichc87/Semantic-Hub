import { cleanup, createEvent, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { callsTo, jsonResponse, renderAt } from '../test-utils'

afterEach(() => {
  cleanup()
    vi.unstubAllGlobals()
  localStorage.clear()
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

/** All values shown for a key in one of the two views, one per line. */
async function valuesIn(view: string, key: string): Promise<(string | null)[]> {
  const article = await screen.findByRole('article', { name: view })
  const term = within(article).getByText(key, { selector: 'dt' })
  const values: (string | null)[] = []
  for (let next = term.nextElementSibling; next?.tagName === 'DD'; next = next.nextElementSibling) {
    values.push(next.textContent)
  }
  return values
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

// The answers for a property follow the values shown at vec:GrommetType.
const LITERAL_ORIGINAL = {
  semantic_id: 'vec:enumLiteral',
  format: 'original',
  result: {
    semantic_id: 'vec:enumLiteral',
    source: 'vec',
    name: 'enumLiteral',
    description: 'Defines the literal value of an enumeration as represented in the model.',
    data_type: 'xs:string',
    properties: [],
    provenance: { ...VEC_PROVENANCE, source_reference: 'vec:enumLiteral' },
    equivalents: [],
    unit: null,
  },
}

const LITERAL_IEC = {
  semantic_id: 'vec:enumLiteral',
  format: 'iec61360',
  result: {
    semantic_id: 'vec:enumLiteral',
    preferred_name: 'enumLiteral',
    definition: 'Defines the literal value of an enumeration as represented in the model.',
    source_of_definition: 'vec',
    properties: [],
    data_type: 'STRING',
    is_case_of: [],
    unit: null,
  },
}

test('resolves a property on click in the property table', async () => {
  renderAt('/', {
    ...FOUND,
    '/api/resolve/vec%3AenumLiteral?format=original': () => jsonResponse(200, LITERAL_ORIGINAL),
    '/api/resolve/vec%3AenumLiteral?format=iec61360': () => jsonResponse(200, LITERAL_IEC),
  })
  enter('vec:GrommetType')
  clickResolve()
  fireEvent.click(await screen.findByRole('button', { name: 'vec:enumLiteral' }))
  expect(await screen.findByRole('heading', { level: 3, name: 'vec:enumLiteral' })).toBeDefined()
  expect((screen.getByLabelText('Semantic ID') as HTMLInputElement).value).toBe('vec:enumLiteral')
  expect(await valueIn('format=original', 'data_type')).toBe('xs:string')
  expect(await valueIn('format=iec61360', 'data_type')).toBe('STRING')
  expect(screen.queryByRole('table')).toBeNull()
})

test('explains null values', async () => {
  renderAt('/', FOUND)
  enter('vec:GrommetType')
  clickResolve()
  expect(
    await screen.findByText(
      'null: the source does not give this value, it cannot be mapped unambiguously, or it does not apply (e.g. a unit has no data type); the hub does not guess.',
    ),
  ).toBeDefined()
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

// Answers of the hub for qudt:unit:A and si:ampere with the real data of QUDT and the
// SI Reference Point (21.12.2026); description set to null, provenance without the
// fields that the catalog adds.
const AMPERE_ORIGINAL = {
  semantic_id: 'qudt:unit:A',
  format: 'original',
  result: {
    semantic_id: 'qudt:unit:A',
    source: 'qudt',
    name: 'Ampere',
    description: null,
    data_type: null,
    properties: [],
    provenance: { source: 'qudt', source_reference: 'qudt:unit:A' },
    equivalents: ['https://si-digital-framework.org/SI/units/ampere'],
    unit: {
      symbol: 'A',
      quantity_kind: null,
      specific_unit_id: '0112/2///62720#UAA101',
      classification_system: 'IEC CDD',
    },
  },
}

const AMPERE_IEC = {
  semantic_id: 'qudt:unit:A',
  format: 'iec61360',
  result: {
    semantic_id: 'qudt:unit:A',
    preferred_name: 'Ampere',
    definition: null,
    source_of_definition: 'qudt',
    properties: [],
    data_type: null,
    is_case_of: ['https://si-digital-framework.org/SI/units/ampere'],
    unit: {
      symbol: 'A',
      quantity_id: null,
      specific_unit_id: '0112/2///62720#UAA101',
      classification_system: 'IEC CDD',
    },
  },
}

const SI_AMPERE_ORIGINAL = {
  semantic_id: 'si:ampere',
  format: 'original',
  result: {
    semantic_id: 'si:ampere',
    source: 'si',
    name: 'ampere',
    description: null,
    data_type: null,
    properties: [],
    provenance: { source: 'si', source_reference: 'si:ampere' },
    equivalents: [],
    unit: {
      symbol: 'A',
      quantity_kind: 'https://si-digital-framework.org/quantities/ELCU',
      specific_unit_id: null,
      classification_system: null,
    },
  },
}

const SI_AMPERE_IEC = {
  semantic_id: 'si:ampere',
  format: 'iec61360',
  result: {
    semantic_id: 'si:ampere',
    preferred_name: 'ampere',
    definition: null,
    source_of_definition: 'si',
    properties: [],
    data_type: null,
    is_case_of: [],
    unit: {
      symbol: 'A',
      quantity_id: 'https://si-digital-framework.org/quantities/ELCU',
      specific_unit_id: null,
      classification_system: null,
    },
  },
}

const SI_LINK = 'https://si-digital-framework.org/SI/units/ampere'

test('shows the equivalents and the unit values in both formats', async () => {
  renderAt('/', {
    '/api/resolve/qudt%3Aunit%3AA?format=original': () => jsonResponse(200, AMPERE_ORIGINAL),
    '/api/resolve/qudt%3Aunit%3AA?format=iec61360': () => jsonResponse(200, AMPERE_IEC),
  })
  enter('qudt:unit:A')
  clickResolve()
  expect(await valuesIn('format=original', 'equivalents')).toEqual([SI_LINK])
  expect(await valueIn('format=original', 'unit.symbol')).toBe('A')
  expect(await valueIn('format=original', 'unit.quantity_kind')).toBe('null')
  expect(await valueIn('format=original', 'unit.specific_unit_id')).toBe('0112/2///62720#UAA101')
  expect(await valueIn('format=original', 'unit.classification_system')).toBe('IEC CDD')
  expect(await valuesIn('format=iec61360', 'is_case_of')).toEqual([SI_LINK])
  expect(await valueIn('format=iec61360', 'unit.symbol')).toBe('A')
  expect(await valueIn('format=iec61360', 'unit.quantity_id')).toBe('null')
  expect(await valueIn('format=iec61360', 'unit.specific_unit_id')).toBe('0112/2///62720#UAA101')
  expect(await valueIn('format=iec61360', 'unit.classification_system')).toBe('IEC CDD')
})

test('shows empty equivalents as [] and the quantity of a unit', async () => {
  renderAt('/', {
    '/api/resolve/si%3Aampere?format=original': () => jsonResponse(200, SI_AMPERE_ORIGINAL),
    '/api/resolve/si%3Aampere?format=iec61360': () => jsonResponse(200, SI_AMPERE_IEC),
  })
  enter('si:ampere')
  clickResolve()
  expect(await valuesIn('format=original', 'equivalents')).toEqual(['[]'])
  expect(await valueIn('format=original', 'unit.quantity_kind')).toBe(
    'https://si-digital-framework.org/quantities/ELCU',
  )
  expect(await valuesIn('format=iec61360', 'is_case_of')).toEqual(['[]'])
  expect(await valueIn('format=iec61360', 'unit.quantity_id')).toBe(
    'https://si-digital-framework.org/quantities/ELCU',
  )
})

test('shows null for the unit of a term that is not a unit', async () => {
  renderAt('/', FOUND)
  enter('vec:GrommetType')
  clickResolve()
  expect(await valuesIn('format=original', 'equivalents')).toEqual(['[]'])
  expect(await valueIn('format=original', 'unit')).toBe('null')
  expect(await valuesIn('format=iec61360', 'is_case_of')).toEqual(['[]'])
  expect(await valueIn('format=iec61360', 'unit')).toBe('null')
})

const NOT_FOUND = () => jsonResponse(404, { detail: 'Unknown semantic ID: vec:grommettype' })
const LOWER_ORIGINAL_URL = '/api/resolve/vec%3Agrommettype?format=original'
const LOWER_IEC_URL = '/api/resolve/vec%3Agrommettype?format=iec61360'
const SUGGEST_URL = '/api/suggest?query=grommettype'

test('says that no term has an unknown ID', async () => {
  renderAt('/', { [LOWER_ORIGINAL_URL]: NOT_FOUND, [LOWER_IEC_URL]: NOT_FOUND })
  enter('vec:grommettype')
  clickResolve()
  expect(await screen.findByRole('heading', { level: 3, name: 'vec:grommettype' })).toBeDefined()
  expect(
    screen.getByText('No term has this ID. Resolution is exact and case-sensitive; the hub does not guess.'),
  ).toBeDefined()
})

test('offers the ID that differs only in letter case and resolves it', async () => {
  renderAt('/', {
    ...FOUND,
    [LOWER_ORIGINAL_URL]: NOT_FOUND,
    [LOWER_IEC_URL]: NOT_FOUND,
    [SUGGEST_URL]: () => jsonResponse(200, { query: 'grommettype', results: ['vec:Grommet', 'vec:GrommetType'] }),
  })
  enter('vec:grommettype')
  clickResolve()
  fireEvent.click(await screen.findByRole('button', { name: 'vec:GrommetType' }))
  expect(await screen.findByRole('heading', { level: 3, name: 'vec:GrommetType' })).toBeDefined()
  expect((screen.getByLabelText('Semantic ID') as HTMLInputElement).value).toBe('vec:GrommetType')
})

test('offers nothing when no ID differs only in letter case', async () => {
  renderAt('/', {
    [LOWER_ORIGINAL_URL]: NOT_FOUND,
    [LOWER_IEC_URL]: NOT_FOUND,
    [SUGGEST_URL]: () => jsonResponse(200, { query: 'grommettype', results: ['vec:Grommet'] }),
  })
  enter('vec:grommettype')
  clickResolve()
  await vi.waitFor(() => expect(callsTo(SUGGEST_URL)).toBe(1))
  await screen.findByRole('heading', { level: 3, name: 'vec:grommettype' })
  expect(screen.queryByText(/Did you mean/)).toBeNull()
})

test('shows the reason when the source is not available', async () => {
  const unavailable = () => jsonResponse(503, { detail: "Source 'vec' is loading" })
  renderAt('/', { [ORIGINAL_URL]: unavailable, [IEC_URL]: unavailable })
  enter('vec:GrommetType')
  clickResolve()
  expect((await screen.findByRole('alert')).textContent).toBe("Resolving failed: Source 'vec' is loading")
})

test('shows the status of other failures', async () => {
  const failed = () => jsonResponse(500, {})
  renderAt('/', { [ORIGINAL_URL]: failed, [IEC_URL]: failed })
  enter('vec:GrommetType')
  clickResolve()
  expect((await screen.findByRole('alert')).textContent).toBe('Resolving failed (status 500).')
})

test('says when the server cannot be reached', async () => {
  const unreachable = (): Response => {
    throw new TypeError('Failed to fetch')
  }
  renderAt('/', { [ORIGINAL_URL]: unreachable, [IEC_URL]: unreachable })
  enter('vec:GrommetType')
  clickResolve()
  expect((await screen.findByRole('alert')).textContent).toBe(
    'Resolving failed: the server could not be reached.',
  )
  expect((screen.getByRole('button', { name: 'Resolve' }) as HTMLButtonElement).disabled).toBe(false)
})

// Real answer of the hub for "component" (17.12.2026), in the order of the API.
const COMPONENT_IDS = [
  'dppo:dpp-core:Component',
  'kbl:Component',
  'dppo:dpp-core:ComponentDPP',
  'kbl:Component_box',
  'kbl:Component_box_connection',
  'kbl:Component_box_connector',
  'kbl:Component_box_connector_occurrence',
  'kbl:Component_box_occurrence',
  'kbl:Component_cavity',
  'kbl:Component_cavity_occurrence',
  'kbl:Component_occurrence',
  'kbl:Component_pin_map',
  'kbl:Component_slot',
  'kbl:Component_slot_occurrence',
  'vec:ComponentConnector',
  'vec:ComponentNode',
  'vec:ComponentNodeSubType',
  'vec:ComponentNodeType',
  'vec:ComponentNodeViewItem',
  'vec:ComponentPort',
  'vec:ComponentPortViewItem',
  'vec:ComponentPortViewItemSide',
  'kbl:Specified_component_box_occurrence',
  'kbl:Specified_component_occurrence',
  'vec:EEComponentRole',
  'vec:EEComponentSpecification',
  'vec:FuseComponent',
  'vec:HousingComponent',
  'vec:HousingComponentReference',
  'vec:HousingComponentType',
  'vec:InternalComponentConnection',
  'vec:PartWithSubComponentsRole',
  'vec:PinComponent',
  'vec:PinComponentBehavior',
  'vec:PinComponentReference',
  'vec:PinComponentType',
]
const COMPONENT_URL = '/api/suggest?query=component'
const COMPONENT_SUGGESTIONS = {
  [COMPONENT_URL]: () => jsonResponse(200, { query: 'component', results: COMPONENT_IDS }),
}

test('suggests the first ten IDs in the order of the API while typing', async () => {
  renderAt('/', COMPONENT_SUGGESTIONS)
  enter('component')
  const list = await screen.findByRole('listbox', { name: 'Suggestions' })
  const options = within(list).getAllByRole('option').map((option) => option.textContent)
  expect(options).toEqual(COMPONENT_IDS.slice(0, 10))
})

test('says how many suggestions are not shown', async () => {
  renderAt('/', COMPONENT_SUGGESTIONS)
  enter('component')
  expect(await screen.findByText('and 26 more')).toBeDefined()
})

/** Number of requests for suggestions. */
function suggestCalls(): number {
  return vi.mocked(fetch).mock.calls.filter(([url]) => String(url).startsWith('/api/suggest?')).length
}

test('asks for suggestions only from two characters on', async () => {
  renderAt('/', COMPONENT_SUGGESTIONS)
  enter('c')
  await new Promise((resolve) => setTimeout(resolve, 400))
  expect(suggestCalls()).toBe(0)
})

test('says when no ID matches the typed text', async () => {
  renderAt('/', {
    '/api/suggest?query=xyzqq': () => jsonResponse(200, { query: 'xyzqq', results: [] }),
  })
  enter('xyzqq')
  expect(await screen.findByText('No suggestions for "xyzqq".')).toBeDefined()
})

test('resolves a suggestion on click and closes the list', async () => {
  renderAt('/', {
    ...FOUND,
    [SUGGEST_URL]: () => jsonResponse(200, { query: 'grommettype', results: ['vec:Grommet', 'vec:GrommetType'] }),
  })
  enter('grommettype')
  fireEvent.click(await screen.findByRole('option', { name: 'vec:GrommetType' }))
  expect(await screen.findByRole('heading', { level: 3, name: 'vec:GrommetType' })).toBeDefined()
  expect((screen.getByLabelText('Semantic ID') as HTMLInputElement).value).toBe('vec:GrommetType')
  expect(screen.queryByRole('listbox')).toBeNull()
})

test('marks suggestions with the arrow keys', async () => {
  renderAt('/', COMPONENT_SUGGESTIONS)
  enter('component')
  await screen.findByRole('listbox', { name: 'Suggestions' })
  const field = screen.getByRole('combobox', { name: 'Semantic ID' })
  expect(field.getAttribute('aria-expanded')).toBe('true')
  fireEvent.keyDown(field, { key: 'ArrowDown' })
  fireEvent.keyDown(field, { key: 'ArrowDown' })
  const marked = screen.getByRole('option', { selected: true })
  expect(marked.textContent).toBe('kbl:Component')
  expect(field.getAttribute('aria-activedescendant')).toBe(marked.id)
  fireEvent.keyDown(field, { key: 'ArrowUp' })
  expect(screen.getByRole('option', { selected: true }).textContent).toBe('dppo:dpp-core:Component')
})

test('resolves the marked suggestion on Enter', async () => {
  renderAt('/', {
    ...FOUND,
    [SUGGEST_URL]: () => jsonResponse(200, { query: 'grommettype', results: ['vec:Grommet', 'vec:GrommetType'] }),
  })
  enter('grommettype')
  await screen.findByRole('listbox', { name: 'Suggestions' })
  const field = screen.getByRole('combobox', { name: 'Semantic ID' })
  fireEvent.keyDown(field, { key: 'ArrowDown' })
  fireEvent.keyDown(field, { key: 'ArrowDown' })
  fireEvent.submit(screen.getByRole('search'))
  expect(await screen.findByRole('heading', { level: 3, name: 'vec:GrommetType' })).toBeDefined()
  expect((field as HTMLInputElement).value).toBe('vec:GrommetType')
  expect(screen.queryByRole('listbox')).toBeNull()
})

test('keeps the mark within the list', async () => {
  renderAt('/', {
    [SUGGEST_URL]: () => jsonResponse(200, { query: 'grommettype', results: ['vec:Grommet', 'vec:GrommetType'] }),
  })
  enter('grommettype')
  await screen.findByRole('listbox', { name: 'Suggestions' })
  const field = screen.getByRole('combobox', { name: 'Semantic ID' })
  fireEvent.keyDown(field, { key: 'ArrowDown' })
  fireEvent.keyDown(field, { key: 'ArrowDown' })
  fireEvent.keyDown(field, { key: 'ArrowDown' })
  expect(screen.getByRole('option', { selected: true }).textContent).toBe('vec:GrommetType')
  fireEvent.keyDown(field, { key: 'ArrowUp' })
  fireEvent.keyDown(field, { key: 'ArrowUp' })
  expect(screen.queryByRole('option', { selected: true })).toBeNull()
  expect(field.getAttribute('aria-activedescendant')).toBeNull()
})

test('closes the suggestions with Escape', async () => {
  renderAt('/', COMPONENT_SUGGESTIONS)
  enter('component')
  await screen.findByRole('listbox', { name: 'Suggestions' })
  const field = screen.getByRole('combobox', { name: 'Semantic ID' })
  fireEvent.keyDown(field, { key: 'Escape' })
  expect(screen.queryByRole('listbox')).toBeNull()
  expect(field.getAttribute('aria-expanded')).toBe('false')
  expect((field as HTMLInputElement).value).toBe('component')
})


test('closes the suggestions on a click outside the field and the list', async () => {
  renderAt('/', COMPONENT_SUGGESTIONS)
  enter('component')
  await screen.findByRole('listbox', { name: 'Suggestions' })
  fireEvent.mouseDown(document.body)
  expect(screen.queryByRole('listbox')).toBeNull()
})

test('closes the suggestions on a click outside right after they appear', async () => {
  renderAt('/', COMPONENT_SUGGESTIONS)
  // Press outside as soon as the list is in the page, before React runs its effects.
  let pressed = false
  const observer = new MutationObserver(() => {
    if (!pressed && screen.queryByRole('listbox')) {
      pressed = true
      document.body.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }))
    }
  })
  observer.observe(document.body, { childList: true, subtree: true })
  try {
    enter('component')
    await waitFor(() => expect(pressed).toBe(true))
    await waitFor(() => expect(screen.queryByRole('listbox')).toBeNull())
  } finally {
    observer.disconnect()
  }
})

test('keeps the focus in the field when a suggestion is pressed', async () => {
  renderAt('/', COMPONENT_SUGGESTIONS)
  enter('component')
  const option = await screen.findByRole('option', { name: 'kbl:Component' })
  const press = createEvent.mouseDown(option)
  fireEvent(option, press)
  expect(press.defaultPrevented).toBe(true)
})

test('shows the search form and a resolved term in German', async () => {
  renderAt('/', FOUND)
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(screen.getByRole('heading', { level: 2, name: 'Suche' })).toBeDefined()
  expect((screen.getByLabelText('Semantic ID') as HTMLInputElement).placeholder).toBe('z. B. kbl:Component')
  enter('vec:GrommetType')
  fireEvent.click(screen.getByRole('button', { name: 'Auflösen' }))
  expect(await screen.findByRole('table', { name: 'Eigenschaften (1)' })).toBeDefined()
  expect(await valueIn('format=original', 'properties')).toBe('1 Eigenschaft')
  expect(screen.getByText('Quelle:')).toBeDefined()
  expect(
    screen.getByText(
      'null: Die Quelle liefert diesen Wert nicht, er lässt sich nicht eindeutig zuordnen oder er passt nicht zu diesem Begriff (z. B. hat eine Einheit keinen Datentyp); der Hub rät nicht.',
    ),
  ).toBeDefined()
  expect(screen.getByRole('columnheader', { name: 'data_type (Quelle)' })).toBeDefined()
})

test('says in German that no term has an unknown ID and offers the other spelling', async () => {
  renderAt('/', {
    [LOWER_ORIGINAL_URL]: NOT_FOUND,
    [LOWER_IEC_URL]: NOT_FOUND,
    [SUGGEST_URL]: () => jsonResponse(200, { query: 'grommettype', results: ['vec:GrommetType'] }),
  })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  enter('vec:grommettype')
  fireEvent.click(screen.getByRole('button', { name: 'Auflösen' }))
  expect(
    await screen.findByText(
      'Kein Begriff hat diese ID. Das Auflösen ist exakt und unterscheidet Groß- und Kleinschreibung; der Hub rät nicht.',
    ),
  ).toBeDefined()
  expect(await screen.findByText(/Meinten Sie/)).toBeDefined()
})

test('shows failures in German', async () => {
  const unavailable = () => jsonResponse(503, { detail: "Source 'vec' is loading" })
  renderAt('/', { [ORIGINAL_URL]: unavailable, [IEC_URL]: unavailable })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  enter('vec:GrommetType')
  fireEvent.click(screen.getByRole('button', { name: 'Auflösen' }))
  expect((await screen.findByRole('alert')).textContent).toBe(
    "Das Auflösen ist fehlgeschlagen: Source 'vec' is loading",
  )
})

test('shows the suggestions in German', async () => {
  renderAt('/', {
    ...COMPONENT_SUGGESTIONS,
    '/api/suggest?query=xyzqq': () => jsonResponse(200, { query: 'xyzqq', results: [] }),
  })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  enter('component')
  expect(await screen.findByRole('listbox', { name: 'Vorschläge' })).toBeDefined()
  expect(screen.getByText('und 26 weitere')).toBeDefined()
  enter('xyzqq')
  expect(await screen.findByText('Keine Vorschläge für „xyzqq“.')).toBeDefined()
})


// Real description of qudt:unit:A in QUDT (dcterms:description, 21.12.2026).
const AMPERE_DESCRIPTION = String.raw`$\textit{Ampere}$, often shortened to $\text{amp}$, is the SI unit of electric current and is one of the seven SI base units defined as: $$\text{A} \equiv \frac{\textit{C}}{\textit{s}} \equiv \frac{\textit{coulomb}}{\textit{second}} \equiv \frac{\text{joule}}{\text{weber}}$$ Note that SI supports only the use of symbols and deprecates the use of any abbreviations for units.`

/** Answers for qudt:unit:A with the given text as description and definition. */
function ampereWithDescription(text: string) {
  return {
    '/api/resolve/qudt%3Aunit%3AA?format=original': () =>
      jsonResponse(200, { ...AMPERE_ORIGINAL, result: { ...AMPERE_ORIGINAL.result, description: text } }),
    '/api/resolve/qudt%3Aunit%3AA?format=iec61360': () =>
      jsonResponse(200, { ...AMPERE_IEC, result: { ...AMPERE_IEC.result, definition: text } }),
  }
}

/** The element that shows the value of a key in one of the two views. */
async function valueElement(view: string, key: string): Promise<Element> {
  const article = await screen.findByRole('article', { name: view })
  const term = within(article).getByText(key, { selector: 'dt' })
  return term.nextElementSibling as Element
}

test('shows formulas in descriptions as math', async () => {
  renderAt('/', ampereWithDescription(AMPERE_DESCRIPTION))
  enter('qudt:unit:A')
  clickResolve()
  const description = await valueElement('format=original', 'description')
    await waitFor(() => expect(description.querySelectorAll('.katex')).toHaveLength(3))
  expect(description.querySelectorAll('.katex-display')).toHaveLength(1)
  expect(description.textContent).toContain('Note that SI supports only the use of symbols')
  const definition = await valueElement('format=iec61360', 'definition')
    await waitFor(() => expect(definition.querySelectorAll('.katex')).toHaveLength(3))
})

test('keeps an invalid formula as marked text', async () => {
    renderAt('/', ampereWithDescription(String.raw`Defined as $\frac{1}$.`))
  enter('qudt:unit:A')
  clickResolve()
  const description = await valueElement('format=original', 'description')
    await waitFor(() => expect(description.querySelector('.katex-error')).not.toBeNull())
    expect(description.textContent).toContain(String.raw`\frac{1}`)
  expect(description.textContent).toContain('Defined as')
})

test('shows a description without formulas unchanged', async () => {
  renderAt('/', ampereWithDescription('A plain description.'))
  enter('qudt:unit:A')
  clickResolve()
  const description = await valueElement('format=original', 'description')
  expect(description.querySelector('.katex')).toBeNull()
  expect(description.textContent).toBe('A plain description.')
})
