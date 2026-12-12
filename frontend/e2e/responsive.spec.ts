import { expect, test } from '@playwright/test'

const widths = [320, 360, 390, 480, 768, 1024, 1280, 1440, 1920]
const routes = ['/', '/market/movers', '/market/sectors', '/market/heatmap', '/screener', '/stocks/SYNBANKA', '/watchlists', '/portfolio', '/admin', '/login', '/register', '/profile']

for (const width of widths) {
  test(`responsive smoke at ${width}px`, async ({ page }) => {
    page.setDefaultTimeout(10_000)
    const consoleErrors: string[] = []
    const failedRequests: string[] = []
    page.on('console', (message) => {
      if (message.type() === 'error' && !message.text().includes('status of 401 (Unauthorized)')) consoleErrors.push(message.text())
    })
    page.on('response', (response) => { if (response.status() >= 500) failedRequests.push(`${response.status()} ${response.url()}`) })

    await page.setViewportSize({ width, height: 900 })
    for (const route of routes) {
      await page.goto(route, { waitUntil: 'domcontentloaded' })
      await expect(page.locator('body')).toBeVisible()
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), { message: `no document overflow on ${route} at ${width}px` }).toBe(true)

      if (route === '/profile') await expect(page).toHaveURL(/\/login/)
      if (route === '/screener') await expect(page.locator('.table-scroll')).toBeVisible()
      if (route === '/stocks/SYNBANKA') {
        await expect(page.locator('.price-chart__container')).toBeVisible()
        await expect(page.getByText(/synthetic\/historical|historical records/i).first()).toBeVisible()
      }
      if (width <= 768 && route === '/') {
        const menu = page.locator('button[aria-controls="marketmitra-sidebar"]')
        await menu.click()
        await expect(menu).toHaveAttribute('aria-expanded', 'true')
        await page.keyboard.press('Escape')
        await expect(menu).toHaveAttribute('aria-expanded', 'false')
      }

      if ((width === 390 && route === '/') || (width === 768 && route === '/screener') || (width === 1440 && route === '/stocks/SYNBANKA')) {
        await page.screenshot({ path: `${process.env.TEMP ?? process.env.TMP ?? '/tmp'}/marketmitra-${width}-${route === '/' ? 'overview' : route.slice(1).replaceAll('/', '-')}.png`, fullPage: true })
      }
    }

    expect(consoleErrors, `console errors at ${width}px`).toEqual([])
    expect(failedRequests, `server errors at ${width}px`).toEqual([])
  })
}
