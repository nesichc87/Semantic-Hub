import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import {
  ALICE,
  BOB,
  callsTo,
  jsonResponse,
  renderAt,
   requestTo,
  requestsTo,
  type Responses,
} from '../test-utils'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  localStorage.clear()
})

const PROPOSALS_ON = () => jsonResponse(200, { user_proposals_enabled: true })
const PROPOSALS_OFF = () => jsonResponse(200, { user_proposals_enabled: false })
const DPPO_LOCATION = 'https://liusemweb.github.io/DPPO/ontology/dpp-core/0.1/dpp-core.ttl'

/** Open the page as admin and wait for the form. */
async function openForm(responses: Responses = {}) {
  renderAt('/sources/new', { '/api/auth/me': ALICE, ...responses })
  await screen.findByRole('textbox', { name: 'Location' })
}

function fill(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } })
}

/** Wait for the preview request and return its options. */
async function previewRequest(): Promise<RequestInit | undefined> {
  await waitFor(() => expect(callsTo('/api/sources/preview')).toBe(1))
  return requestTo('/api/sources/preview')
}

/** A preview response shaped like the real one for DPPO dpp-core (shortened). */
const PREVIEW = {
  entry: {
    type: 'rdf',
    config: {
      id: 'dpp-core',
      prefix: 'dpp-core:',
      namespace: 'http://w3id.org/dppo/ontology/dpp-core/',
    },
  },
  complete: true,
  facts: { triples: 98 },
  concepts: 8,
  examples: [
    {
      semantic_id: 'dpp-core:Component',
      name: 'Component',
      description: 'A part of another product.',
      properties: 0,
    },
    {
      semantic_id: 'dpp-core:Material',
      name: 'Material',
      description: 'A material sold as a product.',
      properties: 0,
    },
  ],
  warnings: [] as string[],
}


const UCUM_LOCATION =
  'https://raw.githubusercontent.com/ucum-org/ucum/main/common-units/TableOfExampleUcumCodesForElectronicMessaging.xlsx'
const UCUM_NAME = 'Description of the Unit \n(using UCUM descriptions where they exist)'

/** A preview response shaped like the real one for the UCUM table (shortened). */
const TABLE_PREVIEW = {
  entry: {
    type: 'table',
    config: {
      id: 'ucum',
      prefix: 'ucum:',
      location: UCUM_LOCATION,
      format: 'xlsx',
      header_row: 2,
      columns: { id: 'UCUM_CODE', name: UCUM_NAME, description: 'Comment' },
      sheet: 'Example UCUM v1.5 2020_June',
    },
  },
  complete: true,
  facts: {
    sheets: ['Example UCUM v1.5 2020_June', 'PREFACE', 'REVISIONS LOG'],
    header_row: 2,
    columns: [
      { name: 'Row # (not a code)', examples: ['1', '2', '3'] },
      { name: 'UCUM_CODE', examples: ['10.L/min', '10.L/(min.m2)'] },
      { name: UCUM_NAME, examples: ['10 liter per minute'] },
      { name: 'Comment', examples: ['A made-up comment.'] },
    ],
    row_count: 848,
    licenses_in_file: [] as string[],
  },
  concepts: 846,
  examples: [{ semantic_id: 'ucum:%', name: 'percent', description: null, properties: 0 }],
  warnings: [] as string[],
}

/** Value of the input or select with this label inside `container`. */
function valueOf(container: HTMLElement, label: string) {
  return (within(container).getByLabelText(label) as HTMLInputElement | HTMLSelectElement).value
}

/** Texts of the options of the select with this label inside `container`. */
function optionsOf(container: HTMLElement, label: string) {
  const select = within(container).getByLabelText(label)
  return within(select).getAllByRole('option').map((option) => option.textContent)
}

/** Submit the form with a location; the preview answers with `response`. */
async function submitPreview(response: () => Response) {
  await openForm({ '/api/sources/preview': response })
  fill('Location', DPPO_LOCATION)
  fireEvent.click(screen.getByRole('button', { name: 'Preview' }))
}

test('asks visitors to log in', async () => {
  renderAt('/sources/new')
  const main = screen.getByRole('main')
  const link = await within(main).findByRole('link', { name: 'Log in' })
  expect(link.getAttribute('href')).toBe('/login')
})

test('tells users when proposing sources is disabled', async () => {
  renderAt('/sources/new', { '/api/auth/me': BOB, '/api/settings': PROPOSALS_OFF })
  expect(await screen.findByText('Proposing sources is currently disabled.')).toBeTruthy()
  expect(screen.queryByRole('textbox', { name: 'Location' })).toBeNull()
})

test('shows the form to users when proposing sources is enabled', async () => {
  renderAt('/sources/new', { '/api/auth/me': BOB, '/api/settings': PROPOSALS_ON })
  expect(await screen.findByRole('textbox', { name: 'Location' })).toBeTruthy()
})

test('shows the form to admins without reading the settings', async () => {
  renderAt('/sources/new', { '/api/auth/me': ALICE })
  expect(await screen.findByRole('textbox', { name: 'Location' })).toBeTruthy()
  expect(callsTo('/api/settings')).toBe(0)
})

test('reports when the settings cannot be loaded', async () => {
  renderAt('/sources/new', {
    '/api/auth/me': BOB,
    '/api/settings': () => jsonResponse(503, { detail: 'Unavailable' }),
  })
  const alert = await screen.findByRole('alert')
  expect(alert.textContent).toBe('The settings could not be loaded.')
})

test('sends the location and the chosen fields to the preview', async () => {
  await openForm()
  fill('Location', DPPO_LOCATION)
  fill('Format', 'turtle')
  fill('Source ID', 'dpp-core')
  fill('Prefix', 'dpp-core:')
  fireEvent.click(screen.getByRole('button', { name: 'Preview' }))
  const init = await previewRequest()
  expect(init?.method).toBe('POST')
  expect(JSON.parse(init?.body as string)).toEqual({
    location: DPPO_LOCATION,
    format: 'turtle',
    source_id: 'dpp-core',
    prefix: 'dpp-core:',
  })
})

test('leaves out empty optional fields', async () => {
  await openForm()
  fill('Location', DPPO_LOCATION)
  fireEvent.click(screen.getByRole('button', { name: 'Preview' }))
  const init = await previewRequest()
  expect(JSON.parse(init?.body as string)).toEqual({ location: DPPO_LOCATION })
})

