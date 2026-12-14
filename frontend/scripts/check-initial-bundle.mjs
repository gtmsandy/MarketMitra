import { readFileSync, statSync } from 'node:fs'

// Count entry scripts and module preloads, not deferred route chunks.
const html = readFileSync(new URL('../dist/index.html', import.meta.url), 'utf8')
const assets = new Set([...html.matchAll(/(?:src|href)="(\/assets\/[^" ]+\.js)"/g)].map(match => match[1]))
if (!assets.size) throw new Error('No initial JavaScript found in built HTML')
const bytes = [...assets].reduce((sum, asset) => sum + statSync(new URL(`../dist${asset}`, import.meta.url)).size, 0)
console.log(`Initial JavaScript: ${bytes} bytes (budget: 300000)`)
if (bytes > 300000) throw new Error('Initial JavaScript budget exceeded; keep page-specific modules lazy')
