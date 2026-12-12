import { useEffect, useState } from 'react'
import { Link, NavLink } from 'react-router-dom'

import type { MarketOverview } from '../types/market'
import { formatObservationDate } from '../utils/formatters'
import StockSearch from './StockSearch'
import { useLiveMarket } from '../live/useLiveMarket'
import { useAuth } from '../auth/useAuth'

type AppHeaderProps = { overview: MarketOverview | null }

const navigation = [
  ['/', 'Overview'],
  ['/market/movers', 'Movers'],
  ['/market/sectors', 'Sectors'],
  ['/market/heatmap', 'Heatmap'],
  ['/screener', 'Screener'],
] as const

function AppHeader({ overview }: AppHeaderProps) {
  const [menuOpen, setMenuOpen] = useState(false)
  const live = useLiveMarket()
  const auth = useAuth()
  const rawStatus = overview?.market_status.toUpperCase() || 'CLOSED'
  let statusClass = 'closed'
  if (rawStatus === 'OPEN') statusClass = 'open'
  else if (rawStatus === 'HALTED') statusClass = 'halted'
  else if (rawStatus === 'DATA_UNAVAILABLE') statusClass = 'unavailable'
  else if (rawStatus === 'STALE') statusClass = 'stale'
  const dataBadge = live.state?.provider === 'DEVELOPMENT_REPLAY' ? 'DEVELOPMENT REPLAY' : (overview?.data_freshness?.replace('_', ' ') ?? (rawStatus === 'OPEN' ? 'LIVE' : 'HISTORICAL'))
  const badgeClass = dataBadge === 'LIVE' ? 'market-badge--live' : 'market-badge--historical'
  const statusLabel = dataBadge === 'LIVE' ? 'Market' : 'Snapshot status'

  useEffect(() => {
    if (!menuOpen) return undefined
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setMenuOpen(false)
    }
    window.addEventListener('keydown', closeOnEscape)
    return () => window.removeEventListener('keydown', closeOnEscape)
  }, [menuOpen])

  return <>
    <aside id="marketmitra-sidebar" className={`app-sidebar${menuOpen ? ' app-sidebar--open' : ''}`} aria-label="MarketMitra navigation">
      <Link className="app-sidebar__brand" to="/" onClick={() => setMenuOpen(false)}>
        <span className="app-sidebar__mark" aria-hidden="true">M</span>
        <span><strong>Market</strong>Mitra<small>NEPSE RESEARCH</small></span>
      </Link>
      <p className="app-sidebar__label">Workspace</p>
      <nav className="app-sidebar__nav" aria-label="Primary navigation">
        {navigation.map(([to, label]) => <NavLink key={to} to={to} end={to === '/'} onClick={() => setMenuOpen(false)}>{label}</NavLink>)}
        <NavLink to="/watchlists" onClick={() => setMenuOpen(false)}>Watchlists</NavLink>
        <NavLink to="/portfolio" onClick={() => setMenuOpen(false)}>Portfolio</NavLink>
      </nav>
      <div className="app-sidebar__footer"><span className="data-dot" aria-hidden="true" /> Synthetic historical data</div>
    </aside>
    {menuOpen && <button className="app-sidebar__scrim" aria-label="Close navigation" onClick={() => setMenuOpen(false)} />}
    <header className="app-header">
      <button className="app-menu-toggle" type="button" aria-label={menuOpen ? 'Close navigation' : 'Open navigation'} aria-expanded={menuOpen} aria-controls="marketmitra-sidebar" onClick={() => setMenuOpen((open) => !open)}>☰</button>
      <div className="app-header__identity">
        <Link className="app-header__brand" to="/" aria-label="MarketMitra dashboard">MarketMitra</Link>
        <span className="app-header__section">Investor workspace</span>
      </div>
      <StockSearch />
      <div className="app-header__account">
        {auth.user ? <><Link to="/profile">{auth.user.display_name}</Link>{auth.user.role === 'ADMIN' && <Link to="/admin">Admin</Link>}</> : <><Link to="/login">Sign in</Link><Link to="/register">Register</Link></>}
      </div>
      <div className="app-header__meta">
        {overview ? <><span className={`market-status market-status--${statusClass}`}>{statusLabel} {overview.market_status}</span><span className={`market-badge ${badgeClass}`}>{dataBadge}</span><span>Updated {formatObservationDate(overview.last_updated)}</span><span>Session {overview.observation_date ?? '—'}</span></> : <span>Market data loading</span>}
      </div>
    </header>
  </>
}

export default AppHeader
