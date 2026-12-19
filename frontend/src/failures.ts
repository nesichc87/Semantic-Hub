import { type Translate } from './texts'

/** "field: message" for one validation error (FastAPI/Pydantic), or only the message. */
function validationText(item: unknown): string | null {
  if (typeof item !== 'object' || item === null) {
    return null
  }
  const { loc, msg } = item as { loc?: unknown; msg?: unknown }
  if (typeof msg !== 'string') {
    return null
  }
  // The first element names the part of the request (e.g. "body"), the last one the field.
  const field = Array.isArray(loc) && loc.length > 1 ? loc[loc.length - 1] : undefined
  return field === undefined ? msg : `${String(field)}: ${msg}`
}

/** The readable message in `detail`: a text as it is, a list of validation errors joined. */
function detailText(detail: unknown): string | null {
  if (typeof detail === 'string') {
    return detail
  }
  if (Array.isArray(detail)) {
    const texts = detail.map(validationText).filter((text): text is string => text !== null)
    return texts.length > 0 ? texts.join('; ') : null
  }
  return null
}

/**
 * Message for a failed answer: 403 gives `forbidden`. Answers with a status in `withDetail`
 * show their `detail`, a text or the messages of validation errors; otherwise, and when
 * `detail` holds nothing readable, only the status is shown. `action` and `forbidden` come
 * translated from the caller; `t` gives the frame in the same language.
 */
export async function failureText(
  response: Response,
  action: string,
  withDetail: number[],
  forbidden: string,
  t: Translate,
): Promise<string> {
  if (response.status === 403) {
    return forbidden
  }
  const body = (await response.json().catch(() => null)) as { detail?: unknown } | null
  const detail = withDetail.includes(response.status) ? detailText(body?.detail) : null
  return detail !== null
    ? t('failure.detail', { action, detail })
    : t('failure.status', { action, status: response.status })
}

/**
 * The other sources with the same location from a 409 answer (`detail.duplicates`), or null.
 * Reads a copy, so that the answer can still be passed to `failureText`.
 */
export async function duplicatesIn(response: Response): Promise<string[] | null> {
  if (response.status !== 409) {
    return null
  }
  const body = (await response.clone().json().catch(() => null)) as { detail?: unknown } | null
  const detail = body?.detail
  if (typeof detail !== 'object' || detail === null) {
    return null
  }
  const { duplicates } = detail as { duplicates?: unknown }
  return Array.isArray(duplicates) &&
    duplicates.length > 0 &&
    duplicates.every((item) => typeof item === 'string')
    ? duplicates
    : null
}

/** Message when the server could not be reached. */
export function unreachableText(action: string, t: Translate): string {
  return t('failure.unreachable', { action })
}
