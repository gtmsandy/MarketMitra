import { lazy, Suspense, useEffect, useState } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'

import AppHeader from './components/AppHeader'
import DashboardPage from './pages/DashboardPage'
import LoadingState from './components/LoadingState'
import { getMarketOverview } from './api/market'
import type { MarketOverview } from './types/market'

const StockDetailPage = lazy(() => import('./pages/StockDetailPage'))
const MarketMoversPage = lazy(() => import('./pages/MarketMoversPage'))
const SectorPerformancePage = lazy(() => import('./pages/SectorPerformancePage'))
const MarketHeatmapPage = lazy(() => import('./pages/MarketHeatmapPage'))
const NotFoundPage = lazy(() => import('./pages/NotFoundPage'))
const LoginPage = lazy(() => import('./pages/LoginPage'))
const RegisterPage = lazy(() => import('./pages/RegisterPage'))
const ProfilePage = lazy(() => import('./pages/ProfilePage'))
const AdminPage = lazy(() => import('./pages/AdminPage'))
const WatchlistsPage = lazy(() => import('./pages/WatchlistsPage'))
const ScreenerPage = lazy(() => import('./pages/ScreenerPage'))
const PortfolioPage = lazy(() => import('./pages/PortfolioPage'))

function App() {
  const [overview, setOverview] = useState<MarketOverview | null>(null)

  useEffect(() => {
    let cancelled = false
    void getMarketOverview().then((data) => { if (!cancelled) setOverview(data) }).catch(() => undefined)
    return () => { cancelled = true }
  }, [])

  return (
    <BrowserRouter>
      <div className="dashboard">
        <AppHeader overview={overview} />
        <Suspense fallback={<LoadingState />}>
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/market/movers" element={<MarketMoversPage />} />
          <Route path="/market/sectors" element={<SectorPerformancePage />} />
          <Route path="/market/heatmap" element={<MarketHeatmapPage />} />
          <Route path="/stocks/:symbol" element={<StockDetailPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/watchlists" element={<WatchlistsPage />} />
          <Route path="/portfolio" element={<PortfolioPage />} />
          <Route path="/screener" element={<ScreenerPage />} />
          <Route path="/admin" element={<AdminPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
        </Suspense>
      </div>
    </BrowserRouter>
  )
}

export default App
