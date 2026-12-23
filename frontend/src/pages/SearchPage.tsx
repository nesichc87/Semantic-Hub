import { type KeyboardEvent, useEffect, useLayoutEffect, useRef, useState } from 'react'
import 'katex/dist/katex.min.css'
import { apiFetch } from '../api'
import { failureText, unreachableText } from '../failures'
import { useText } from '../language-context'
import type { Translate } from '../texts'

/** A property in the format "original". */
interface OriginalProperty {
  semantic_id: string
  data_type: string | null
  unit: string | null
}

/** Unit values in the format "original". */
type OriginalUnit = {
  symbol: string | null
  quantity_kind: string | null
  specific_unit_id: string | null
  classification_system: string | null
}

/** A resolved term in the format "original" (GET /api/resolve/{id}?format=original). */
interface OriginalConcept {
  semantic_id: string
  source: string
  name: string | null
  description: string | null
  data_type: string | null
  properties: OriginalProperty[]
   // Optional, so that an answer without provenance still shows.
  provenance?: { source_reference?: string | null } | null
  // Optional, so that an answer without these fields still shows.
  equivalents?: string[]
  unit?: OriginalUnit | null
}

/** A property in the format "iec61360". */
interface IecProperty {
  semantic_id: string
  data_type: string | null
}

/** Unit values in the format "iec61360". */
type IecUnit = {
  symbol: string | null
  quantity_id: string | null
  specific_unit_id: string | null
  classification_system: string | null
}

/** A resolved term in the format "iec61360". */
interface IecConcept {
  semantic_id: string
  preferred_name: string | null
  definition: string | null
  source_of_definition: string | null
  data_type: string | null
  properties: IecProperty[]
  // Optional, so that an answer without these fields still shows.
  is_case_of?: string[]
  unit?: IecUnit | null
}

interface Resolved {
  original: OriginalConcept
  iec: IecConcept
}

type Value = string | null | undefined

function resolveUrl(semanticId: string, format: 'original' | 'iec61360'): string {
  return `/api/resolve/${encodeURIComponent(semanticId)}?format=${format}`
}

function propertyCount(properties: unknown[], t: Translate): string {
  return properties.length === 1 ? t('search.propertyOne') : t('search.propertyOther', { count: properties.length })
}

/** One key and its value; a missing value is shown as null. */
function Field({ name, value }: { name: string; value: Value }) {
  const missing = value === null || value === undefined
  return (
    <>
      <dt>{name}</dt>
      <dd className={missing ? 'null' : undefined}>{missing ? 'null' : value}</dd>
    </>
  )
}

/** A table cell; a missing value is shown as null. */
function Cell({ value }: { value: Value }) {
  const missing = value === null || value === undefined
  return <td className={missing ? 'null' : 'code'}>{missing ? 'null' : value}</td>
}

/** One key with one line per value; an empty list is shown as []. */
function ListField({ name, values }: { name: string; values: string[] | undefined }) {
  const lines = values ?? []
  return (
    <>
      <dt>{name}</dt>
      {lines.length === 0 ? <dd>[]</dd> : lines.map((value) => <dd key={value}>{value}</dd>)}
    </>
  )
}

/** The unit values as unit.<key>; a term without unit values shows unit as null. */
function UnitFields({ unit }: { unit: OriginalUnit | IecUnit | null | undefined }) {
  if (unit === null || unit === undefined) {
    return <Field name="unit" value={null} />
  }
  return (
    <>
      {Object.entries(unit).map(([key, value]) => (
        <Field key={key} name={`unit.${key}`} value={value} />
      ))}
    </>
  )
}

/** Formulas in descriptions: $$…$$ as a display formula, $…$ inline (as in QUDT). */
const MATH_DELIMITERS = [
  { left: '$$', right: '$$', display: true },
  { left: '$', right: '$', display: false },
]

let mathLoader: Promise<(element: HTMLElement) => void> | undefined

/** Loads KaTeX once, on first use, so that it stays out of the main bundle. */
function loadMath(): Promise<(element: HTMLElement) => void> {
  mathLoader ??= import('katex/contrib/auto-render').then(
    (module) => (element: HTMLElement) =>
      module.default(element, { delimiters: MATH_DELIMITERS, throwOnError: false }),
  )
  return mathLoader
}

