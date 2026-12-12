import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

import { resolveApiBaseUrl } from './src/config/runtime.js'

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_')
  // A unified deployment serves the API from the browser's own origin, so it
  // intentionally has no production API-origin variable. Local and split
  // deployments still validate an explicitly configured origin.
  if (env.VITE_API_BASE_URL) {
    resolveApiBaseUrl({
      mode,
      configuredUrl: env.VITE_API_BASE_URL,
    })
  }

  return {
    plugins: [react()],
  }
})
