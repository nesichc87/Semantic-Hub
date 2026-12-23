import { useId } from 'react'
import { useText } from '../language-context'
import type { Translate } from '../texts'

/** A pair of concepts from two sources (ConfirmedPair in the API). */
export interface OverlapPair {
  source_a: string
  a: string
  source_b: string
  b: string
}

/** The answer of GET and POST /api/overlaps (OverlapReport in the API). */
export interface OverlapReport {
  confirmed: OverlapPair[]
  external: { namespace: string; references: number }[]
  candidates: (OverlapPair & { name: string })[]
  skipped: { source: string; reason: string }[]
}

/** Most candidates that are listed; the others are only counted. */
const CANDIDATE_LIMIT = 20

/** Column headings of a pair; with a source ID, its own source is not shown. */
function pairColumns(t: Translate, sourceId?: string): string[] {
  const own = [t('overlaps.concept'), t('overlaps.otherSource'), t('overlaps.otherConcept')]
  return sourceId === undefined ? [t('overlaps.source'), ...own] : own
}

/**
 * The cells of a pair. With a source ID the concept of that source comes first
 * ([concept, other source, other concept]); without one the pair is shown as given.
 */
function pairCells(pair: OverlapPair, sourceId?: string): string[] {
  if (sourceId === undefined) {
    return [pair.source_a, pair.a, pair.source_b, pair.b]
  }
  return pair.source_a === sourceId
    ? [pair.a, pair.source_b, pair.b]
    : [pair.b, pair.source_a, pair.a]
}

/**
 * An overlap report. With `sourceId` (a new source) its concepts are shown first;
 * without it (the report of all sources) both sides of a pair are shown alike.
 */
export function OverlapResult({ report, sourceId }: { report: OverlapReport; sourceId?: string }) {
  const { t } = useText()
  const skippedId = useId()
  const { confirmed, external, candidates, skipped } = report
  const found = confirmed.length + external.length + candidates.length > 0
  const columns = pairColumns(t, sourceId)
  return (
    <>
      {!found && <p>{t('overlaps.none')}</p>}
      {confirmed.length > 0 && (
        <table>
          <caption>{t('overlaps.confirmed')}</caption>
          <thead>
            <tr>
              {columns.map((column) => (
                <th key={column}>{column}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {confirmed.map((pair) => {
              const cells = pairCells(pair, sourceId)
              return (
                <tr key={cells.join(' ')}>
                  {cells.map((cell, index) => (
                    <td key={columns[index]} className="code">
                      {cell}
                    </td>
                  ))}
                </tr>
              )
            })}
          </tbody>
        </table>
      )}
      {candidates.length > 0 && (
        <>
          <table>
            <caption>{t('overlaps.candidates')}</caption>
            <thead>
              <tr>
                <th>{t('overlaps.name')}</th>
                {columns.map((column) => (
                  <th key={column}>{column}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {candidates.slice(0, CANDIDATE_LIMIT).map((pair) => {
                const cells = pairCells(pair, sourceId)
                return (
                  <tr key={cells.join(' ')}>
                    <td>{pair.name}</td>
                    {cells.map((cell, index) => (
                      <td key={columns[index]} className="code">
                        {cell}
                      </td>
                    ))}
                  </tr>
                )
              })}
            </tbody>
          </table>
          {candidates.length > CANDIDATE_LIMIT && (
            <p>{t('overlaps.more', { count: candidates.length - CANDIDATE_LIMIT })}</p>
          )}
        </>
      )}
      {external.length > 0 && (
        <table>
          <caption>{t('overlaps.external')}</caption>
          <thead>
            <tr>
              <th>{t('overlaps.namespace')}</th>
              <th>{t('overlaps.references')}</th>
            </tr>
          </thead>
          <tbody>
            {external.map((item) => (
              <tr key={item.namespace}>
                <td className="code">{item.namespace}</td>
                <td>{item.references}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {skipped.length > 0 && (
        <>
          <h4 id={skippedId}>{t('overlaps.notCompared')}</h4>
          <ul aria-labelledby={skippedId}>
            {skipped.map((item) => (
              <li key={item.source}>{`${item.source}: ${item.reason}`}</li>
            ))}
          </ul>
        </>
      )}
    </>
  )
}
