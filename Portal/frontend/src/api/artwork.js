import api from './index.js'

export async function getArtworkInfo(id) {
  const { data } = await api.get(`/artilus/artworks/${encodeURIComponent(id)}/detail`)
  return data
}
