import { test, expect } from '@playwright/test'
import path from 'node:path'
import { createHash } from 'node:crypto'

const screenshots = process.env.ARTILUS_SCREENSHOTS
  ? path.resolve(process.env.ARTILUS_SCREENSHOTS)
  : path.resolve(__dirname, '../../../competition/assets/screenshots')

async function record(page, name) {
  await page.screenshot({ path: path.join(screenshots, `${name}.png`) })
}

test('Artilus homepage and museum are genuinely interactive', async ({ page }) => {
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/')
  const homeTitle = page.locator('#home-title')
  await expect(homeTitle).toContainText('Artilus')
  await expect(homeTitle.locator('img')).toHaveAttribute('src', '/artilus/artilus-oil-wordmark.svg')
  await expect.poll(() => homeTitle.locator('img').evaluate(image => image.naturalWidth)).toBe(953)
  await expect(homeTitle.locator('img')).toHaveCSS('filter', 'brightness(0) invert(1)')
  await expect(page.locator('.hero-tagline')).toContainText('从观看一幅画')
  await expect(page.locator('.eyebrow-line')).toContainText('AI FOR ART AND EDUCATION')
  await expect(page.locator('.brand-logo')).toHaveAttribute('src', '/artilus/artilus-oil-word-reversed.svg')
  await expect.poll(() => page.locator('.brand-logo').evaluate(image => image.naturalWidth)).toBeGreaterThan(0)
  await expect(page.locator('.footer-brand-copy strong')).toHaveText('Artilus')
  await expect(page.locator('.footer-brand-copy small')).toHaveText('AI for Art and Education')
  await expect(page.locator('.closing-brand img')).toHaveAttribute('src', '/artilus/artilus-oil-mark.svg')
  await expect(page).toHaveTitle('Artilus · AI for Art and Education')
  await expect(page.locator('link[rel="icon"]')).toHaveAttribute('href', '/artilus/artilus-favicon.png')
  const favicon = await page.request.get('/artilus/artilus-favicon.png')
  const mark = await page.request.get('/artilus/artilus-mark.png')
  expect(favicon.ok()).toBe(true)
  expect(mark.ok()).toBe(true)
  expect(createHash('sha256').update(await favicon.body()).digest('hex')).toBe('356197e2b3a7e3954d0488933074b3d51e5763d46ff35087f463800fbbe65fee')
  expect(createHash('sha256').update(await mark.body()).digest('hex')).toBe('9091ec9e5b025a62555f97dcfcf6f718b89049d8cdb7fbb3c3102ff8d00dfe4a')
  await expect(page.locator('.hero-visual img')).toBeVisible()
  await record(page, 'home')
  await expect(page.locator('#journey')).toHaveCount(1)
  await page.locator('#journey').scrollIntoViewIfNeeded()
  await record(page, 'journey')
  await expect(page.locator('.collection-grid')).toBeVisible()
  await expect(page.locator('.art-card.featured h3')).toHaveText('星月夜')
  await expect(page.locator('.art-card.featured .art-artist')).toContainText('文森特·梵高')
  await expect(page.locator('.collection-link')).toHaveAttribute('href', '/experience/gallery')
  await page.locator('.art-card.featured img').scrollIntoViewIfNeeded()
  await expect.poll(() => page.locator('.art-card.featured img').evaluate(image => image.naturalWidth)).toBeGreaterThan(0)
  await record(page, 'collection')
  await page.goto('/experience/gallery')
  const tour = page.getByRole('button', { name: '六章艺术导览', exact: true })
  await expect(tour).toBeEnabled({ timeout: 25_000 })
  await expect(page.locator('.loading-scene')).toHaveCount(0)
  await record(page, 'gallery-ui')
  await tour.click()
  await expect(page.getByRole('heading', { name: '进入画中', exact: true })).toBeVisible()
  await page.getByRole('button', { name: '下一章', exact: true }).click()
  await expect(page.getByRole('heading', { name: '翻腾的天空', exact: true })).toBeVisible()
  await page.getByRole('button', { name: '暂停导览', exact: true }).click()
  await expect(page.getByRole('button', { name: '继续导览', exact: true })).toBeVisible()
  await record(page, 'gallery-tour')
  await page.getByRole('button', { name: '完成本次探索 →', exact: true }).click()
  await expect(page.getByRole('dialog', { name: '观察一下', exact: true })).toBeVisible()
  await page.getByRole('button', { name: '关闭', exact: true }).click()
  await page.getByRole('button', { name: '回到展厅入口', exact: true }).click()
  await page.getByRole('button', { name: /蒙娜丽莎/ }).click()
  await expect(page.getByRole('heading', { name: '蒙娜丽莎', exact: true })).toBeVisible()
  await page.getByRole('button', { name: '阅读作品赏析', exact: true }).click()
  await expect(page.locator('#artwork-appreciation')).toBeVisible()
  expect(await page.locator('#artwork-appreciation article').count()).toBeGreaterThanOrEqual(3)
  await page.getByRole('button', { name: '收起作品赏析', exact: true }).click()
  await expect(page.locator('#artwork-appreciation')).toHaveCount(0)
  expect(errors).toEqual([])
})

