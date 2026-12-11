import { render, screen } from '@testing-library/react'
import { expect, test } from 'vitest'
import App from './App'

test('shows the application title as main heading', () => {
  render(<App />)
  expect(screen.getByRole('heading', { level: 1, name: 'Semantic Hub' })).toBeDefined()
})