# ADR 0019: Own module for German and English in the frontend

- **Status:** Accepted
- **Date:** 2026-12-17

## Context

The demo page is available in German and English. The frontend should be, too. The number of texts is small, and only two languages are planned.

## Decision

- The frontend uses its own small module without a package (`src/texts.ts`, `LanguageProvider`, `useText()`). The English texts define the keys; the German object has the type `Record<TextKey, string>`, so the build fails if a key is missing or unknown.
- The switch "DE"/"EN" in the header changes the language at once. The choice is stored in the browser (`localStorage`, key `semantic-hub-language`); without a stored choice, a German browser gets German and any other browser English.
- Only the frontend's own texts are translated. Messages from the API and data from sources are shown as they come.

## Alternatives considered

- **`i18next` with `react-i18next`, or `react-intl`:** more dependencies and setup than two languages need. Rejected.
- **A fixed language (German or English):** contradicts the bilingual demo page. Rejected.
- **Translating known API messages:** the API texts would have to be kept in step in two places. Rejected.

## Consequences

- Plurals, number formats or more languages would need more code, or a later switch to a package.
- Sentences can mix languages, e.g. a German frame around an English API message.
