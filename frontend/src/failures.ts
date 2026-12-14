/**
 * Message for a failed answer: 403 gives `forbidden`. Answers with a status in `withDetail`
 * carry a readable message in `detail`; other answers only show their status.
 */
export async function failureText(
  response: Response,
  action: string,
  withDetail: number[],
  forbidden: string,
): Promise<string> {
  if (response.status === 403) {
    return forbidden
  }
  const body = (await response.json().catch(() => null)) as { detail?: unknown } | null
  const detail = withDetail.includes(response.status) ? body?.detail : undefined
  return typeof detail === 'string'
    ? `${action} failed: ${detail}`
    : `${action} failed (status ${response.status}).`
}

/** Message when the server could not be reached. */
export function unreachableText(action: string): string {
  return `${action} failed: the server could not be reached.`
}
