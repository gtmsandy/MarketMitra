import { afterEach, expect, it, vi } from 'vitest'

afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers() })

it('coalesces overview consumers, expires historical data and never retains failures', async () => {
  vi.resetModules()
  vi.useFakeTimers()
  const fetch = vi.fn().mockResolvedValue({ok:true, json:async () => ({data_freshness:'HISTORICAL'})})
  vi.stubGlobal('fetch', fetch)
  const { getMarketOverview } = await import('../src/api/market')
  const first = getMarketOverview()
  expect(getMarketOverview()).toBe(first)
  await first
  await getMarketOverview()
  expect(fetch).toHaveBeenCalledTimes(1)
  vi.advanceTimersByTime(5001)
  fetch.mockRejectedValueOnce(new Error('offline'))
  await expect(getMarketOverview()).rejects.toThrow('offline')
  await getMarketOverview()
  expect(fetch).toHaveBeenCalledTimes(3)
})

it('does not reuse live observations after the in-flight request resolves', async () => {
  vi.resetModules()
  const fetch = vi.fn().mockResolvedValue({ok:true, json:async () => ({data_freshness:'LIVE'})})
  vi.stubGlobal('fetch', fetch)
  const { getMarketOverview } = await import('../src/api/market')
  await getMarketOverview()
  await getMarketOverview()
  expect(fetch).toHaveBeenCalledTimes(2)
})
