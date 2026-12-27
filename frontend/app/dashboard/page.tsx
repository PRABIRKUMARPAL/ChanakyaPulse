'use client'

import { useEffect, useState } from 'react'
import { healthCheck } from '@/lib/api'
import Watchlist from '@/components/Watchlist'
import { useAuth } from '@/hooks/useAuth'
import Link from 'next/link';

import {
} from 'recharts'

export default function Dashboard() {
  const [backendStatus, setBackendStatus] = useState<'checking' | 'connected' | 'error'>('checking')
  const { isAuthenticated, loading: authLoading } = useAuth()

  useEffect(() => {
    let interval: NodeJS.Timeout

    const checkBackend = async () => {
      try {
        await healthCheck()
        setBackendStatus('connected')
        clearInterval(interval)
      } catch {
        setBackendStatus('error')
      }
    }

    checkBackend()
    interval = setInterval(checkBackend, 5000)

    return () => clearInterval(interval)
  }, [])
if (authLoading) {
  return (
    <div className="text-center py-12">
      <p className="text-gray-600">Checking authentication...</p>
    </div>
  )
}
  if (!isAuthenticated) {
    return (
      <div className="text-center py-12">
        <h2 className="text-2xl font-bold text-gray-900 mb-4">
          Welcome to Chanakya Pulse
        </h2>
        <p className="text-gray-600 mb-8">
          Please log in to access your dashboard.
        </p>
        <Link
          href="/login"
          className="bg-blue-600 text-white px-6 py-3 rounded-lg font-semibold hover:bg-blue-700"
        >
          Sign In
        </Link>
      </div>
    )
  }

  return (
    <>
      {/* Status Header */}
      <div className="mb-6 p-4 bg-white rounded-lg shadow">
        <div className="flex justify-between items-center">
          <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
          <span
            className={`px-3 py-1 rounded-full text-sm font-medium ${
              backendStatus === 'connected'
                ? 'bg-green-100 text-green-800'
                : backendStatus === 'error'
                ? 'bg-red-100 text-red-800'
                : 'bg-yellow-100 text-yellow-800'
            }`}
          >
            {backendStatus === 'connected' && '✅ Backend Connected'}
            {backendStatus === 'error' && '❌ Backend Error (retrying...)'}
            {backendStatus === 'checking' && '🔄 Checking backend...'}
          </span>
        </div>
      </div>

      {/* Quick Actions */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
        <Link
          href="/portfolio"
          className="bg-white p-6 rounded-lg shadow hover:shadow-lg transition-shadow"
        >
          <h3 className="text-lg font-semibold mb-2">📊 My Portfolio</h3>
          <p className="text-gray-600">View and manage your investments</p>
        </Link>

        <a
          href="/market-overview"
          className="group block cursor-pointer rounded-xl border border-gray-200 bg-white p-6 shadow-sm transition-all duration-200 hover:-translate-y-1 hover:border-blue-400 hover:bg-blue-50 hover:shadow-xl focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
        >
          <h3 className="mb-2 text-lg font-semibold text-gray-900 transition-colors group-hover:text-blue-700">📈 Market Overview</h3>
          <p className="text-gray-600">Real-time market data and trends</p>
          <span className="mt-3 inline-block text-sm font-medium text-blue-600">View market →</span>
        </a>

        <a
          href="/price-alerts"
          className="block cursor-pointer bg-white p-6 rounded-lg shadow hover:shadow-lg transition-shadow focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          <h3 className="mb-2 text-lg font-semibold text-gray-900 transition-colors group-hover:text-blue-700">🔔 Price Alerts</h3>
          <p className="text-gray-600">Create and manage your price alert rules</p>
          <span className="mt-3 inline-block text-sm font-medium text-blue-600">Manage alerts →</span>
        </a>
      </div>

      {/* Historical performance is not yet backed by a persisted time-series endpoint. */}
      <div className="mb-8 rounded-lg border border-dashed border-gray-300 bg-white p-6">
        <h3 className="text-lg font-semibold text-gray-900">Portfolio Performance</h3>
        <p className="mt-2 text-sm text-gray-600">
          Performance charts will appear here once historical portfolio valuations are available.
          Current holdings and valuation are available in My Portfolio.
        </p>
        <Link href="/portfolio" className="mt-3 inline-block text-sm font-medium text-blue-600 hover:underline">
          View portfolio
        </Link>
      </div>

      {/* Watchlist */}
      <div className="bg-white shadow rounded-lg">
        <div className="px-4 py-5 sm:p-6">
          <Watchlist />
        </div>
      </div>
    </>
  )
}
