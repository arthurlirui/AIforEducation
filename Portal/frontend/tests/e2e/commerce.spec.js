import { test, expect } from '@playwright/test'
import fs from 'node:fs/promises'
import path from 'node:path'

const shots = path.resolve(__dirname, '../test-results/commerce-shots')
const sampleImage = path.resolve(__dirname, '../../../frontend/public/artilus/paintings/mona-lisa.jpg')

async function record(page, name) {
  await fs.mkdir(shots, { recursive: true })
  await page.screenshot({ path: path.join(shots, `${name}.png`), fullPage: false })
}

async function register(page, email, name) {
  await page.locator('.account-guest button').click()
  await page.locator('.auth-tabs button', { hasText: '注册' }).click()
  await page.locator('.auth-form input[type="email"]').fill(email)
  await page.locator('.auth-form input[autocomplete="name"]').fill(name)
  await page.locator('.auth-form input[type="password"]').fill('artilus-pass-1')
  await page.locator('.auth-form button[type="submit"]').click()
  await expect(page.locator('.account-chip strong')).toHaveText(name)
}

async function login(page, email, name) {
  await page.locator('.account-guest button').click()
  await page.locator('.auth-tabs button', { hasText: '登录' }).click()
  await page.locator('.auth-form input[type="email"]').fill(email)
  await page.locator('.auth-form input[type="password"]').fill('artilus-pass-1')
  await page.locator('.auth-form button[type="submit"]').click()
  await expect(page.locator('.account-chip strong')).toHaveText(name)
}

async function logout(page) {
  await page.locator('.account-chip button').click()
  await expect(page.locator('.account-guest')).toBeVisible()
}

test('home exposes commercial paths and scan exhibition supports zoom and hotspots', async ({ page }) => {
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/')
  await expect(page.locator('#commerce-title')).toBeVisible()
  await expect(page.locator('.commerce-card')).toHaveCount(3)
  await expect(page.locator('.nav-link', { hasText: '高清扫描' })).toBeVisible()
  await expect(page.locator('.nav-link', { hasText: '创变工坊' })).toBeVisible()
  await expect(page.locator('.nav-link', { hasText: '展位交易' })).toBeVisible()
  await page.locator('#commerce-title').scrollIntoViewIfNeeded()
  await record(page, 'home-commerce')

  await page.locator('.nav-link', { hasText: '高清扫描' }).click()
  await expect(page).toHaveURL(/\/experience\/scan$/)
  await expect(page.locator('.scan-viewer')).toBeVisible()
  await expect.poll(() => page.locator('.scan-viewer > .scan-layer img').evaluate(image => image.naturalWidth), { timeout: 20_000 }).toBeGreaterThan(100)
  await expect(page.locator('.spot-list button')).toHaveCount(3)
  await expect(page.locator('.education-panel h2')).toHaveText('星月夜')
  await expect(page.locator('.guide-grid article')).toHaveCount(4)
  const readoutBefore = await page.locator('.zoom-readout').innerText()
  await page.locator('.viewer-controls button[aria-label="Zoom in"]').click()
  await expect.poll(() => page.locator('.zoom-readout').innerText()).not.toBe(readoutBefore)
  await page.locator('.spot-list button').nth(1).click()
  await expect(page.locator('.spot-detail')).toBeVisible()
  await expect(page.locator('.spot-detail > img')).toHaveAttribute('src', /scans/)
  await expect.poll(() => page.locator('.spot-detail > img').evaluate(image => image.naturalWidth), { timeout: 15_000 }).toBeGreaterThan(100)
  await expect(page.locator('.spot-detail h3')).toContainText('丝柏')
  await record(page, 'scan-detail')
  expect(errors).toEqual([])
})

