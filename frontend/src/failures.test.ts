import { expect, test } from 'vitest'
import { duplicatesIn, failureText, unreachableText } from './failures'
import { type TextKey, translate } from './texts'

const english = (key: TextKey, values?: Record<string, string | number>) => translate('en', key, values)
const german = (key: TextKey, values?: Record<string, string | number>) => translate('de', key, values)
function answer(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}

const FORBIDDEN = 'Only admins can change sources.'

test('uses the given text for 403', async () => {
  const response = answer(403, { detail: 'Admin role required' })
  expect(await failureText(response, 'The approval', [409], FORBIDDEN, english)).toBe(FORBIDDEN)
})

test('shows the detail for the listed statuses', async () => {
  const response = answer(409, { detail: 'Status change not allowed' })
  expect(await failureText(response, 'The approval', [409], FORBIDDEN, english)).toBe(
    'The approval failed: Status change not allowed',
  )
})

test('shows only the status for other statuses', async () => {
  const response = answer(500, { detail: 'Internal error' })
  expect(await failureText(response, 'The approval', [409], FORBIDDEN, english)).toBe(
    'The approval failed (status 500).',
  )
})

test('says when the server could not be reached', () => {
  expect(unreachableText('The approval', english)).toBe('The approval failed: the server could not be reached.')
})

test('lists the messages of structured validation errors with their fields', async () => {
  const response = answer(422, {
    detail: [
      { loc: ['body', 'approve'], msg: 'Extra inputs are not permitted' },
      { loc: ['body', 'license'], msg: 'String should have at most 200 characters' },
    ],
  })
  expect(await failureText(response, 'The proposal', [422], FORBIDDEN, english)).toBe(
    'The proposal failed: approve: Extra inputs are not permitted; license: String should have at most 200 characters',
  )
})

test('shows only the message when the error names no field', async () => {
  const response = answer(422, { detail: [{ loc: ['body'], msg: "Give either 'location' or 'entry'" }] })
  expect(await failureText(response, 'The preview', [422], FORBIDDEN, english)).toBe(
    "The preview failed: Give either 'location' or 'entry'",
  )
})

test('falls back to the status when no error has a message', async () => {
  const response = answer(422, { detail: [{ type: 'missing' }] })
  expect(await failureText(response, 'The preview', [422], FORBIDDEN, english)).toBe(
    'The preview failed (status 422).',
  )
})

test('builds German messages with the given translation', async () => {
  const conflict = answer(409, { detail: 'Status change not allowed' })
  expect(await failureText(conflict, 'Die Freigabe', [409], FORBIDDEN, german)).toBe(
    'Die Freigabe ist fehlgeschlagen: Status change not allowed',
  )
  const failed = answer(500, { detail: 'Internal error' })
  expect(await failureText(failed, 'Die Freigabe', [409], FORBIDDEN, german)).toBe(
    'Die Freigabe ist fehlgeschlagen (Status 500).',
  )
  expect(unreachableText('Die Freigabe', german)).toBe(
    'Die Freigabe ist fehlgeschlagen: Der Server ist nicht erreichbar.',
  )
})

const DUPLICATES = ["Location 'https://data.example/demo.ttl' is already used by source 'first'"]

test('finds the duplicates in a 409 answer', async () => {
  const response = answer(409, { detail: { message: 'Same location', duplicates: DUPLICATES } })
  expect(await duplicatesIn(response)).toEqual(DUPLICATES)
})

test('finds no duplicates in other answers', async () => {
  expect(await duplicatesIn(answer(409, { detail: 'Source ID already exists: demo' }))).toBeNull()
  expect(await duplicatesIn(answer(409, { detail: { duplicates: [] } }))).toBeNull()
  expect(await duplicatesIn(answer(409, { detail: { duplicates: [1, 2] } }))).toBeNull()
  expect(await duplicatesIn(answer(422, { detail: { duplicates: DUPLICATES } }))).toBeNull()
  expect(await duplicatesIn(new Response('not json', { status: 409 }))).toBeNull()
})

test('leaves the answer readable for the failure text', async () => {
  const response = answer(409, { detail: 'Status change not allowed' })
  await duplicatesIn(response)
  expect(await failureText(response, 'The approval', [409], FORBIDDEN, english)).toBe(
    'The approval failed: Status change not allowed',
  )
})
