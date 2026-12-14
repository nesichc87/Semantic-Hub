import { expect, test } from 'vitest'
import { failureText, unreachableText } from './failures'

function answer(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}

const FORBIDDEN = 'Only admins can change sources.'

test('uses the given text for 403', async () => {
  const response = answer(403, { detail: 'Admin role required' })
  expect(await failureText(response, 'The approval', [409], FORBIDDEN)).toBe(FORBIDDEN)
})

test('shows the detail for the listed statuses', async () => {
  const response = answer(409, { detail: 'Status change not allowed' })
  expect(await failureText(response, 'The approval', [409], FORBIDDEN)).toBe(
    'The approval failed: Status change not allowed',
  )
})

test('shows only the status for other statuses', async () => {
  const response = answer(500, { detail: 'Internal error' })
  expect(await failureText(response, 'The approval', [409], FORBIDDEN)).toBe(
    'The approval failed (status 500).',
  )
})

test('says when the server could not be reached', () => {
  expect(unreachableText('The approval')).toBe('The approval failed: the server could not be reached.')
})