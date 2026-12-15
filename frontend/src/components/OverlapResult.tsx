import { useId } from 'react'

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

/** A pair as [concept, other source, other concept], with the concept of `sourceId` first. */
function fromSource(pair: OverlapPair, sourceId: string): [string, string, string] {
  return pair.source_a === sourceId
    ? [pair.a, pair.source_b, pair.b]
    : [pair.b, pair.source_a, pair.a]
}

/** The overlap report; pairs show the concept of the new source first. */
export function OverlapResult({ report, sourceId }: { report: OverlapReport; sourceId: string }) {
  const skippedId = useId()
  const { confirmed, external, candidates, skipped } = report
  const found = confirmed.length + external.length + candidates.length > 0
  return (
    <>
      {!found && <p>No overlaps found.</p>}
      {confirmed.length > 0 && (
        <table>
          <caption>Confirmed overlaps</caption>
          <thead>
            <tr>
              <th>Concept</th>
              <th>Other source</th>
              <th>Other concept</th>
            </tr>
          </thead>
          <tbody>
            {confirmed.map((pair) => {
              const [concept, other, otherConcept] = fromSource(pair, sourceId)
              return (
                <tr key={`${concept} ${other} ${otherConcept}`}>
                  <td className="code">{concept}</td>
                  <td className="code">{other}</td>
                  <td className="code">{otherConcept}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      )}
      {candidates.length > 0 && (
        <>
          <table>
            <caption>Candidates</caption>
            <thead>
              <tr>
                <th>Name</th>
                <th>Concept</th>
                <th>Other source</th>
                <th>Other concept</th>
              </tr>
            </thead>
            <tbody>
              {candidates.slice(0, CANDIDATE_LIMIT).map((pair) => {
                const [concept, other, otherConcept] = fromSource(pair, sourceId)
                return (
                  <tr key={`${concept} ${other} ${otherConcept}`}>
                    <td>{pair.name}</td>
                    <td className="code">{concept}</td>
                    <td className="code">{other}</td>
                    <td className="code">{otherConcept}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
          {candidates.length > CANDIDATE_LIMIT && (
            <p>{`and ${candidates.length - CANDIDATE_LIMIT} more`}</p>
          )}
        </>
      )}
      {external.length > 0 && (
        <table>
          <caption>External namespaces</caption>
          <thead>
            <tr>
              <th>Namespace</th>
              <th>References</th>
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
          <h4 id={skippedId}>Not compared</h4>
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
