import { useText } from '../language-context'
import type { Language } from '../texts'

// Each language is named in its own language, so screen readers say "Deutsch", not "D E".
const LANGUAGES: { code: Language; label: string; name: string }[] = [
  { code: 'de', label: 'DE', name: 'Deutsch' },
  { code: 'en', label: 'EN', name: 'English' },
]

function LanguageSwitch() {
  const { language, setLanguage, t } = useText()
  return (
    <div role="group" aria-label={t('language.switch')}>
      {LANGUAGES.map(({ code, label, name }) => (
        <button
          key={code}
          type="button"
          lang={code}
          aria-label={name}
          aria-pressed={code === language}
          onClick={() => setLanguage(code)}
        >
          {label}
        </button>
      ))}
    </div>
  )
}

export default LanguageSwitch