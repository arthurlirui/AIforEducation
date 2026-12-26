import { reactive, readonly } from 'vue'
import { localized } from '../locale.js'

const state = reactive({ data: null, error: '', loading: false })
let request

export async function loadCurated() {
  if (state.data) return state.data
  if (request) return request
  state.loading = true
  state.error = ''
  request = fetch('/artilus/curated.json', { cache: 'no-cache' })
    .then(async response => {
      if (!response.ok) throw new Error(`Curated content HTTP ${response.status}`)
      const data = await response.json()
      if (!Array.isArray(data.artworks) || !Array.isArray(data.chapters) || !data.scenes) {
        throw new Error('Invalid curated content schema')
      }
      state.data = data
      return data
    })
    .catch(error => { state.error = error.message; throw error })
    .finally(() => { state.loading = false })
  return request
}

export function useCurated() {
  return readonly(state)
}

export function artworkLabel(art, locale) {
  return localized(art, 'title', locale)
}

export function artistLabel(art, locale) {
  const artist = localized(art, 'artist', locale)
  const year = localized(art, 'year', locale)
  return [artist, year].filter(Boolean).join(' · ')
}

export function collectionLabel(art, locale) {
  return localized(art, 'collection', locale)
}

export function chapterLabel(chapter, field, locale) {
  return localized(chapter, field, locale)
}

/** Keep the quiz answer index and geometry data unchanged across locales. */
export function quizView(quiz, locale) {
  if (!quiz) return null
  return {
    ...quiz,
    question: localized(quiz, 'q', locale),
    choices: localized(quiz, 'options', locale),
    explanation: localized(quiz, 'explain', locale),
  }
}
