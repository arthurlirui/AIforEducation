/** 后端 API 封装: 项目/论文/媒体清单 (失败时抛错, 由 App 层提示)。 */

async function getJson(url) {
  const r = await fetch(url)
  if (!r.ok) throw new Error(`${url} → ${r.status}`)
  return r.json()
}

export function fetchProjects() {
  return getJson('/api/projects').then((d) => d.projects)
}

export function fetchPapers() {
  return getJson('/api/papers').then((d) => d.papers)
}

export function fetchMedia() {
  return getJson('/api/media/manifest').then((d) => d.media)
}