/** A description; formulas are shown with KaTeX, an invalid formula as marked source text. */
function TextField({ name, value }: { name: string; value: Value }) {
  const ref = useRef<HTMLElement>(null)
  useLayoutEffect(() => {
    const element = ref.current
    let current = true
    if (element !== null && value !== null && value !== undefined) {
      // The content is set here, not by React, because KaTeX replaces the text with its own elements.
      element.textContent = value
      if (value.includes('$')) {
        void loadMath().then((render) => {
          if (current) {
            render(element)
          }
        })
      }
    }
    return () => {
      current = false
    }
  }, [value])
  if (value === null || value === undefined) {
    return <Field name={name} value={value} />
  }
  return (
    <>
      <dt>{name}</dt>
      <dd ref={ref} />
    </>
  )
}

type PickId = (semanticId: string) => void

/** The properties with their data type in the source and in IEC 61360; a click on an ID resolves it. */
function PropertyTable({ original, iec, onPick }: Resolved & { onPick: PickId }) {
  const { t } = useText()
  if (original.properties.length === 0) {
    return null
  }
  const iecTypes = new Map(iec.properties.map((property) => [property.semantic_id, property.data_type]))
  return (
    <table>
      <caption>{t('search.propertiesCaption', { count: original.properties.length })}</caption>
      <thead>
        <tr>
          <th>semantic_id</th>
          <th>{t('search.dataTypeSource')}</th>
          <th>data_type (IEC 61360)</th>
          <th>unit</th>
        </tr>
      </thead>
      <tbody>
        {original.properties.map((property) => (
          <tr key={property.semantic_id}>
            <td className="code">
              <button type="button" className="link" onClick={() => onPick(property.semantic_id)}>
                {property.semantic_id}
              </button>
            </td>
            <Cell value={property.data_type} />
            <Cell value={iecTypes.get(property.semantic_id)} />
            <Cell value={property.unit} />
          </tr>
        ))}
      </tbody>
    </table>
  )
}

/** The resolved term in both formats, side by side. */
function ResolvedView({ original, iec, onPick }: Resolved & { onPick: PickId }) {
  const { t } = useText()
  return (
    <>
      <h3>{original.semantic_id}</h3>
      <p>
        {t('search.source')} <span className="code">{original.source}</span>
      </p>
      <div className="views">
        <article aria-labelledby="view-original">
          <h4 id="view-original">format=original</h4>
          <dl>
            <Field name="semantic_id" value={original.semantic_id} />
            <Field name="source" value={original.source} />
            <Field name="name" value={original.name} />
            <TextField name="description" value={original.description} />
            <Field name="data_type" value={original.data_type} />
            <Field name="provenance" value={original.provenance?.source_reference} />
            <Field name="properties" value={propertyCount(original.properties, t)} />
            <ListField name="equivalents" values={original.equivalents} />
            <UnitFields unit={original.unit} />
          </dl>
        </article>
        <article aria-labelledby="view-iec">
          <h4 id="view-iec">format=iec61360</h4>
          <dl>
            <Field name="semantic_id" value={iec.semantic_id} />
            <Field name="preferred_name" value={iec.preferred_name} />
            <TextField name="definition" value={iec.definition} />
            <Field name="source_of_definition" value={iec.source_of_definition} />
            <Field name="data_type" value={iec.data_type} />
            <Field name="properties" value={propertyCount(iec.properties, t)} />
            <ListField name="is_case_of" values={iec.is_case_of} />
            <UnitFields unit={iec.unit} />
          </dl>
        </article>
      </div>
      <p>{t('search.nullHint')}</p>
      <PropertyTable original={original} iec={iec} onPick={onPick} />
    </>
  )
}

/** An ID that no term has, with an ID that differs only in letter case, if there is one. */
function NotFoundView({
  semanticId,
  variant,
  onPick,
}: {
  semanticId: string
  variant: string | null
  onPick: PickId
}) {
  const { t } = useText()
  return (
    <>
      <h3>{semanticId}</h3>
      <p>{t('search.notFound')}</p>
      {variant && (
        <p>
          {t('search.didYouMean')}{' '}
          <button type="button" className="link" onClick={() => onPick(variant)}>
            {variant}
          </button>
          ?
        </p>
      )}
    </>
  )
}

