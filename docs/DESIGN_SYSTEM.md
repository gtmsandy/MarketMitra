# MarketMitra design system

MarketMitra is an investor research workspace, not a trading terminal. The interface prioritizes quick comparison, readable evidence, and clear historical-data provenance.

## Foundations

- **Canvas:** `#f4f7fb`; cards use white with a 1px `#e3e8ef` border and a restrained shadow.
- **Ink:** `#172033` for headings and values, `#667085` for supporting copy.
- **Action:** `#2457d6` with `#173b9e` for emphasis and keyboard focus.
- **Sidebar:** `#111b2e`; active links use `#223252` and a blue inset bar.
- **Meaning:** positive `#087443`, negative `#c0372b`, and neutral `#667085`. Never use color alone to communicate a financial state.

## Type and layout

The app uses the system sans stack (`Inter`, `Segoe UI`, `system-ui`) with tabular numerals for prices and percentages. Content uses a readable max width and responsive grids rather than fixed dashboards.

Breakpoints are intentionally small and practical: 560px for compact controls, 900px for the sidebar-to-drawer transition, and fluid `clamp()` spacing between them. The UI is checked at 320px, 390px, 768px, 1024px, 1280px, and 1920px.

## Shared patterns

- The shell has a persistent desktop sidebar, a sticky status/search top bar, and a mobile drawer with a scrim.
- Page headings pair a short eyebrow with one descriptive sentence.
- Panels use `12px` corners, generous whitespace, and a clear heading row.
- Loading, error, and empty states retain the same panel rhythm and never invent market values.
- Historical/synthetic badges remain visible near market status and chart context.

## Accessibility

All navigation is real links, focusable controls have visible focus rings, and the mobile drawer exposes its expanded state and a labeled close control. Reduced-motion preferences disable nonessential transitions. Tables retain captions for screen readers and charts have textual labels for indicator context.
