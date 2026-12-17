import { createContext, useContext } from 'react'
import type { Language, TextKey } from './texts'

export interface LanguageState {
  language: Language
  setLanguage: (language: Language) => void
  /** The text for a key in the current language, with {name} replaced from `values`. */
  t: (key: TextKey, values?: Record<string, string | number>) => string
}

export const LanguageContext = createContext<LanguageState | null>(null)

export function useText(): LanguageState {
  const state = useContext(LanguageContext)
  if (!state) {
    throw new Error('useText needs a LanguageProvider')
  }
  return state
}