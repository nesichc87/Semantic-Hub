/**
 * Interface texts, one object per language. English defines the keys; the
 * type of `de` makes the build fail if a key is missing or unknown there.
 * {name} is replaced by a value.
 */
export const en = {
  'failure.detail': '{action} failed: {detail}',
  'failure.status': '{action} failed (status {status}).',
  'failure.unreachable': '{action} failed: the server could not be reached.',
  'language.switch': 'Language',
  'nav.search': 'Search',
  'nav.sources': 'Sources',
  'nav.addSource': 'Add source',
  'nav.seedSources': 'Seed sources',
  'nav.overlaps': 'Overlaps',
  'nav.settings': 'Settings',
  'user.login': 'Log in',
  'user.logout': 'Log out',
}

export type TextKey = keyof typeof en

export const de: Record<TextKey, string> = {
  'failure.detail': '{action} ist fehlgeschlagen: {detail}',
  'failure.status': '{action} ist fehlgeschlagen (Status {status}).',
  'failure.unreachable': '{action} ist fehlgeschlagen: Der Server ist nicht erreichbar.',
  'language.switch': 'Sprache',
  'nav.search': 'Suche',
  'nav.sources': 'Quellen',
  'nav.addSource': 'Quelle hinzufügen',
  'nav.seedSources': 'Seed-Quellen',
  'nav.overlaps': 'Überschneidungen',
  'nav.settings': 'Einstellungen',
  'user.login': 'Anmelden',
  'user.logout': 'Abmelden',
}

export const TEXTS = { en, de }

export type Language = keyof typeof TEXTS

export type Translate = (key: TextKey, values?: Record<string, string | number>) => string

/** The text for a key in a language, with {name} replaced from `values`; unknown names stay as they are. */
export function translate(language: Language, key: TextKey, values?: Record<string, string | number>): string {
  const text = TEXTS[language][key]
  return values ? text.replace(/\{(\w+)\}/g, (match, name: string) => (name in values ? String(values[name]) : match)) : text
}