type Outcome =
  | ({ kind: 'found' } & Resolved)
  | { kind: 'not-found'; semanticId: string; variant: string | null }
  | { kind: 'failed'; message: string }

/** Suggestions start from this many typed characters. */
const SUGGEST_MIN_CHARS = 2

/** Wait this long after the last keystroke before asking for suggestions. */
const SUGGEST_DELAY_MS = 250

/** Number of suggestions shown. */
const SUGGEST_LIMIT = 10

/** Search and exact resolution of semantic IDs; the start page. */
function SearchPage() {
  const { t } = useText()
  const [query, setQuery] = useState('')
  const [outcome, setOutcome] = useState<Outcome | null>(null)
  const [busy, setBusy] = useState(false)
  // Only the answer to the latest request is shown.
  const latest = useRef(0)
  // null: no list is shown; otherwise the typed text and the IDs the API suggests for it.
  const [suggestions, setSuggestions] = useState<{ text: string; ids: string[] } | null>(null)
  // Only the answer to the latest suggestion request is shown.
  const latestSuggest = useRef(0)
  const suggestTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)
  // Index of the suggestion marked with the arrow keys; -1: none.
  const [marked, setMarked] = useState(-1)
  const listShown = suggestions !== null && suggestions.ids.length > 0

  // No suggestion request after the page is left.
  useEffect(() => () => clearTimeout(suggestTimer.current), [])

  /** Ask for suggestions; the API ranks them across all sources. */
  async function suggest(text: string) {
    const request = ++latestSuggest.current
    try {
      const response = await apiFetch(`/api/suggest?query=${encodeURIComponent(text)}`)
      const ids = response.ok ? ((await response.json()) as { results: string[] }).results : null
      if (request === latestSuggest.current) {
        setSuggestions(ids && { text, ids })
        setMarked(-1)
      }
    } catch {
      // Without an answer there are simply no suggestions.
      if (request === latestSuggest.current) {
        setSuggestions(null)
      }
    }
  }

  /** Take the typed text and ask for suggestions once typing pauses. */
  function changeQuery(value: string) {
    setQuery(value)
    clearTimeout(suggestTimer.current)
    const text = value.trim()
    if (text.length < SUGGEST_MIN_CHARS) {
      closeSuggestions()
      return
    }
    suggestTimer.current = setTimeout(() => void suggest(text), SUGGEST_DELAY_MS)
  }

  /** Hide the list; a pending or running request no longer shows it. */
  function closeSuggestions() {
    clearTimeout(suggestTimer.current)
    latestSuggest.current++
    setSuggestions(null)
    setMarked(-1)
  }

  /** Escape closes the suggestions; the arrow keys move the mark, the focus stays in the field. */
  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === 'Escape' && suggestions) {
      // Keep the typed text; a second Escape clears the field as usual.
      event.preventDefault()
      closeSuggestions()
      return
    }
    if (!suggestions || suggestions.ids.length === 0) {
      return
    }
    const last = Math.min(suggestions.ids.length, SUGGEST_LIMIT) - 1
    if (event.key === 'ArrowDown') {
      event.preventDefault()
      setMarked((index) => Math.min(index + 1, last))
    } else if (event.key === 'ArrowUp') {
      event.preventDefault()
      setMarked((index) => Math.max(index - 1, -1))
    }
  }

  // A press outside the search form and the list closes the list; a layout effect, so the listener is there as soon as the list is shown.
  useLayoutEffect(() => {
    if (!suggestions) {
      return
    }
    function closeOnOutsidePress(event: MouseEvent) {
      if (!(event.target instanceof Element && event.target.closest('form[role="search"], .suggestions'))) {
        closeSuggestions()
      }
    }
    document.addEventListener('mousedown', closeOnOutsidePress)
    return () => document.removeEventListener('mousedown', closeOnOutsidePress)
  }, [suggestions])

  /** Look for an ID that differs only in letter case, searching for the part after the last colon. */
  async function findCaseVariant(semanticId: string, request: number) {
    const colon = semanticId.lastIndexOf(':')
    if (colon <= 0 || colon === semanticId.length - 1) {
      return
    }
    try {
      const response = await apiFetch(`/api/suggest?query=${encodeURIComponent(semanticId.slice(colon + 1))}`)
      if (!response.ok) {
        return
      }
      const { results } = (await response.json()) as { results: string[] }
      const wanted = semanticId.toLowerCase()
      const variant = results.find((id) => id !== semanticId && id.toLowerCase() === wanted)
      if (variant && request === latest.current) {
        setOutcome({ kind: 'not-found', semanticId, variant })
      }
    } catch {
      // Without an answer there is simply no hint.
    }
  }

  async function resolve(semanticId: string) {
    const request = ++latest.current
    closeSuggestions()
    setBusy(true)
    try {
      const [originalResponse, iecResponse] = await Promise.all([
        apiFetch(resolveUrl(semanticId, 'original')),
        apiFetch(resolveUrl(semanticId, 'iec61360')),
      ])
      if (request !== latest.current) {
        return
      }
      if (originalResponse.status === 404 || iecResponse.status === 404) {
        setOutcome({ kind: 'not-found', semanticId, variant: null })
        void findCaseVariant(semanticId, request)
        return
      }
      if (!originalResponse.ok || !iecResponse.ok) {
        const failed = originalResponse.ok ? iecResponse : originalResponse
        // 403 is not used by the resolve endpoint, but failureText needs a text for it.
        const message = await failureText(failed, t('search.action'), [422, 503], t('search.forbidden'), t)
        if (request === latest.current) {
          setOutcome({ kind: 'failed', message })
        }
        return
      }
      const original = ((await originalResponse.json()) as { result: OriginalConcept }).result
      const iec = ((await iecResponse.json()) as { result: IecConcept }).result
      if (request === latest.current) {
        setOutcome({ kind: 'found', original, iec })
      }
    } catch {
      if (request === latest.current) {
        setOutcome({ kind: 'failed', message: unreachableText(t('search.action'), t) })
      }
    } finally {
      if (request === latest.current) {
        setBusy(false)
      }
    }
  }

  function pick(semanticId: string) {
    setQuery(semanticId)
    void resolve(semanticId)
  }

  return (
    <section>
      <h2>{t('search.title')}</h2>
      <form
        role="search"
        onSubmit={(event) => {
          event.preventDefault()
          if (suggestions && marked >= 0) {
            pick(suggestions.ids[marked])
            return
          }
          const semanticId = query.trim()
          if (semanticId) {
            void resolve(semanticId)
          }
        }}
      >
        <label>
          Semantic ID
          <input
            type="search"
            name="semantic_id"
            value={query}
            onChange={(event) => changeQuery(event.target.value)}
            onKeyDown={handleKeyDown}
            role="combobox"
            aria-autocomplete="list"
            aria-expanded={listShown}
            aria-controls={listShown ? 'suggestions' : undefined}
            aria-activedescendant={marked >= 0 ? `suggestion-${marked}` : undefined}
            placeholder={t('search.placeholder')}
            autoComplete="off"
            spellCheck={false}
          />
        </label>
        <button type="submit" disabled={busy}>
          {t('search.resolve')}
        </button>
      </form>
      {suggestions && (
        <div className="suggestions">
          {suggestions.ids.length === 0 ? (
            <p>{t('search.noSuggestions', { text: suggestions.text })}</p>
          ) : (
            <ul id="suggestions" role="listbox" aria-label={t('search.suggestions')}>
              {suggestions.ids.slice(0, SUGGEST_LIMIT).map((id, index) => (
                <li
                  key={id}
                  id={`suggestion-${index}`}
                  role="option"
                  aria-selected={index === marked}
                  // Keep the focus in the field, as in a combobox.
                  onMouseDown={(event) => event.preventDefault()}
                  onClick={() => pick(id)}
                >
                  {id}
                </li>
              ))}
            </ul>
          )}
          {suggestions.ids.length > SUGGEST_LIMIT && <p>{t('search.more', { count: suggestions.ids.length - SUGGEST_LIMIT })}</p>}
        </div>
      )}
      {outcome?.kind === 'found' && <ResolvedView original={outcome.original} iec={outcome.iec} onPick={pick} />}
      {outcome?.kind === 'not-found' && (
        <NotFoundView semanticId={outcome.semanticId} variant={outcome.variant} onPick={pick} />
      )}
      {outcome?.kind === 'failed' && <p role="alert">{outcome.message}</p>}
    </section>
  )
}

export default SearchPage
