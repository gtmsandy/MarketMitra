import { request, type FullConfig } from '@playwright/test'

import { verifyLocalApi } from './support.js'

export default async function globalSetup(_config: FullConfig) {
  if (process.env.PLAYWRIGHT_AUTH_E2E === 'true') {
    const expected = {
      PLAYWRIGHT_E2E_DATABASE_NAME: 'marketmitra_ci',
      PLAYWRIGHT_E2E_DATABASE_ROLE: 'marketmitra_ci',
      PLAYWRIGHT_E2E_DATABASE_CONFIRMATION: 'marketmitra_ci/marketmitra_ci',
    }
    for (const [name, value] of Object.entries(expected)) {
      if (process.env[name] !== value) throw new Error(`${name} must identify the disposable CI database exactly`)
    }
    if (!process.env.PLAYWRIGHT_E2E_USER_PASSWORD) throw new Error('PLAYWRIGHT_E2E_USER_PASSWORD is required for authenticated E2E')
  }
  const context = await request.newContext()
  try {
    await verifyLocalApi(context)
  } finally {
    await context.dispose()
  }
}
