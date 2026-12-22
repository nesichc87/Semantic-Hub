import { cleanup, fireEvent, screen, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { ALICE, callsTo, jsonResponse, renderAt, requestTo } from '../test-utils'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  localStorage.clear()
})

const CONTEXT_LOCATION = 'https://untp.unece.org/artefacts/contexts/v0.8.0/untp-context.jsonld'
const SCHEMA_FILE = 'https://schema.org/version/latest/schemaorg-current-https.ttl'

/**
 * Three rows of the real answer for the UNTP context v0.8.0 (21.12.2026); the catalog hit
 * for untp is made up, as if UNTP had already been added.
 */
const ANALYSIS = {
  namespaces: [
    {
      namespace: 'https://test.uncefact.org/vocabulary/',
      prefix: 'unece',
      references: 489,
      hits: [],
      try_preview: true,
    },
    {
      namespace: 'https://schema.org/',
      prefix: 'schema',
      references: 138,
      hits: [
        {
          origin: 'table',
          source_id: null,
          status: null,
          locations: [SCHEMA_FILE],
          format: 'turtle',
          license: 'CC BY-SA 3.0 (schema.org terms and conditions)',
        },
      ],
      try_preview: false,
    },
    {
      namespace: 'https://vocabulary.uncefact.org/untp/',
      prefix: 'untp',
      references: 3,
      hits: [
        {
          origin: 'catalog',
          source_id: 'untp',
          status: 'active',
          locations: ['https://vocabulary.uncefact.org/untp/'],
          format: 'json-ld',
          license: 'Example license',
        },
      ],
      try_preview: false,
    },
  ],
  imports: [],
  warnings: [],
}

/** Open the page as admin, enter the context and analyse it. */
async function analyse(response: () => Response) {
  renderAt('/sources/context', { '/api/auth/me': ALICE, '/api/sources/context': response })
  const input = await screen.findByRole('textbox', { name: 'Location of the context' })
  fireEvent.change(input, { target: { value: CONTEXT_LOCATION } })
  fireEvent.click(screen.getByRole('button', { name: 'Analyse' }))
}

/** The table row of a namespace. */
async function rowOf(namespace: string) {
  const cell = await screen.findByRole('cell', { name: namespace })
  return cell.closest('tr') as HTMLElement
}

test('asks visitors to log in', async () => {
  renderAt('/sources/context')
  const main = screen.getByRole('main')
  const link = await within(main).findByRole('link', { name: 'Log in' })
  expect(link.getAttribute('href')).toBe('/login')
})

test('links to the page in the navigation for logged-in users', async () => {
  renderAt('/sources', { '/api/auth/me': ALICE })
  const nav = screen.getByRole('navigation')
  const link = await within(nav).findByRole('link', { name: 'From context' })
  expect(link.getAttribute('href')).toBe('/sources/context')
})

test('sends the location of the context', async () => {
  await analyse(() => jsonResponse(200, ANALYSIS))
  await rowOf('https://schema.org/')
  expect(JSON.parse(String(requestTo('/api/sources/context')?.body))).toEqual({
    location: CONTEXT_LOCATION,
  })
})

test('lists the namespaces with prefix and references', async () => {
  await analyse(() => jsonResponse(200, ANALYSIS))
  const row = await rowOf('https://test.uncefact.org/vocabulary/')
  expect(within(row).getByText('unece')).toBeDefined()
  expect(within(row).getByText('489')).toBeDefined()
})

test('links a namespace without hits to the preview of the namespace itself', async () => {
  await analyse(() => jsonResponse(200, ANALYSIS))
  const row = await rowOf('https://test.uncefact.org/vocabulary/')
  const link = within(row).getByRole('link', { name: 'Preview' })
  expect(link.getAttribute('href')).toBe(
    `/sources/new?location=${encodeURIComponent('https://test.uncefact.org/vocabulary/')}`,
  )
})

test('links a namespace from the download table to the preview of its file', async () => {
  await analyse(() => jsonResponse(200, ANALYSIS))
  const row = await rowOf('https://schema.org/')
  expect(within(row).getByText('Download table')).toBeDefined()
  const link = within(row).getByRole('link', { name: 'Preview' })
  expect(link.getAttribute('href')).toBe(
    `/sources/new?location=${encodeURIComponent(SCHEMA_FILE)}&format=turtle`,
  )
})

test('shows sources that already cover a namespace without a preview link', async () => {
  await analyse(() => jsonResponse(200, ANALYSIS))
  const row = await rowOf('https://vocabulary.uncefact.org/untp/')
  expect(within(row).getByText('untp (active)')).toBeDefined()
  expect(within(row).queryByRole('link', { name: 'Preview' })).toBeNull()
})

test('shows why a context could not be analysed', async () => {
  await analyse(() => jsonResponse(422, { detail: 'Data is not a JSON-LD context' }))
  const alert = await screen.findByRole('alert')
  expect(alert.textContent).toContain('Data is not a JSON-LD context')
})



test('analyses the context given in the address', async () => {
  renderAt(`/sources/context?location=${encodeURIComponent(CONTEXT_LOCATION)}`, {
    '/api/auth/me': ALICE,
    '/api/sources/context': () => jsonResponse(200, ANALYSIS),
  })
  await rowOf('https://schema.org/')
  expect(JSON.parse(String(requestTo('/api/sources/context')?.body))).toEqual({
    location: CONTEXT_LOCATION,
  })
  const input = screen.getByRole('textbox', { name: 'Location of the context' }) as HTMLInputElement
  expect(input.value).toBe(CONTEXT_LOCATION)
})

test('starts no analysis without a location in the address', async () => {
  renderAt('/sources/context', { '/api/auth/me': ALICE })
  await screen.findByRole('textbox', { name: 'Location of the context' })
  expect(callsTo('/api/sources/context')).toBe(0)
})