import { test, expect } from '@playwright/test'
import path from 'node:path'

const screenshots = path.resolve(__dirname, '../../../competition/assets/screenshots')

async function record(page, name) {
  await page.screenshot({ path: path.join(screenshots, `${name}.png`) })
}

test('Artilus homepage and museum are genuinely interactive', async ({ page }) => {
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toContainText('从观看一幅画')
  await expect(page.locator('.hero-visual img')).toBeVisible()
  await record(page, 'home')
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

test('mobile layout has no horizontal overflow', async ({ browser }) => {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true })
  try {
    await page.goto(process.env.ARTILUS_URL || 'http://127.0.0.1:8760/')
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
    await record(page, 'mobile-home')
    await page.goto('/experience/gallery')
    await expect(page.getByRole('button', { name: '六章艺术导览', exact: true })).toBeEnabled({ timeout: 25_000 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
    await record(page, 'mobile-gallery')
  } finally { await page.close() }
})