test('all twenty-one artworks have real frames and complete bilingual appreciations', async ({ page }) => {
  test.setTimeout(240_000)
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/experience/gallery')
  await expect(page.getByRole('button', { name: '六章艺术导览', exact: true })).toBeEnabled({ timeout: 25_000 })
  const catalogResponse = await page.request.get('/artilus/curated.json')
  const catalog = await catalogResponse.json()
  const modelResponse = await page.request.get('/artilus/assets/gallery.glb')
  expect(modelResponse.ok()).toBe(true)
  const glb = await modelResponse.body()
  expect(glb.subarray(0, 4).toString()).toBe('glTF')
  const model = JSON.parse(glb.subarray(20, 20 + glb.readUInt32LE(12)).toString('utf8'))
  const names = model.nodes.map(node => node.name || '')
  expect(catalog.artworks).toHaveLength(21)
  // Painting textures plus CC0 damask/dado and both Han-baiyu derivatives.
  expect(model.images).toHaveLength(catalog.artworks.length + 4)
  const materialNames = model.materials.map(material => material.name || '')
  expect(materialNames).toContain('Polished Han-baiyu marble paving')
  expect(materialNames).toContain('Fine Han-baiyu marble vault')
  expect(names).toContain('Grand checkered marble floor')
  expect(names).toContain('Elliptical gallery vault')
  expect(names).toContain('Chandelier_Core')
  const floor = model.meshes.find(mesh => mesh.name === 'Grand checkered marble floor')
  expect(model.accessors[floor.primitives[0].attributes.POSITION].count).toBe(4 * 17 * 27)
  const vault = model.meshes.find(mesh => mesh.name === 'Elliptical gallery vault')
  expect(vault).toBeTruthy()
  expect(vault.primitives).toHaveLength(1)
  expect(vault.primitives[0].attributes.NORMAL).toBeDefined()
  for (const accessor of Object.values(vault.primitives[0].attributes)) {
    expect(model.accessors[accessor].count).toBe(257 * 81)
  }

  for (const art of catalog.artworks) {
    expect(names).toContain(`${art.mesh}_Artwork`)
    expect(names).toContain(`${art.mesh}_Info_Plaque`)
    expect(names).toContain(`${art.mesh}_Info_Text`)
    const artworkNode = model.nodes.find(node => node.name === `${art.mesh}_Artwork`)
    const plaqueNode = model.nodes.find(node => node.name === `${art.mesh}_Info_Plaque`)
    if (Math.abs(artworkNode.translation[0]) > 12) {
      // Left and right walls use opposite rotations; the GLB podium must sit
      // in the room, not beyond the wall containing the original art.
      const expectedSign = artworkNode.translation[0] < 0 ? 1 : -1
      expect(Math.sign(plaqueNode.rotation[1])).toBe(expectedSign)
      expect(Math.abs(plaqueNode.translation[0])).toBeLessThan(Math.abs(artworkNode.translation[0]))
    }
    expect(names.filter(name => name.startsWith(`${art.mesh}_Frame_`))).toHaveLength(12)
    expect(art.appreciation.sections.length).toBeGreaterThanOrEqual(3)
    for (const section of art.appreciation.sections) {
      expect(section.title_zh && section.title_en && section.text_zh && section.text_en).toBeTruthy()
    }
    await page.locator('.work-list button', { hasText: art.title_zh }).click()
    if (['BattledoreShuttlecock', 'SonjaKnips', 'AntonyCleopatra'].includes(art.mesh)) {
      await page.waitForTimeout(1800)
      await record(page, `gallery-${art.id}`)
    }
    await expect(page.locator('.panel-eyebrow > span')).toHaveText('21')
    await page.getByRole('button', { name: '阅读作品赏析', exact: true }).click()
    await expect(page.locator('#artwork-appreciation article')).toHaveCount(art.appreciation.sections.length)
    expect((await page.locator('#artwork-appreciation').textContent()).length).toBeGreaterThan(80)
  }
  await page.locator('.work-list button', { hasText: '最后的晚餐' }).click()
  await page.waitForTimeout(1800)
  await page.getByRole('button', { name: '阅读作品赏析', exact: true }).click()
  await record(page, 'gallery-last-supper')
  await page.locator('.work-list button', { hasText: '音乐家肖像' }).click()
  await page.waitForTimeout(1800)
  await page.getByRole('button', { name: '阅读作品赏析', exact: true }).click()
  await record(page, 'gallery-seven-appreciations')
  expect(errors).toEqual([])
})

