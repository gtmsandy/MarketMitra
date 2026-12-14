import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'

import {
  getMarketBreadth,
  getMarketOverview,
  getTopGainers,
  getTopLosers,
} from '../api/market'
import ErrorState from '../components/ErrorState'
import LoadingState from '../components/LoadingState'
import MarketBreadthCard from '../components/MarketBreadthCard'
import MarketMetricCard from '../components/MarketMetricCard'
import MarketMoversTable from '../components/MarketMoversTable'
import type {
  MarketBreadth,
  MarketMover,
  MarketOverview,
} from '../types/market'
import {
  formatCompactNpr,
  formatInteger,
  formatNumber,
  formatPercentage,
  formatSignedNumber,
  getChangeTone,
} from '../utils/formatters'
import { useLiveMarket } from '../live/useLiveMarket'

function DashboardPage() {
  const live = useLiveMarket()
  const [overview, setOverview] = useState<MarketOverview | null>(null)
  const [gainers, setGainers] = useState<MarketMover[] | null>(null)
  const [losers, setLosers] = useState<MarketMover[] | null>(null)
  const [breadth, setBreadth] = useState<MarketBreadth | null>(null)
  const [secondaryErrors, setSecondaryErrors] = useState<string[]>([])
  const [hasError, setHasError] = useState(false)
  const isRefreshingRef = useRef(false)
  const generation = useRef(0)

  const loadDashboard = useCallback(async () => {
    if (isRefreshingRef.current) return
    isRefreshingRef.current = true
    const current = ++generation.current
    const active = () => current === generation.current
    setHasError(false)
    setSecondaryErrors([])
    const failed = (section: string) => { if (active()) setSecondaryErrors(previous => [...previous, section]) }
    await Promise.allSettled([
      getMarketOverview().then(data => { if (active()) setOverview(data) }).catch(() => { if (active()) setHasError(true) }),
      getTopGainers().then(data => { if (active()) setGainers(data) }).catch(() => failed('Gainers')),
      getTopLosers().then(data => { if (active()) setLosers(data) }).catch(() => failed('Losers')),
      getMarketBreadth().then(data => { if (active()) setBreadth(data) }).catch(() => failed('Breadth')),
    ])
    if (active()) isRefreshingRef.current = false
  }, [])

  useEffect(() => {
    const timer = window.setTimeout(() => { void loadDashboard() }, 0)
    return () => { window.clearTimeout(timer); generation.current += 1; isRefreshingRef.current = false }
  }, [loadDashboard])

  // Auto-refresh: 30s polling only when market status is OPEN
  useEffect(() => {
    if (!overview || overview.data_freshness === 'HISTORICAL' || overview.market_status.toUpperCase() !== 'OPEN') {
      return
    }
    const timer = setInterval(() => {
      void loadDashboard()
    }, 30000)
    return () => clearInterval(timer)
  }, [overview, loadDashboard])
  if (!overview && !hasError) {
    return <LoadingState />
  }

  if (!overview) {
    return <ErrorState onRetry={() => void loadDashboard()} />
  }

  const liveIndex = live.state?.index ?? overview.nepse_index
  const liveBreadth = live.state && Object.keys(live.state.quotes).length ? (() => { const qs=Object.values(live.state!.quotes); const a=qs.filter(q=>(q.change_percent??0)>0).length; const d=qs.filter(q=>(q.change_percent??0)<0).length; const u=qs.length-a-d; const t=qs.length; return {observation_date:'CURRENT', advancing_count:a, declining_count:d, unchanged_count:u, total_count:t, advance_decline_ratio:d?a/d:null, advancing_percent:t?a*100/t:0, declining_percent:t?d*100/t:0, unchanged_percent:t?u*100/t:0} })() : breadth
  const indexChange = `${formatSignedNumber(overview.index_change)} (${formatPercentage(overview.index_change_percent)})`

  return (
    <main className="dashboard-content">
      {(hasError || secondaryErrors.length > 0) && <p role="status">Some market sections could not refresh. Previously loaded data is retained. <button onClick={() => void loadDashboard()}>Retry</button></p>}
      <section className="overview-section" aria-labelledby="market-overview-heading">
        <div className="section-heading">
          <div>
            <p className="section-heading__eyebrow">Market Overview</p>
            <h1 id="market-overview-heading">NEPSE Market Summary</h1>
          </div>
          <p>
            {overview.data_freshness === 'LIVE'
              ? 'Current values reflect the latest authorized market feed.'
              : 'Historical snapshot for the observation date shown.'}
          </p>
        </div>
        <div className="metric-grid">
          <MarketMetricCard
            label="NEPSE Index"
            value={formatNumber(liveIndex, 2)}
            change={indexChange}
            detail="Index movement"
            tone={getChangeTone(overview.index_change)}
          />
          <MarketMetricCard
            label="Turnover"
            value={overview.turnover !== null ? formatCompactNpr(overview.turnover) : "—"}
            detail="Total traded value"
          />
          <MarketMetricCard
            label="Total Volume"
            value={overview.total_volume !== null ? formatInteger(overview.total_volume) : "—"}
            detail="Shares traded"
          />
          <MarketMetricCard
            label="Transactions"
            value={overview.total_transactions !== null ? formatInteger(overview.total_transactions) : "—"}
            detail="Completed trades"
          />
        </div>
      </section>

      <div className="dashboard-analytics-grid">
        {breadth || liveBreadth || secondaryErrors.includes('Breadth') ? <MarketBreadthCard breadth={liveBreadth ?? breadth} /> : <div className="loading-card" role="status" aria-label="Loading market breadth" />}
      </div>

      <section className="market-tables" aria-label="Market activity">
        {gainers ? <MarketMoversTable title="Top Equity Gainers" rows={gainers} limit={10} /> : <div className="loading-table" role="status" aria-label={secondaryErrors.includes('Gainers') ? 'Gainers unavailable' : 'Loading gainers'} />}
        {losers ? <MarketMoversTable title="Top Equity Losers" rows={losers} limit={10} /> : <div className="loading-table" role="status" aria-label={secondaryErrors.includes('Losers') ? 'Losers unavailable' : 'Loading losers'} />}
      </section>
      <section className="dashboard-action-grid" aria-label="More market analytics">
        <Link className="dashboard-action-card" to="/market/movers"><strong>All market movers</strong><span>Gainers, losers and most active equities</span></Link>
        <Link className="dashboard-action-card" to="/market/sectors"><strong>Sector performance</strong><span>Compare common equity sectors</span></Link>
        <Link className="dashboard-action-card" to="/market/heatmap"><strong>Market heatmap</strong><span>Scan performance across the session</span></Link>
      </section>
    </main>
  )
}

export default DashboardPage