test('shows the overview and examples of a preview', async () => {
  await submitPreview(() => jsonResponse(200, PREVIEW))
  const overview = await screen.findByRole('table', { name: 'Overview' })
  expect(within(overview).getByRole('row', { name: 'Type rdf' })).toBeTruthy()
  expect(within(overview).getByRole('row', { name: 'ID dpp-core' })).toBeTruthy()
  expect(within(overview).getByRole('row', { name: 'Prefix dpp-core:' })).toBeTruthy()
  expect(within(overview).getByRole('row', { name: 'Concepts 8' })).toBeTruthy()
  expect(within(overview).getByRole('row', { name: 'Complete Yes' })).toBeTruthy()
  const examples = screen.getByRole('table', { name: 'Examples' })
  const rows = within(examples).getAllByRole('row')
  expect(rows).toHaveLength(3)
  expect(within(rows[1]).getByText('dpp-core:Component')).toBeTruthy()
  expect(within(rows[2]).getByText('A material sold as a product.')).toBeTruthy()
})

test('lists the warnings of a preview', async () => {
  const warnings = ['The prefix dpp-core: is already used.', 'The ID dpp-core is reserved.']
  await submitPreview(() => jsonResponse(200, { ...PREVIEW, warnings }))
  const list = await screen.findByRole('list', { name: 'Warnings' })
  const items = within(list).getAllByRole('listitem').map((item) => item.textContent)
  expect(items).toEqual(warnings)
})

test('shows an incomplete preview without examples', async () => {
  await submitPreview(() =>
    jsonResponse(200, {
      ...PREVIEW,
      complete: false,
      concepts: null,
      examples: null,
      warnings: ['Assign the identifier column.'],
    }),
  )
  const overview = await screen.findByRole('table', { name: 'Overview' })
  expect(within(overview).getByRole('row', { name: 'Complete No' })).toBeTruthy()
  expect(within(overview).getByRole('row', { name: 'Concepts –' })).toBeTruthy()
  expect(screen.queryByRole('table', { name: 'Examples' })).toBeNull()
})

test('shows facts and entry as JSON on demand', async () => {
  await submitPreview(() => jsonResponse(200, PREVIEW))
  const facts = (await screen.findByText('Facts')).closest('details')
  expect(facts?.querySelector('pre')?.textContent).toBe(JSON.stringify(PREVIEW.facts, null, 2))
  const entry = screen.getByText('Catalog entry').closest('details')
  expect(entry?.querySelector('pre')?.textContent).toBe(JSON.stringify(PREVIEW.entry, null, 2))
})

test('reports the message of a rejected preview', async () => {
  const detail = 'The location is not allowed (only public http and https addresses)'
  await submitPreview(() => jsonResponse(422, { detail }))
  const alert = await screen.findByRole('alert')
  expect(alert.textContent).toBe(`The preview failed: ${detail}`)
})

test('shows the messages of structured validation errors', async () => {
  await submitPreview(() => jsonResponse(422, { detail: [{ msg: 'Field required' }] }))
  const alert = await screen.findByRole('alert')
  expect(alert.textContent).toBe('The preview failed: Field required')
})

test('tells users when proposing sources was disabled meanwhile', async () => {
  await submitPreview(() => jsonResponse(403, { detail: 'User proposals are disabled' }))
  const alert = await screen.findByRole('alert')
  expect(alert.textContent).toBe('Proposing sources is currently disabled.')
})

test('reports other failures with their status', async () => {
  await submitPreview(() => jsonResponse(500, { detail: 'Internal Server Error' }))
  const alert = await screen.findByRole('alert')
  expect(alert.textContent).toBe('The preview failed (status 500).')
})

test('reports when the server cannot be reached', async () => {
  await submitPreview(() => {
    throw new TypeError('Failed to fetch')
  })
  const alert = await screen.findByRole('alert')
  expect(alert.textContent).toBe('The preview failed: the server could not be reached.')
})

test('shows the table settings of a table preview', async () => {
  await submitPreview(() => jsonResponse(200, TABLE_PREVIEW))
  const settings = await screen.findByRole('form', { name: 'Table settings' })
  expect(valueOf(settings, 'Sheet')).toBe('Example UCUM v1.5 2020_June')
  expect(optionsOf(settings, 'Sheet')).toEqual(TABLE_PREVIEW.facts.sheets)
  expect(valueOf(settings, 'Header row')).toBe('2')
  expect(valueOf(settings, 'Identifier')).toBe('UCUM_CODE')
  expect(valueOf(settings, 'Name')).toBe(UCUM_NAME)
  expect(valueOf(settings, 'Description')).toBe('Comment')
  expect(valueOf(settings, 'Equivalence')).toBe('')
  expect(optionsOf(settings, 'Name')).toEqual([
    '— none —',
    'Row # (not a code)',
    'UCUM_CODE',
    'Description of the Unit (using UCUM descriptions where they exist)',
    'Comment',
  ])
})

test('shows no table settings for other previews', async () => {
  await submitPreview(() => jsonResponse(200, PREVIEW))
  await screen.findByRole('table', { name: 'Overview' })
  expect(screen.queryByRole('form', { name: 'Table settings' })).toBeNull()
})

/** Wait for `count` preview requests and return the body of the last one. */
async function lastPreviewBody(count: number) {
  await waitFor(() => expect(callsTo('/api/sources/preview')).toBe(count))
  const sent = requestsTo('/api/sources/preview')
  return JSON.parse(sent[sent.length - 1]?.body as string) as unknown
}

test('sends the table settings when checking again', async () => {
  await submitPreview(() => jsonResponse(200, TABLE_PREVIEW))
  const settings = await screen.findByRole('form', { name: 'Table settings' })
  fireEvent.click(within(settings).getByRole('button', { name: 'Check again' }))
  expect(await lastPreviewBody(2)).toEqual({
    location: DPPO_LOCATION,
    table: {
      sheet: 'Example UCUM v1.5 2020_June',
      header_row: 2,
      columns: { id: 'UCUM_CODE', name: UCUM_NAME, description: 'Comment' },
    },
  })
})

test('leaves out columns that are set to none', async () => {
  await submitPreview(() => jsonResponse(200, TABLE_PREVIEW))
  const settings = await screen.findByRole('form', { name: 'Table settings' })
  fireEvent.change(within(settings).getByLabelText('Description'), { target: { value: '' } })
  fireEvent.click(within(settings).getByRole('button', { name: 'Check again' }))
  const body = (await lastPreviewBody(2)) as { table: { columns: Record<string, string> } }
  expect(body.table.columns).toEqual({ id: 'UCUM_CODE', name: UCUM_NAME })
})

test('offers no sheet for a csv table and sends none', async () => {
  const csv = {
    ...TABLE_PREVIEW,
    entry: {
      type: 'table',
      config: { ...TABLE_PREVIEW.entry.config, format: 'csv', sheet: undefined },
    },
    facts: { ...TABLE_PREVIEW.facts, sheets: [] as string[] },
  }
  await submitPreview(() => jsonResponse(200, csv))
  const settings = await screen.findByRole('form', { name: 'Table settings' })
  expect(within(settings).queryByLabelText('Sheet')).toBeNull()
  fireEvent.click(within(settings).getByRole('button', { name: 'Check again' }))
  const body = (await lastPreviewBody(2)) as { table: Record<string, unknown> }
  expect(body.table).not.toHaveProperty('sheet')
})

