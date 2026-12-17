import { cleanup, fireEvent, screen } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { ALICE, renderAt } from './test-utils'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
    localStorage.clear()
  vi.restoreAllMocks()
})

test('switches the interface to German', () => {
  renderAt('/')
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(screen.getByRole('link', { name: 'Suche' })).toBeDefined()
  expect(screen.getByRole('button', { name: 'Deutsch' }).getAttribute('aria-pressed')).toBe('true')
  expect(document.documentElement.lang).toBe('de')
})

test('remembers the chosen language', () => {
  renderAt('/')
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  cleanup()
  renderAt('/')
  expect(screen.getByRole('link', { name: 'Suche' })).toBeDefined()
})

test('starts in German in a German browser', () => {
  vi.spyOn(navigator, 'language', 'get').mockReturnValue('de-DE')
  renderAt('/')
  expect(screen.getByRole('link', { name: 'Suche' })).toBeDefined()
})

test('translates the login link', async () => {
  renderAt('/')
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(await screen.findByRole('link', { name: 'Anmelden' })).toBeDefined()
})

test('translates the logout button', async () => {
  renderAt('/', { '/api/auth/me': ALICE })
  fireEvent.click(screen.getByRole('button', { name: 'Deutsch' }))
  expect(await screen.findByRole('button', { name: 'Abmelden' })).toBeDefined()
})