test('booth rental, purchase, shipping and delivery complete end to end', async ({ page, context }) => {
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/experience/market')
  await expect(page.locator('.slot-card')).toHaveCount(8)
  await expect(page.locator('.loading-scene')).toHaveCount(0, { timeout: 30_000 })
  await record(page, 'market-empty')

  await register(page, 'seller@example.com', 'Seller One')
  await page.locator('.slot-card').first().click()
  await expect(page.locator('.slot-card').first()).toHaveClass(/selected/)
  await page.locator('.rent-form input[maxlength="80"]').fill('晨光练习')
  await page.locator('.rent-form textarea').fill('一幅关于窗台晨光与安静日常的原创作品。')
  await page.locator('.rent-form input[placeholder="1280"]').fill('1280')
  await page.locator('.rent-form input[type="file"]').setInputFiles(sampleImage)
  await expect(page.locator('.upload-preview')).toBeVisible()
  await expect(page.locator('.total-row strong')).toContainText('476')
  await page.locator('.pay-submit').click()
  await expect(page.locator('.pay-card')).toBeVisible()
  await expect(page.locator('.pay-card')).toContainText('沙盒支付')
  await record(page, 'market-pay-modal')
  await page.locator('.pay-card .button-primary').click()
  await expect(page.locator('.notice')).toContainText('租金支付成功')
  await expect(page.locator('.panel-tabs button').nth(2)).toHaveClass(/active/)
  await expect(page.locator('.mine-card').first()).toContainText('晨光练习')
  await expect(page.locator('.mine-card').first()).toContainText('展出中')
  await record(page, 'market-seller-mine')

  // The rented work appears on the 3D gallery wall and in the guest booth list.
  const galleryPage = await context.newPage()
  await galleryPage.goto('/experience/gallery')
  await expect(galleryPage.locator('.booth-list')).toBeVisible({ timeout: 15_000 })
  await expect(galleryPage.locator('.booth-list button').first()).toContainText('晨光练习')
  await galleryPage.locator('.booth-list button').first().click()
  await expect(galleryPage.locator('.booth-card')).toContainText('晨光练习')
  await expect(galleryPage.locator('.booth-card')).toContainText('¥1,280')
  await expect(galleryPage.locator('.booth-card .booth-preview')).toBeVisible()
  await galleryPage.screenshot({ path: path.join(shots, 'gallery-guest-booth.png') })
  await galleryPage.close()

  // Buyer registers, orders and pays in sandbox.
  await logout(page)
  await register(page, 'buyer@example.com', 'Buyer Two')
  await page.locator('.panel-tabs button').nth(1).click()
  const listing = page.locator('.listing-card', { hasText: '晨光练习' })
  await expect(listing).toBeVisible()
  await expect(listing).toContainText('Seller One')
  await listing.locator('button').click()
  await expect(page.locator('.modal-card')).toBeVisible()
  await page.locator('.order-form input').nth(0).fill('Buyer Two')
  await page.locator('.order-form input').nth(1).fill('13800000000')
  await page.locator('.order-form textarea').fill('上海市徐汇区某某路 100 号 3 室')
  await record(page, 'market-buy-modal')
  await page.locator('.order-form button[type="submit"]').click()
  await expect(page.locator('.pay-card')).toBeVisible()
  await page.locator('.pay-card .button-primary').click()
  await expect(page.locator('.notice')).toContainText('支付成功')
  await record(page, 'market-buyer-paid')

  // Seller logs in, sees the order and adds tracking details.
  await logout(page)
  await login(page, 'seller@example.com', 'Seller One')
  await page.locator('.panel-tabs button').nth(2).click()
  const sellerOrder = page.locator('.order-card', { hasText: '晨光练习' })
  await expect(sellerOrder).toBeVisible()
  await expect(sellerOrder).toContainText('已支付')
  await sellerOrder.locator('.ship-form input').nth(0).fill('顺丰速运')
  await sellerOrder.locator('.ship-form input').nth(1).fill('SF123456789')
  await sellerOrder.locator('.ship-form button').click()
  await expect(page.locator('.notice')).toContainText('已发货')
  await expect(sellerOrder.locator('.status-tag')).toHaveText('已发货')
  await record(page, 'market-seller-shipped')

  // Buyer logs in again and confirms delivery.
  await logout(page)
  await login(page, 'buyer@example.com', 'Buyer Two')
  await page.locator('.panel-tabs button').nth(2).click()
  const buyerOrder = page.locator('.order-card', { hasText: '晨光练习' })
  await expect(buyerOrder).toBeVisible()
  await expect(buyerOrder).toContainText('顺丰速运')
  await expect(buyerOrder).toContainText('SF123456789')
  await buyerOrder.locator('button', { hasText: '确认收货' }).click()
  await expect(page.locator('.notice')).toContainText('已确认收货')
  await expect(buyerOrder.locator('.status-tag')).toHaveText('已收货')
  await record(page, 'market-buyer-delivered')
  expect(errors).toEqual([])
})