test('lets the server suggest the columns again when the header row changes', async () => {
  await submitPreview(() => jsonResponse(200, TABLE_PREVIEW))
  const settings = await screen.findByRole('form', { name: 'Table settings' })
  fireEvent.change(within(settings).getByLabelText('Header row'), { target: { value: '3' } })
  fireEvent.click(within(settings).getByRole('button', { name: 'Check again' }))
  const body = (await lastPreviewBody(2)) as { table: Record<string, unknown> }
  expect(body.table).toEqual({ sheet: 'Example UCUM v1.5 2020_June', header_row: 3 })
})

test('lets the server suggest the columns again when the sheet changes', async () => {
  await submitPreview(() => jsonResponse(200, TABLE_PREVIEW))
  const settings = await screen.findByRole('form', { name: 'Table settings' })
  fireEvent.change(within(settings).getByLabelText('Sheet'), { target: { value: 'PREFACE' } })
  fireEvent.click(within(settings).getByRole('button', { name: 'Check again' }))
  const body = (await lastPreviewBody(2)) as { table: Record<string, unknown> }
  expect(body.table).toEqual({ sheet: 'PREFACE', header_row: 2 })
})

test('keeps the preview and the table settings after a failed check', async () => {
  const detail = `Column 'Row # (not a code)' not found in header row 2: ${UCUM_LOCATION}`
  const answers = [
    () => jsonResponse(200, TABLE_PREVIEW),
    () => jsonResponse(422, { detail }),
  ]
  let calls = 0
  await submitPreview(() => answers[calls++]())
  const settings = await screen.findByRole('form', { name: 'Table settings' })
  fireEvent.change(within(settings).getByLabelText('Equivalence'), {
    target: { value: 'Row # (not a code)' },
  })
  fireEvent.click(within(settings).getByRole('button', { name: 'Check again' }))
  const alert = await screen.findByRole('alert')
  expect(alert.textContent).toBe(`The preview failed: ${detail}`)
  expect(screen.getByRole('table', { name: 'Overview' })).toBeTruthy()
  const kept = screen.getByRole('form', { name: 'Table settings' })
  expect(valueOf(kept, 'Equivalence')).toBe('Row # (not a code)')
})

test('shows the new preview and settings after a successful check', async () => {
  const checked = {
    ...TABLE_PREVIEW,
    entry: {
      type: 'table',
      config: { ...TABLE_PREVIEW.entry.config, header_row: 3, columns: { id: 'Comment' } },
    },
    facts: { ...TABLE_PREVIEW.facts, header_row: 3 },
    concepts: 12,
  }
  const answers = [() => jsonResponse(200, TABLE_PREVIEW), () => jsonResponse(200, checked)]
  let calls = 0
  await submitPreview(() => answers[calls++]())
  const settings = await screen.findByRole('form', { name: 'Table settings' })
  fireEvent.click(within(settings).getByRole('button', { name: 'Check again' }))
  await screen.findByRole('row', { name: 'Concepts 12' })
  const updated = screen.getByRole('form', { name: 'Table settings' })
  expect(valueOf(updated, 'Header row')).toBe('3')
  expect(valueOf(updated, 'Identifier')).toBe('Comment')
  expect(valueOf(updated, 'Name')).toBe('')
})

/** TABLE_PREVIEW as a csv table, with `config` added to the entry. */
function csvPreview(config: Record<string, unknown> = {}) {
  return {
    ...TABLE_PREVIEW,
    entry: {
      type: 'table',
      config: { ...TABLE_PREVIEW.entry.config, format: 'csv', sheet: undefined, ...config },
    },
    facts: { ...TABLE_PREVIEW.facts, sheets: [] as string[] },
  }
}

test('offers a delimiter for csv tables', async () => {
  await submitPreview(() => jsonResponse(200, csvPreview()))
  const settings = await screen.findByRole('form', { name: 'Table settings' })
  expect(valueOf(settings, 'Delimiter')).toBe('')
  expect(optionsOf(settings, 'Delimiter')).toEqual([
    'Detect automatically',
    'Comma (,)',
    'Semicolon (;)',
    'Tab',
    'Pipe (|)',
  ])
})

test('offers no delimiter for xlsx tables', async () => {
  await submitPreview(() => jsonResponse(200, TABLE_PREVIEW))
  const settings = await screen.findByRole('form', { name: 'Table settings' })
  expect(within(settings).queryByLabelText('Delimiter')).toBeNull()
})

test('sends a chosen delimiter and lets the server suggest the columns again', async () => {
  await submitPreview(() => jsonResponse(200, csvPreview()))
  const settings = await screen.findByRole('form', { name: 'Table settings' })
  fireEvent.change(within(settings).getByLabelText('Delimiter'), { target: { value: ';' } })
  fireEvent.click(within(settings).getByRole('button', { name: 'Check again' }))
  const body = (await lastPreviewBody(2)) as { table: Record<string, unknown> }
  expect(body.table).toEqual({ header_row: 2, delimiter: ';' })
})

test('keeps a given delimiter and the columns when nothing changes', async () => {
  await submitPreview(() => jsonResponse(200, csvPreview({ delimiter: ';' })))
  const settings = await screen.findByRole('form', { name: 'Table settings' })
  expect(valueOf(settings, 'Delimiter')).toBe(';')
  fireEvent.click(within(settings).getByRole('button', { name: 'Check again' }))
  const body = (await lastPreviewBody(2)) as { table: Record<string, unknown> }
  expect(body.table).toEqual({
    header_row: 2,
    delimiter: ';',
    columns: { id: 'UCUM_CODE', name: UCUM_NAME, description: 'Comment' },
  })
})

test('lists the columns of the file with examples', async () => {
  await submitPreview(() => jsonResponse(200, TABLE_PREVIEW))
  const settings = await screen.findByRole('form', { name: 'Table settings' })
  const table = within(settings).getByRole('table', { name: 'Columns in the file' })
  const rows = within(table)
    .getAllByRole('row')
    .map((row) => Array.from(row.children).map((cell) => cell.textContent))
  expect(rows).toEqual([
    ['Column', 'Examples'],
    ['Row # (not a code)', '1 · 2 · 3'],
    ['UCUM_CODE', '10.L/min · 10.L/(min.m2)'],
    ['Description of the Unit (using UCUM descriptions where they exist)', '10 liter per minute'],
    ['Comment', 'A made-up comment.'],
  ])
})

