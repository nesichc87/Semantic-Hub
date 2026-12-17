import { type ReactNode, useEffect, useMemo, useState } from 'react'
import { LanguageContext, type LanguageState } from './language-context'
import { type Language, TEXTS } from './texts'

// Same key as the demo page; the stored value is "de" or "en".
const STORAGE_KEY = 'semantic-hub-language'

/** The stored choice, else German for a German browser, else English. */
function initialLanguage(): Language {
  try {
    const stored = localStorage.getItem(STORAGE_KEY)
    if (stored === 'de' || stored === 'en') {
      return stored
    }
  } catch {
    // Storage may be unavailable (e.g. private mode): fall back to the browser language.
  }
  return navigator.language.toLowerCase().startsWith('de') ? 'de' : 'en'
}

function LanguageProvider({ children }: { children: ReactNode }) {
  const [language, setLanguageState] = useState<Language>(initialLanguage)

  useEffect(() => {
    document.documentElement.lang = language
  }, [language])

  const state = useMemo<LanguageState>(
    () => ({
      language,
      setLanguage(next) {
        setLanguageState(next)
        try {
          localStorage.setItem(STORAGE_KEY, next)
        } catch {
          // Not critical: the choice is just not remembered.
        }
      },
      t(key, values) {
        const text = TEXTS[language][key]
        return values ? text.replace(/\{(\w+)\}/g, (match, name: string) => (name in values ? String(values[name]) : match)) : text
      },
    }),
    [language],
  )

  return <LanguageContext.Provider value={state}>{children}</LanguageContext.Provider>
}

export default LanguageProvider