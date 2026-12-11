import { cleanup, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, expect, test } from 'vitest'
import App from './App'

afterEach(cleanup)

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  )
}

test('shows the application title as main heading', () => {
  renderAt('/sources')
  expect(screen.getByRole('heading', { level: 1, name: 'Semantic Hub' })).toBeDefined()
})

test('links to the sources page in the navigation', () => {
  renderAt('/sources')
  const nav = screen.getByRole('navigation')
  const link = within(nav).getByRole('link', { name: 'Sources' })
  expect(link.getAttribute('href')).toBe('/sources')
})

test('redirects the start page to the sources page', () => {
  renderAt('/')
  expect(screen.getByRole('heading', { level: 2, name: 'Sources' })).toBeDefined()
})