test('shows the table settings between the examples and the facts', async () => {
  await submitPreview(() => jsonResponse(200, TABLE_PREVIEW))
  const settings = await screen.findByRole('form', { name: 'Table settings' })
  const examples = screen.getByRole('table', { name: 'Examples' })
  const facts = screen.getByText('Facts')
  expect(examples.compareDocumentPosition(settings) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  expect(settings.compareDocumentPosition(facts) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
})

test('shows each example of a column once and shortens long ones', async () => {
  const comment =
    '(**anticardiolipin can also be called "biologic activity of anticardiolipin" or "antiphospholipid")'
  const repeated = {
    ...TABLE_PREVIEW,
    facts: {
      ...TABLE_PREVIEW.facts,
      columns: [
        { name: 'Comment', examples: [comment, comment, comment] },
        { name: 'Corrected by', examples: ['RG', 'RG', 'AB'] },
      ],
    },
  }
  await submitPreview(() => jsonResponse(200, repeated))
  const settings = await screen.findByRole('form', { name: 'Table settings' })
  const table = within(settings).getByRole('table', { name: 'Columns in the file' })
  const cells = within(table)
    .getAllByRole('row')
    .slice(1)
    .map((row) => row.children[1].textContent)
  expect(cells).toEqual(['(**anticardiolipin can also be called "biologic activity of…', 'RG · AB'])
})

/** Wait for the overlap check and return its options. */
async function overlapRequest(): Promise<RequestInit | undefined> {
  await waitFor(() => expect(callsTo('/api/overlaps')).toBe(1))
  return requestTo('/api/overlaps')
}

test('sends the catalog entry to the overlap check', async () => {
  await submitPreview(() => jsonResponse(200, PREVIEW))
  const propose = await screen.findByRole('form', { name: 'Propose source' })
  fireEvent.click(within(propose).getByRole('button', { name: 'Check overlaps' }))
  const init = await overlapRequest()
  expect(init?.method).toBe('POST')
  expect(JSON.parse(init?.body as string)).toEqual({ entry: PREVIEW.entry })
})

test('offers proposing only for complete previews', async () => {
  await submitPreview(() =>
    jsonResponse(200, {
      ...PREVIEW,
      complete: false,
      concepts: null,
      examples: null,
      warnings: ['Assign the identifier column.'],
    }),
  )
  await screen.findByRole('table', { name: 'Overview' })
  expect(screen.queryByRole('form', { name: 'Propose source' })).toBeNull()
})

const SKIPPED = [
  { source: 'kbl', reason: 'unsupported' },
  { source: 'vec', reason: 'unsupported' },
]

/** An overlap report for dpp-core with made-up sources (OverlapReport in the API). */
const OVERLAPS = {
  confirmed: [
    { source_a: 'bfo', a: 'bfo:Material', source_b: 'dpp-core', b: 'dpp-core:Material' },
    { source_a: 'dpp-core', a: 'dpp-core:Component', source_b: 'schema', b: 'schema:Component' },
  ],
  external: [{ namespace: 'http://example.org/parts/', references: 3 }],
  candidates: [
    { name: 'product', source_a: 'dpp-core', a: 'dpp-core:Product', source_b: 'schema', b: 'schema:Product' },
  ],
  skipped: SKIPPED,
}

/** Preview DPPO, check the overlaps and return the proposal form. */
async function checkOverlaps(response: () => Response) {
  await openForm({
    '/api/sources/preview': () => jsonResponse(200, PREVIEW),
    '/api/overlaps': response,
  })
  fill('Location', DPPO_LOCATION)
  fireEvent.click(screen.getByRole('button', { name: 'Preview' }))
  const propose = await screen.findByRole('form', { name: 'Propose source' })
  fireEvent.click(within(propose).getByRole('button', { name: 'Check overlaps' }))
  return propose
}

/** Cell texts of the rows of the table with this caption inside `container`. */
function rowsOf(container: HTMLElement, caption: string) {
  const table = within(container).getByRole('table', { name: caption })
  return within(table)
    .getAllByRole('row')
    .map((row) => Array.from(row.children).map((cell) => cell.textContent))
}

test('shows confirmed overlaps with the new source first', async () => {
  const propose = await checkOverlaps(() => jsonResponse(200, OVERLAPS))
  await within(propose).findByRole('table', { name: 'Confirmed overlaps' })
  expect(rowsOf(propose, 'Confirmed overlaps')).toEqual([
    ['Concept', 'Other source', 'Other concept'],
    ['dpp-core:Material', 'bfo', 'bfo:Material'],
    ['dpp-core:Component', 'schema', 'schema:Component'],
  ])
})

test('shows candidates and external namespaces', async () => {
  const propose = await checkOverlaps(() => jsonResponse(200, OVERLAPS))
  await within(propose).findByRole('table', { name: 'Candidates' })
  expect(rowsOf(propose, 'Candidates')).toEqual([
    ['Name', 'Concept', 'Other source', 'Other concept'],
    ['product', 'dpp-core:Product', 'schema', 'schema:Product'],
  ])
  expect(rowsOf(propose, 'External namespaces')).toEqual([
    ['Namespace', 'References'],
    ['http://example.org/parts/', '3'],
  ])
})

test('shows the first 20 candidates and counts the others', async () => {
  const candidates = Array.from({ length: 25 }, (_, index) => ({
    name: `name ${index + 1}`,
    source_a: 'dpp-core',
    a: `dpp-core:C${index + 1}`,
    source_b: 'schema',
    b: `schema:C${index + 1}`,
  }))
  const propose = await checkOverlaps(() => jsonResponse(200, { ...OVERLAPS, candidates }))
  await within(propose).findByRole('table', { name: 'Candidates' })
  const rows = rowsOf(propose, 'Candidates')
  expect(rows).toHaveLength(21)
  expect(rows[20]).toEqual(['name 20', 'dpp-core:C20', 'schema', 'schema:C20'])
  expect(within(propose).getByText('and 5 more')).toBeTruthy()
})

test('lists the sources that were not compared', async () => {
  const propose = await checkOverlaps(() => jsonResponse(200, OVERLAPS))
  const list = await within(propose).findByRole('list', { name: 'Not compared' })
  const items = within(list).getAllByRole('listitem').map((item) => item.textContent)
  expect(items).toEqual(['kbl: unsupported', 'vec: unsupported'])
})

test('says when no overlaps were found', async () => {
  const empty = { confirmed: [], external: [], candidates: [], skipped: SKIPPED }
  const propose = await checkOverlaps(() => jsonResponse(200, empty))
  expect(await within(propose).findByText('No overlaps found.')).toBeTruthy()
  expect(within(propose).queryByRole('table')).toBeNull()
})

test('shows that the overlaps are being checked', async () => {
  let answer: (response: Response) => void = () => undefined
  const pending = new Promise<Response>((resolve) => {
    answer = resolve
  })
  const propose = await checkOverlaps(() => pending as unknown as Response)
  expect(await within(propose).findByText('Checking overlaps…')).toBeTruthy()
  expect(within(propose).getByRole('button', { name: 'Check overlaps' })).toHaveProperty('disabled', true)
  answer(jsonResponse(200, OVERLAPS))
  await within(propose).findByRole('table', { name: 'Confirmed overlaps' })
  expect(within(propose).queryByText('Checking overlaps…')).toBeNull()
})

test('reports the message of a rejected overlap check', async () => {
  const detail = 'The location is not allowed (only public http and https addresses)'
  const propose = await checkOverlaps(() => jsonResponse(422, { detail }))
  const alert = await within(propose).findByRole('alert')
  expect(alert.textContent).toBe(`The overlap check failed: ${detail}`)
})

test('tells users when proposing was disabled before the overlap check', async () => {
  const propose = await checkOverlaps(() => jsonResponse(403, { detail: 'User proposals are disabled' }))
  const alert = await within(propose).findByRole('alert')
  expect(alert.textContent).toBe('Proposing sources is currently disabled.')
})

test('reports other failures of the overlap check with their status', async () => {
  const propose = await checkOverlaps(() => jsonResponse(500, { detail: 'Internal Server Error' }))
  const alert = await within(propose).findByRole('alert')
  expect(alert.textContent).toBe('The overlap check failed (status 500).')
})

test('reports when the server cannot be reached for the overlap check', async () => {
  const propose = await checkOverlaps(() => {
    throw new TypeError('Failed to fetch')
  })
  const alert = await within(propose).findByRole('alert')
  expect(alert.textContent).toBe('The overlap check failed: the server could not be reached.')
})

const DPPO_LICENSE = 'https://github.com/LiUSemWeb/DPP/blob/master/LICENSE'

test('offers an empty license field with the licenses named in the file', async () => {
  const facts = { triples: 98, licenses_in_file: [DPPO_LICENSE] }
  await submitPreview(() => jsonResponse(200, { ...PREVIEW, facts }))
  const propose = await screen.findByRole('form', { name: 'Propose source' })
  const field = within(propose).getByRole('textbox', {
    name: 'License',
    description: `Licenses named in the file: ${DPPO_LICENSE}`,
  }) as HTMLInputElement
  expect(field.value).toBe('')
  expect(field.maxLength).toBe(200)
  expect(field.required).toBe(false)
})

test('shows no license hint when the file names no license', async () => {
  await submitPreview(() => jsonResponse(200, PREVIEW))
  const propose = await screen.findByRole('form', { name: 'Propose source' })
  const field = within(propose).getByRole('textbox', { name: 'License' })
  expect(field.getAttribute('aria-describedby')).toBeNull()
  expect(within(propose).queryByText(/Licenses named in the file/)).toBeNull()
})

/** The answer of POST /api/sources for dpp-core (SourceDetails in the API; status made up). */
const SAVED = {
  id: 'dpp-core',
  type: 'rdf',
  config: PREVIEW.entry.config,
  prefixes: ['dpp-core:'],
  status: 'proposed',
  status_reason: null,
  license: null,
  created_at: '2026-12-14T09:00:00Z',
  updated_at: '2026-12-14T09:00:00Z',
  proposed_by: 'alice',
}

/** Preview DPPO, enter `license`, set "Approve and load now" if offered, and propose; return the proposal form. */
async function proposeSource(response: () => Response, license = '', approve = false) {
  await openForm({
    '/api/sources/preview': () => jsonResponse(200, PREVIEW),
    '/api/sources': response,
  })
  fill('Location', DPPO_LOCATION)
  fireEvent.click(screen.getByRole('button', { name: 'Preview' }))
  const propose = await screen.findByRole('form', { name: 'Propose source' })
  fireEvent.change(within(propose).getByLabelText('License'), { target: { value: license } })
  const box = within(propose).queryByRole('checkbox', { name: 'Approve and load now' }) as HTMLInputElement | null
  if (box !== null && box.checked !== approve) {
    fireEvent.click(box)
  }
  fireEvent.click(within(propose).getByRole('button', { name: 'Propose source' }))
  return propose
}

/** Wait for the proposal and return the body it sent. */
async function proposalBody() {
  await waitFor(() => expect(callsTo('/api/sources')).toBe(1))
  const init = requestTo('/api/sources')
  expect(init?.method).toBe('POST')
  return JSON.parse(init?.body as string) as unknown
}

test('sends the catalog entry and the trimmed license when proposing', async () => {
  await proposeSource(() => jsonResponse(201, SAVED), '  CC BY 4.0  ')
  expect(await proposalBody()).toEqual({ ...PREVIEW.entry, license: 'CC BY 4.0' })
})

test('leaves out an empty license when proposing', async () => {
  await proposeSource(() => jsonResponse(201, SAVED), '   ')
  expect(await proposalBody()).toEqual(PREVIEW.entry)
})

test('reports the saved source and allows no second proposal', async () => {
  const propose = await proposeSource(() => jsonResponse(201, SAVED))
  const status = await within(propose).findByRole('status')
  expect(status.textContent).toBe('The source dpp-core was saved with status proposed.')
  expect(within(propose).getByRole('link', { name: 'Sources' }).getAttribute('href')).toBe('/sources')
  expect(within(propose).getByRole('button', { name: 'Propose source' })).toHaveProperty('disabled', true)
})

test('reports the message of a conflicting proposal', async () => {
  const detail = "Source ID 'dpp-core' already exists"
  const propose = await proposeSource(() => jsonResponse(409, { detail }))
  const alert = await within(propose).findByRole('alert')
  expect(alert.textContent).toBe(`The proposal failed: ${detail}`)
})

test('tells users when proposing was disabled before saving', async () => {
  const propose = await proposeSource(() => jsonResponse(403, { detail: 'User proposals are disabled' }))
  const alert = await within(propose).findByRole('alert')
  expect(alert.textContent).toBe('Proposing sources is currently disabled.')
})

test('reports when the server cannot be reached for the proposal', async () => {
  const propose = await proposeSource(() => {
    throw new TypeError('Failed to fetch')
  })
  const alert = await within(propose).findByRole('alert')
  expect(alert.textContent).toBe('The proposal failed: the server could not be reached.')
})

test('starts the proposal again after checking the table again', async () => {
  await openForm({
    '/api/sources/preview': () => jsonResponse(200, TABLE_PREVIEW),
    '/api/overlaps': () => jsonResponse(200, OVERLAPS),
  })
  fill('Location', UCUM_LOCATION)
  fireEvent.click(screen.getByRole('button', { name: 'Preview' }))
  const propose = await screen.findByRole('form', { name: 'Propose source' })
  fireEvent.change(within(propose).getByLabelText('License'), { target: { value: 'UCUM License 1.1' } })
  fireEvent.click(within(propose).getByRole('button', { name: 'Check overlaps' }))
  await within(propose).findByRole('table', { name: 'Confirmed overlaps' })
  const settings = screen.getByRole('form', { name: 'Table settings' })
  fireEvent.click(within(settings).getByRole('button', { name: 'Check again' }))
  await waitFor(() => expect(screen.queryByRole('table', { name: 'Confirmed overlaps' })).toBeNull())
  expect(valueOf(screen.getByRole('form', { name: 'Propose source' }), 'License')).toBe('')
})

test('blocks proposing while the table is checked again', async () => {
  let answer: (response: Response) => void = () => undefined
  const answers = [
    () => jsonResponse(200, TABLE_PREVIEW),
    () =>
      new Promise<Response>((resolve) => {
        answer = resolve
      }) as unknown as Response,
  ]
  let calls = 0
  // As a user: without "Approve and load now", only the running check can block proposing.
  renderAt('/sources/new', {
    '/api/auth/me': BOB,
    '/api/settings': () => jsonResponse(200, { user_proposals_enabled: true }),
    '/api/sources/preview': () => answers[calls++](),
  })
  await screen.findByRole('textbox', { name: 'Location' })
  fill('Location', UCUM_LOCATION)
  fireEvent.click(screen.getByRole('button', { name: 'Preview' }))
  const settings = await screen.findByRole('form', { name: 'Table settings' })
  fireEvent.click(within(settings).getByRole('button', { name: 'Check again' }))
  const propose = screen.getByRole('form', { name: 'Propose source' })
  await waitFor(() =>
    expect(within(propose).getByRole('button', { name: 'Propose source' })).toHaveProperty('disabled', true),
  )
  expect(within(propose).getByRole('button', { name: 'Check overlaps' })).toHaveProperty('disabled', true)
  answer(jsonResponse(200, TABLE_PREVIEW))
  await waitFor(() =>
    expect(screen.getByRole('button', { name: 'Propose source' })).toHaveProperty('disabled', false),
  )
})

/** Preview DPPO as admin and return the proposal form. */
async function proposalForm() {
  await openForm({ '/api/sources/preview': () => jsonResponse(200, PREVIEW) })
  fill('Location', DPPO_LOCATION)
  fireEvent.click(screen.getByRole('button', { name: 'Preview' }))
  return screen.findByRole('form', { name: 'Propose source' })
}

test('offers admins to approve and load the source right away', async () => {
  const propose = await proposalForm()
  const box = within(propose).getByRole('checkbox', { name: 'Approve and load now' }) as HTMLInputElement
  expect(box.checked).toBe(true)
})

test('does not offer approving right away to other users', async () => {
  renderAt('/sources/new', {
    '/api/auth/me': BOB,
    '/api/settings': () => jsonResponse(200, { user_proposals_enabled: true }),
    '/api/sources/preview': () => jsonResponse(200, PREVIEW),
  })
  await screen.findByRole('textbox', { name: 'Location' })
  fill('Location', DPPO_LOCATION)
  fireEvent.click(screen.getByRole('button', { name: 'Preview' }))
  const propose = await screen.findByRole('form', { name: 'Propose source' })
  expect(within(propose).queryByRole('checkbox')).toBeNull()
})

test('needs a license to approve right away', async () => {
  const propose = await proposalForm()
  const button = within(propose).getByRole('button', { name: 'Propose source' }) as HTMLButtonElement
  expect(button.disabled).toBe(true)
  fireEvent.click(within(propose).getByRole('checkbox', { name: 'Approve and load now' }))
  expect(button.disabled).toBe(false)
})

test('sends approve with the license when approving right away', async () => {
  const approved = { ...SAVED, status: 'approved', license: 'CC BY 4.0' }
  const propose = await proposeSource(() => jsonResponse(201, approved), ' CC BY 4.0 ', true)
  expect(await proposalBody()).toEqual({ ...PREVIEW.entry, license: 'CC BY 4.0', approve: true })
  const status = await within(propose).findByRole('status')
  expect(status.textContent).toBe('The source dpp-core was saved with status approved.')
})

test('asks visitors to log in in German', async () => {
  renderAt('/sources/new')
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(screen.getByRole('heading', { level: 2, name: 'Quelle hinzufügen' })).toBeDefined()
  const link = await within(screen.getByRole('main')).findByRole('link', { name: 'Anmelden' })
  expect(link.getAttribute('href')).toBe('/login')
  expect(link.parentElement?.textContent).toBe('Anmelden, um eine Quelle vorzuschlagen.')
})

test('tells users in German when proposing sources is disabled', async () => {
  renderAt('/sources/new', { '/api/auth/me': BOB, '/api/settings': PROPOSALS_OFF })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(await screen.findByText('Das Vorschlagen von Quellen ist derzeit abgeschaltet.')).toBeTruthy()
})

test('shows in German that the settings are being loaded', async () => {
  renderAt('/sources/new', {
    '/api/auth/me': BOB,
    '/api/settings': () => new Promise<Response>(() => undefined) as unknown as Response,
  })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(await screen.findByText('Wird geladen …')).toBeTruthy()
})

test('reports in German when the settings cannot be loaded', async () => {
  renderAt('/sources/new', {
    '/api/auth/me': BOB,
    '/api/settings': () => jsonResponse(503, { detail: 'Unavailable' }),
  })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect((await screen.findByRole('alert')).textContent).toBe('Die Einstellungen konnten nicht geladen werden.')
})

test('shows the preview form in German', async () => {
  renderAt('/sources/new', { '/api/auth/me': ALICE })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(await screen.findByRole('textbox', { name: 'Ort' })).toBeTruthy()
  const format = screen.getByLabelText('Format')
  expect(within(format).getAllByRole('option')[0].textContent).toBe('Automatisch erkennen')
  expect(screen.getByRole('textbox', { name: 'Quell-ID' })).toBeTruthy()
  expect(screen.getByRole('textbox', { name: 'Präfix' })).toBeTruthy()
  expect(screen.getByRole('button', { name: 'Vorschau' })).toBeTruthy()
})

/** Open the form as admin in German and submit a location; the preview answers with `response`. */
async function submitPreviewInGerman(response: () => Response) {
  renderAt('/sources/new', { '/api/auth/me': ALICE, '/api/sources/preview': response })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  fireEvent.change(await screen.findByRole('textbox', { name: 'Ort' }), {
    target: { value: DPPO_LOCATION },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Vorschau' }))
}

test('reports the message of a rejected preview in German', async () => {
  const detail = 'The location is not allowed (only public http and https addresses)'
  await submitPreviewInGerman(() => jsonResponse(422, { detail }))
  expect((await screen.findByRole('alert')).textContent).toBe(`Die Vorschau ist fehlgeschlagen: ${detail}`)
})

test('tells users in German when proposing sources was disabled meanwhile', async () => {
  await submitPreviewInGerman(() => jsonResponse(403, { detail: 'User proposals are disabled' }))
  expect((await screen.findByRole('alert')).textContent).toBe(
    'Das Vorschlagen von Quellen ist derzeit abgeschaltet.',
  )
})

test('reports in German when the server cannot be reached for the preview', async () => {
  await submitPreviewInGerman(() => {
    throw new TypeError('Failed to fetch')
  })
  expect((await screen.findByRole('alert')).textContent).toBe(
    'Die Vorschau ist fehlgeschlagen: Der Server ist nicht erreichbar.',
  )
})

test('shows the overview and examples of a preview in German', async () => {
  await submitPreviewInGerman(() => jsonResponse(200, PREVIEW))
  expect(await screen.findByRole('heading', { level: 3, name: 'Vorschau' })).toBeTruthy()
  const overview = screen.getByRole('table', { name: 'Übersicht' })
  expect(within(overview).getByRole('row', { name: 'Typ rdf' })).toBeTruthy()
  expect(within(overview).getByRole('row', { name: 'ID dpp-core' })).toBeTruthy()
  expect(within(overview).getByRole('row', { name: 'Präfix dpp-core:' })).toBeTruthy()
  expect(within(overview).getByRole('row', { name: 'Begriffe 8' })).toBeTruthy()
  expect(within(overview).getByRole('row', { name: 'Vollständig Ja' })).toBeTruthy()
  const examples = screen.getByRole('table', { name: 'Beispiele' })
  const headers = within(examples).getAllByRole('columnheader').map((header) => header.textContent)
  expect(headers).toEqual(['Semantic ID', 'Name', 'Beschreibung', 'Eigenschaften'])
})

test('lists the warnings of a preview in German', async () => {
  const warnings = ['The prefix dpp-core: is already used.']
  await submitPreviewInGerman(() => jsonResponse(200, { ...PREVIEW, warnings }))
  const list = await screen.findByRole('list', { name: 'Warnungen' })
  expect(within(list).getByRole('listitem').textContent).toBe(warnings[0])
})

test('shows an incomplete preview in German', async () => {
  await submitPreviewInGerman(() =>
    jsonResponse(200, { ...PREVIEW, complete: false, concepts: null, examples: null }),
  )
  const overview = await screen.findByRole('table', { name: 'Übersicht' })
  expect(within(overview).getByRole('row', { name: 'Vollständig Nein' })).toBeTruthy()
})

test('shows facts and entry on demand in German', async () => {
  await submitPreviewInGerman(() => jsonResponse(200, PREVIEW))
  expect((await screen.findByText('Fakten')).closest('details')).toBeTruthy()
  expect(screen.getByText('Katalogeintrag').closest('details')).toBeTruthy()
})

test('shows the table settings in German', async () => {
  await submitPreviewInGerman(() => jsonResponse(200, TABLE_PREVIEW))
  const settings = await screen.findByRole('form', { name: 'Tabelleneinstellungen' })
  expect(valueOf(settings, 'Blatt')).toBe('Example UCUM v1.5 2020_June')
  expect(valueOf(settings, 'Kopfzeile')).toBe('2')
  expect(valueOf(settings, 'Kennung')).toBe('UCUM_CODE')
  expect(valueOf(settings, 'Name')).toBe(UCUM_NAME)
  expect(valueOf(settings, 'Beschreibung')).toBe('Comment')
  expect(valueOf(settings, 'Gleichsetzung')).toBe('')
  expect(optionsOf(settings, 'Kennung')[0]).toBe('Spalte wählen')
  expect(optionsOf(settings, 'Gleichsetzung')[0]).toBe('— keine —')
  expect(within(settings).getByRole('button', { name: 'Erneut prüfen' })).toBeTruthy()
})

test('offers a delimiter for csv tables in German', async () => {
  await submitPreviewInGerman(() => jsonResponse(200, csvPreview()))
  const settings = await screen.findByRole('form', { name: 'Tabelleneinstellungen' })
  expect(optionsOf(settings, 'Trennzeichen')).toEqual([
    'Automatisch erkennen',
    'Komma (,)',
    'Semikolon (;)',
    'Tabulator',
    'Senkrechter Strich (|)',
  ])
})

test('lists the columns of the file in German', async () => {
  await submitPreviewInGerman(() => jsonResponse(200, TABLE_PREVIEW))
  const settings = await screen.findByRole('form', { name: 'Tabelleneinstellungen' })
  const table = within(settings).getByRole('table', { name: 'Spalten in der Datei' })
  const headers = within(table).getAllByRole('columnheader').map((header) => header.textContent)
  expect(headers).toEqual(['Spalte', 'Beispiele'])
})

/** Preview DPPO as admin in German and return the proposal form. */
async function proposalFormInGerman(responses: Responses = {}, preview: unknown = PREVIEW) {
  renderAt('/sources/new', {
    '/api/auth/me': ALICE,
    '/api/sources/preview': () => jsonResponse(200, preview),
    ...responses,
  })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  fireEvent.change(await screen.findByRole('textbox', { name: 'Ort' }), {
    target: { value: DPPO_LOCATION },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Vorschau' }))
  return screen.findByRole('form', { name: 'Quelle vorschlagen' })
}

test('shows the proposal form in German', async () => {
  const facts = { triples: 98, licenses_in_file: [DPPO_LICENSE] }
  const propose = await proposalFormInGerman({}, { ...PREVIEW, facts })
  expect(
    within(propose).getByRole('textbox', {
      name: 'Lizenz',
      description: `In der Datei genannte Lizenzen: ${DPPO_LICENSE}`,
    }),
  ).toBeTruthy()
  expect(within(propose).getByRole('checkbox', { name: 'Jetzt freigeben und laden' })).toBeTruthy()
  expect(within(propose).getByRole('button', { name: 'Überschneidungen prüfen' })).toBeTruthy()
  expect(within(propose).getByRole('button', { name: 'Quelle vorschlagen' })).toBeTruthy()
})

/** Check the overlaps in the German proposal form; the check answers with `response`. */
async function checkOverlapsInGerman(response: () => Response) {
  const propose = await proposalFormInGerman({ '/api/overlaps': response })
  fireEvent.click(within(propose).getByRole('button', { name: 'Überschneidungen prüfen' }))
  return propose
}

test('shows in German that the overlaps are being checked', async () => {
  const propose = await checkOverlapsInGerman(
    () => new Promise<Response>(() => undefined) as unknown as Response,
  )
  expect(await within(propose).findByText('Überschneidungen werden geprüft …')).toBeTruthy()
})

test('shows the overlaps of the new source in German', async () => {
  const propose = await checkOverlapsInGerman(() => jsonResponse(200, OVERLAPS))
  const table = await within(propose).findByRole('table', { name: 'Bestätigte Überschneidungen' })
  const headers = within(table).getAllByRole('columnheader').map((header) => header.textContent)
  expect(headers).toEqual(['Begriff', 'Andere Quelle', 'Anderer Begriff'])
})

test('reports failures of the overlap check in German', async () => {
  const propose = await checkOverlapsInGerman(() => jsonResponse(500, { detail: 'Internal Server Error' }))
  expect((await within(propose).findByRole('alert')).textContent).toBe(
    'Die Überschneidungsprüfung ist fehlgeschlagen (Status 500).',
  )
})

test('tells users in German when proposing was disabled before the overlap check', async () => {
  const propose = await checkOverlapsInGerman(() =>
    jsonResponse(403, { detail: 'User proposals are disabled' }),
  )
  expect((await within(propose).findByRole('alert')).textContent).toBe(
    'Das Vorschlagen von Quellen ist derzeit abgeschaltet.',
  )
})

/** Enter a license in the German proposal form and propose; the proposal answers with `response`. */
async function proposeInGerman(response: () => Response) {
  const propose = await proposalFormInGerman({ '/api/sources': response })
  fireEvent.change(within(propose).getByLabelText('Lizenz'), { target: { value: 'CC BY 4.0' } })
  fireEvent.click(within(propose).getByRole('button', { name: 'Quelle vorschlagen' }))
  return propose
}

test('reports the saved source in German', async () => {
  const approved = { ...SAVED, status: 'approved', license: 'CC BY 4.0' }
  const propose = await proposeInGerman(() => jsonResponse(201, approved))
  expect((await within(propose).findByRole('status')).textContent).toBe(
    'Die Quelle dpp-core wurde mit dem Status approved gespeichert.',
  )
  expect(within(propose).getByRole('link', { name: 'Quellen' }).getAttribute('href')).toBe('/sources')
})

test('reports the message of a conflicting proposal in German', async () => {
  const detail = "Source ID 'dpp-core' already exists"
  const propose = await proposeInGerman(() => jsonResponse(409, { detail }))
  expect((await within(propose).findByRole('alert')).textContent).toBe(
    `Der Vorschlag ist fehlgeschlagen: ${detail}`,
  )
})

test('reports in German when the server cannot be reached for the proposal', async () => {
  const propose = await proposeInGerman(() => {
    throw new TypeError('Failed to fetch')
  })
  expect((await within(propose).findByRole('alert')).textContent).toBe(
    'Der Vorschlag ist fehlgeschlagen: Der Server ist nicht erreichbar.',
  )
})

const DUPLICATE_OF_DPPO = `Location '${DPPO_LOCATION}' is already used by source 'dppo'`

/** First answer: the location is used by another source; second answer: saved as approved. */
function duplicateThenSaved(): () => Response {
  let calls = 0
  return () => {
    calls += 1
    return calls === 1
      ? jsonResponse(409, { detail: { message: 'Same location', duplicates: [DUPLICATE_OF_DPPO] } })
      : jsonResponse(201, { ...SAVED, status: 'approved', license: 'CC BY 4.0' })
  }
}

function proposalBodies(): unknown[] {
  return requestsTo('/api/sources').map((init) => JSON.parse(String(init?.body)))
}

test('asks to confirm approving right away when another source uses the same location', async () => {
  const propose = await proposeSource(duplicateThenSaved(), 'CC BY 4.0', true)

  expect((await within(propose).findByRole('alert')).textContent).toBe(
    `Another source uses the same location:${DUPLICATE_OF_DPPO}`,
  )
  const button = within(propose).getByRole('button', { name: 'Propose source' }) as HTMLButtonElement
  expect(button.disabled).toBe(true)
  fireEvent.click(within(propose).getByRole('checkbox', { name: 'Use the same location anyway' }))
  expect(button.disabled).toBe(false)
  fireEvent.click(button)

  expect((await within(propose).findByRole('status')).textContent).toBe(
    'The source dpp-core was saved with status approved.',
  )
  expect(proposalBodies()).toEqual([
    { ...PREVIEW.entry, license: 'CC BY 4.0', approve: true },
    { ...PREVIEW.entry, license: 'CC BY 4.0', approve: true, confirm_duplicate: true },
  ])
})

test('lets admins propose without approving when the location is used', async () => {
  const propose = await proposeSource(duplicateThenSaved(), 'CC BY 4.0', true)
  await within(propose).findByRole('alert')
  const button = within(propose).getByRole('button', { name: 'Propose source' }) as HTMLButtonElement
  expect(button.disabled).toBe(true)

  fireEvent.click(within(propose).getByRole('checkbox', { name: 'Approve and load now' }))
  expect(button.disabled).toBe(false)
  fireEvent.click(button)

  await within(propose).findByRole('status')
  expect(proposalBodies()[1]).toEqual({ ...PREVIEW.entry, license: 'CC BY 4.0' })
})

test('asks in German to confirm approving right away with a used location', async () => {
  const propose = await proposeSource(duplicateThenSaved(), 'CC BY 4.0', true)
  await within(propose).findByRole('alert')
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))

  expect(within(propose).getByRole('alert').textContent).toBe(
    `Eine andere Quelle nutzt denselben Ort:${DUPLICATE_OF_DPPO}`,
  )
  expect(within(propose).getByRole('checkbox', { name: 'Gleichen Ort trotzdem verwenden' })).toBeDefined()
})


test('starts the preview for a location given in the address', async () => {
  renderAt(`/sources/new?location=${encodeURIComponent(DPPO_LOCATION)}&format=turtle`, {
    '/api/auth/me': ALICE,
    '/api/sources/preview': () => jsonResponse(200, PREVIEW),
  })
  const request = await previewRequest()
  expect(JSON.parse(String(request?.body))).toEqual({ location: DPPO_LOCATION, format: 'turtle' })
  expect(await screen.findByText('dpp-core:Component')).toBeTruthy()
  expect(valueOf(screen.getByRole('main'), 'Location')).toBe(DPPO_LOCATION)
  expect(valueOf(screen.getByRole('main'), 'Format')).toBe('turtle')
})

test('ignores an unknown format given in the address', async () => {
  renderAt(`/sources/new?location=${encodeURIComponent(DPPO_LOCATION)}&format=html`, {
    '/api/auth/me': ALICE,
    '/api/sources/preview': () => jsonResponse(200, PREVIEW),
  })
  const request = await previewRequest()
  expect(JSON.parse(String(request?.body))).toEqual({ location: DPPO_LOCATION })
})

test('starts no preview without a location in the address', async () => {
  await openForm({ '/api/sources/preview': () => jsonResponse(200, PREVIEW) })
  expect(callsTo('/api/sources/preview')).toBe(0)
})
