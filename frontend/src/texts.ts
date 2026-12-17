/**
 * Interface texts, one object per language. English defines the keys; the
 * type of `de` makes the build fail if a key is missing or unknown there.
 * {name} is replaced by a value.
 */
export const en = {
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