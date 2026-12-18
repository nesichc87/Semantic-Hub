/**
 * Interface texts, one object per language. English defines the keys; the
 * type of `de` makes the build fail if a key is missing or unknown there.
 * {name} is replaced by a value.
 */
export const en = {
  'common.loading': 'Loading…',
  'failure.detail': '{action} failed: {detail}',
  'failure.status': '{action} failed (status {status}).',
  'failure.unreachable': '{action} failed: the server could not be reached.',
  'language.switch': 'Language',
  'login.failed': 'Login failed (status {status}).',
  'login.invalid': 'Invalid username or password.',
  'login.password': 'Password',
  'login.submit': 'Log in',
  'login.title': 'Log in',
  'login.tooMany': 'Too many failed login attempts. Please try again later.',
  'login.unreachable': 'The server could not be reached.',
  'login.username': 'Username',
  'nav.search': 'Search',
  'nav.sources': 'Sources',
  'nav.addSource': 'Add source',
  'nav.seedSources': 'Seed sources',
  'nav.overlaps': 'Overlaps',
  'nav.settings': 'Settings',
  'search.action': 'Resolving',
  'search.dataTypeSource': 'data_type (source)',
  'search.didYouMean': 'Did you mean',
  'search.forbidden': 'Resolving is not allowed.',
  'search.more': 'and {count} more',
  'search.noSuggestions': 'No suggestions for "{text}".',
  'search.notFound': 'No term has this ID. Resolution is exact and case-sensitive; the hub does not guess.',
  'search.nullHint': 'null: the source does not give this value; the hub does not guess.',
  'search.placeholder': 'e.g. kbl:Component',
  'search.propertiesCaption': 'Properties ({count})',
  'search.propertyOne': '1 property',
  'search.propertyOther': '{count} properties',
  'search.resolve': 'Resolve',
  'search.source': 'Source:',
  'search.suggestions': 'Suggestions',
  'search.title': 'Search',
  'sources.empty': 'No sources in the catalog yet.',
  'sources.error': 'The source list could not be loaded.',
  'sources.headerId': 'ID',
  'sources.headerLicense': 'License',
  'sources.headerPrefixes': 'Prefixes',
  'sources.headerStatus': 'Status',
  'sources.headerType': 'Type',
  'sources.seedHint': 'Activate sources shipped with the hub on the page',
  'sources.title': 'Sources',
  'user.login': 'Log in',
  'user.logout': 'Log out',
}

export type TextKey = keyof typeof en

export const de: Record<TextKey, string> = {
  'common.loading': 'Wird geladen …',
  'failure.detail': '{action} ist fehlgeschlagen: {detail}',
  'failure.status': '{action} ist fehlgeschlagen (Status {status}).',
  'failure.unreachable': '{action} ist fehlgeschlagen: Der Server ist nicht erreichbar.',
  'language.switch': 'Sprache',
  'login.failed': 'Die Anmeldung ist fehlgeschlagen (Status {status}).',
  'login.invalid': 'Benutzername oder Passwort ist falsch.',
  'login.password': 'Passwort',
  'login.submit': 'Anmelden',
  'login.title': 'Anmelden',
  'login.tooMany': 'Zu viele fehlgeschlagene Anmeldeversuche. Bitte versuchen Sie es später erneut.',
  'login.unreachable': 'Der Server ist nicht erreichbar.',
  'login.username': 'Benutzername',
  'nav.search': 'Suche',
  'nav.sources': 'Quellen',
  'nav.addSource': 'Quelle hinzufügen',
  'nav.seedSources': 'Seed-Quellen',
  'nav.overlaps': 'Überschneidungen',
  'nav.settings': 'Einstellungen',
  'search.action': 'Das Auflösen',
  'search.dataTypeSource': 'data_type (Quelle)',
  'search.didYouMean': 'Meinten Sie',
  'search.forbidden': 'Das Auflösen ist nicht erlaubt.',
  'search.more': 'und {count} weitere',
  'search.noSuggestions': 'Keine Vorschläge für „{text}“.',
  'search.notFound': 'Kein Begriff hat diese ID. Das Auflösen ist exakt und unterscheidet Groß- und Kleinschreibung; der Hub rät nicht.',
  'search.nullHint': 'null: Die Quelle liefert diesen Wert nicht; der Hub rät nicht.',
  'search.placeholder': 'z. B. kbl:Component',
  'search.propertiesCaption': 'Eigenschaften ({count})',
  'search.propertyOne': '1 Eigenschaft',
  'search.propertyOther': '{count} Eigenschaften',
  'search.resolve': 'Auflösen',
  'search.source': 'Quelle:',
  'search.suggestions': 'Vorschläge',
  'search.title': 'Suche',
  'sources.empty': 'Noch keine Quellen im Katalog.',
  'sources.error': 'Die Quellenliste konnte nicht geladen werden.',
  'sources.headerId': 'ID',
  'sources.headerLicense': 'Lizenz',
  'sources.headerPrefixes': 'Präfixe',
  'sources.headerStatus': 'Status',
  'sources.headerType': 'Typ',
  'sources.seedHint': 'Mitgelieferte Quellen aktivieren Sie auf der Seite',
  'sources.title': 'Quellen',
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