test('editorial homepage supports light theme and bilingual artwork metadata', async ({ page }) => {
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/?theme=light&lang=en')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Artilus')
  await expect.poll(() => page.locator('#home-title img').evaluate(image => image.naturalWidth)).toBe(953)
  expect(await page.locator('#home-title img').evaluate(image => image.getBoundingClientRect().width)).toBeLessThanOrEqual(390)
  await expect(page.locator('.hero-tagline')).toContainText('Discover a new way to learn.')
  await expect.poll(() => page.locator('.hero-visual img').evaluate(image => image.naturalWidth)).toBeGreaterThan(0)
  await record(page, 'home-light-en')
  await expect(page.locator('.art-card.featured h3')).toHaveText('The Starry Night')
  await expect(page.locator('.art-card.featured .art-artist')).toContainText('Vincent van Gogh')
  await page.locator('.art-card.featured img').scrollIntoViewIfNeeded()
  await expect.poll(() => page.locator('.art-card.featured img').evaluate(image => image.naturalWidth)).toBeGreaterThan(0)
  await record(page, 'collection-light-en')
  expect(errors).toEqual([])
})

test('re-creation supports originals, views and actual source assets', async ({ page }) => {
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/experience/reimagine')
  await page.getByRole('button', { name: '原作', exact: true }).click()
  await expect(page.locator('.original-image img')).toBeVisible()
  await page.getByRole('button', { name: '04 仰望星空 ↗', exact: true }).click()
  await expect(page.getByRole('button', { name: '04 仰望星空 ↗', exact: true })).toHaveClass('active')
  await expect(page.locator('.loading-scene')).toHaveCount(0, { timeout: 25_000 })
  await record(page, 'world-ui')
  await page.getByRole('button', { name: 'WARM', exact: true }).click()
  await expect(page.getByRole('button', { name: 'WARM', exact: true })).toHaveClass('active')
  await record(page, 'world-warm-ui')
  const glb = await page.request.get('/artilus/assets/world.glb')
  expect(glb.ok()).toBe(true)
  expect((await glb.body()).subarray(0, 4).toString()).toBe('glTF')
  const blend = await page.request.get('/media/Portal/assets/artilus/starry-world.blend')
  expect(blend.ok()).toBe(true)
  expect(['424c454e44', '28b52ffd']).toContain((await blend.body()).subarray(0, 4).toString('hex'))
  expect(errors).toEqual([])
})

test('animation renders, plays and shares the interactive scene', async ({ page }) => {
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/experience/animation')
  await expect.poll(() => page.locator('video').evaluate(video => video.duration)).toBe(8)
  await page.getByRole('button', { name: '播放', exact: true }).click()
  await expect.poll(() => page.locator('video').evaluate(video => video.currentTime), { timeout: 12_000 }).toBeGreaterThan(.3)
  await expect(page.getByRole('button', { name: '暂停', exact: true })).toBeVisible()
  await page.getByRole('button', { name: '暂停', exact: true }).click()
  await expect.poll(() => page.locator('video').evaluate(video => video.paused)).toBe(true)
  await record(page, 'animation-ui')
  await page.getByRole('button', { name: '实时交互场景', exact: true }).click()
  await expect(page.locator('.scene-canvas canvas')).toHaveCount(1)
  await expect(page.locator('.loading-scene')).toHaveCount(0, { timeout: 25_000 })
  await record(page, 'animation-interactive-ui')
  expect(errors).toEqual([])
})

test('mobile layout has no horizontal overflow and respects reduced motion', async ({ browser }) => {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true })
  try {
    await page.emulateMedia({ reducedMotion: 'reduce' })
    for (const width of [390, 320]) {
      await page.setViewportSize({ width, height: 844 })
      await page.goto(process.env.ARTILUS_URL || 'http://127.0.0.1:8760/')
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
      expect(await page.locator('.hero-visual img').evaluate(image => parseFloat(getComputedStyle(image).transitionDuration))).toBeLessThanOrEqual(0.001)
      await record(page, `mobile-home-${width}`)
      await page.goto('/experience/gallery')
      await expect(page.getByRole('button', { name: '六章艺术导览', exact: true })).toBeEnabled({ timeout: 25_000 })
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
      await record(page, `mobile-gallery-${width}`)
    }
  } finally { await page.close() }
})
