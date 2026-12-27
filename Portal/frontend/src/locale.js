/** Shared locale contract for the public site and standalone demos. */
export const supportedLocales = [
  { code: 'zh', label: '中文', direction: 'ltr' },
  { code: 'en', label: 'English', direction: 'ltr' },
  { code: 'de', label: 'Deutsch', direction: 'ltr' },
  { code: 'ar', label: 'العربية', direction: 'rtl' },
]

export function normalizeLocale(value) {
  const code = String(value || '').toLowerCase().split(/[-_]/)[0]
  return supportedLocales.some(locale => locale.code === code) ? code : 'zh'
}

export function applyLocaleDirection(locale) {
  if (typeof document === 'undefined') return
  const normalized = normalizeLocale(locale)
  document.documentElement.lang = normalized === 'zh' ? 'zh-CN' : normalized
  document.documentElement.dir = supportedLocales.find(item => item.code === normalized)?.direction || 'ltr'
}

/** Content JSON uses field_locale; literal UI fields remain unchanged. */
export function localized(record, field, locale) {
  if (!record) return ''
  const value = record[`${field}_${normalizeLocale(locale)}`]
    ?? record[`${field}_en`]
    ?? record[field]
    ?? record[`${field}_zh`]
  return value ?? ''
}

export function localizedList(record, field, locale) {
  const value = localized(record, field, locale)
  return Array.isArray(value) ? value : []
}