test('remix studio downloads GLB and PNG assets and records social publishing', async ({ page }) => {
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/experience/studio')
  await expect(page.locator('.source-chip')).toHaveCount(8)

  // 3D relief: real GLB download.
  await expect(page.locator('.tool-stage-wrap')).toBeVisible()
  await expect(page.locator('button', { hasText: '下载 GLB 模型' }).first()).toBeEnabled({ timeout: 30_000 })
  await record(page, 'studio-3d')
  const [glbDownload] = await Promise.all([
    page.waitForEvent('download', { timeout: 30_000 }),
    page.locator('button', { hasText: '下载 GLB 模型' }).first().click(),
  ])
  const glbPath = await glbDownload.path()
  const glb = await fs.readFile(glbPath)
  expect(glb.subarray(0, 4).toString()).toBe('glTF')
  expect(glb.length).toBeGreaterThan(5000)

  // Send 3D model to publishing and save a real derivative record with asset.
  await page.locator('.publish-link').click()
  await expect(page.locator('.draft-card')).toBeVisible()
  await expect(page.locator('.draft-kind')).toContainText('三维浮雕')
  await expect(page.locator('.model-preview')).toBeVisible()
  await record(page, 'studio-publish-3d')
  await page.locator('.share-actions .button-primary').click()
  await expect(page.locator('.note.success')).toContainText('已保存到发布中心', { timeout: 20_000 })
  await expect(page.locator('.audit-card')).toBeVisible()
  await page.locator('.share-actions button', { hasText: '复制文案' }).click()
  await expect(page.locator('.share-actions button', { hasText: '已复制' })).toBeVisible({ timeout: 5000 })
  await expect(page.locator('.audit-list')).toContainText('已复制文案')

  // Merch: real PNG mockup download + publish.
  await page.locator('.studio-tabs button', { hasText: '艺术周边' }).click()
  await expect(page.locator('.mockup-canvas')).toBeVisible()
  await expect(page.locator('button', { hasText: '下载样机 PNG' })).toBeEnabled({ timeout: 15_000 })
  await page.locator('.product-grid button', { hasText: '帆布托特包' }).click()
  await record(page, 'studio-merch')
  const [merchDownload] = await Promise.all([
    page.waitForEvent('download', { timeout: 20_000 }),
    page.locator('button', { hasText: '下载样机 PNG' }).click(),
  ])
  const merch = await fs.readFile(await merchDownload.path())
  expect(merch.subarray(0, 8).toString('hex')).toBe('89504e470d0a1a0a')
  expect(merch.length).toBeGreaterThan(40_000)
  await page.locator('.action-row button', { hasText: '保存到发布中心' }).click()
  await expect(page.locator('.draft-card')).toBeVisible()
  await expect(page.locator('.draft-preview img')).toBeVisible()
  await page.locator('.share-actions .button-primary').click()
  await expect(page.locator('.note.success')).toContainText('已保存到发布中心', { timeout: 20_000 })

  // Short video: preview canvas, cover PNG, and real WebM recording.
  await page.locator('.studio-tabs button', { hasText: '短视频' }).click()
  await expect(page.locator('.video-canvas')).toBeVisible()
  await expect(page.locator('.storyboard-list li')).toHaveCount(3, { timeout: 15_000 })
  await page.locator('.chip-row button', { hasText: '笔触揭示' }).click()
  await expect(page.locator('.storyboard-list')).toContainText('笔触')
  const [coverDownload] = await Promise.all([
    page.waitForEvent('download', { timeout: 20_000 }),
    page.locator('button', { hasText: '下载封面 PNG' }).click(),
  ])
  const cover = await fs.readFile(await coverDownload.path())
  expect(cover.subarray(0, 8).toString('hex')).toBe('89504e470d0a1a0a')
  await page.locator('button', { hasText: '录制 WebM 短视频' }).click()
  await expect(page.locator('.result-card')).toBeVisible({ timeout: 30_000 })
  await expect(page.locator('.result-video')).toHaveAttribute('src', /^blob:/)
  await record(page, 'studio-video-recorded')
  await page.locator('.result-actions button', { hasText: '保存到发布中心' }).click()
  await expect(page.locator('.draft-card')).toBeVisible()
  await expect(page.locator('.draft-preview video')).toBeVisible()
  await page.locator('.share-actions .button-primary').click()
  await expect(page.locator('.note.success')).toContainText('已保存到发布中心', { timeout: 30_000 })
  await expect(page.locator('.community-card')).toHaveCount(3, { timeout: 15_000 })
  await record(page, 'studio-publish-community')
  expect(errors).toEqual([])
})

test('existing guided tour and artwork appreciation still work with guest booths', async ({ page }) => {
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/experience/gallery')
  const tour = page.getByRole('button', { name: '六章艺术导览', exact: true })
  await expect(tour).toBeEnabled({ timeout: 25_000 })
  await tour.click()
  await expect(page.getByRole('heading', { name: '进入画中', exact: true })).toBeVisible()
  await page.getByRole('button', { name: '下一章', exact: true }).click()
  await expect(page.getByRole('heading', { name: '翻腾的天空', exact: true })).toBeVisible()
  await page.getByRole('button', { name: '暂停导览', exact: true }).click()
  await page.getByRole('button', { name: '完成本次探索 →', exact: true }).click()
  await expect(page.getByRole('dialog', { name: '观察一下', exact: true })).toBeVisible()
  await page.getByRole('button', { name: '关闭', exact: true }).click()
  await page.getByRole('button', { name: '回到展厅入口', exact: true }).click()
  await page.getByRole('button', { name: /蒙娜丽莎/ }).click()
  await expect(page.getByRole('heading', { name: '蒙娜丽莎', exact: true })).toBeVisible()
  await page.getByRole('button', { name: '阅读作品赏析', exact: true }).click()
  await expect(page.locator('#artwork-appreciation article').first()).toBeVisible()
  expect(errors).toEqual([])
})

test('new commercial pages do not overflow on mobile', async ({ browser }) => {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true })
  try {
    for (const route of ['/', '/experience/scan', '/experience/studio', '/experience/market']) {
      await page.goto(route)
      await page.waitForLoadState('networkidle').catch(() => {})
      await expect(page.locator('h1').first()).toBeVisible()
      const width = await page.evaluate(() => document.documentElement.scrollWidth)
      expect(width, route).toBeLessThanOrEqual(390 + 1)
    }
    await page.setViewportSize({ width: 320, height: 844 })
    await page.goto('/')
    await expect(page.locator('h1').first()).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(321)
  } finally { await page.close() }
})
