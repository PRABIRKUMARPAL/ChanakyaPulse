'use client'

import { useEffect, useState } from 'react'
import { healthCheck } from '@/lib/api'
import Watchlist from '@/components/Watchlist'
import { useAuth } from '@/hooks/useAuth'
import Link from 'next/link';

import {
  ResponsiveContainer,
  AreaChart,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  Area,
} from 'recharts'

const chartData = [
  { day: 'Mon', value: 10 },
  { day: 'Tue', value: 20 },
  { day: 'Wed', value: 30 },
]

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

        <div className="bg-white p-6 rounded-lg shadow">
          <h3 className="text-lg font-semibold mb-2">📈 Market Overview</h3>
          <p className="text-gray-600">Real-time market data and trends</p>
        </div>

        <div className="bg-white p-6 rounded-lg shadow">
          <h3 className="text-lg font-semibold mb-2">🔔 Price Alerts</h3>
          <p className="text-gray-600">Set up custom price notifications</p>
        </div>
      </div>

      {/* Chart Section */}
      <div className="bg-white p-6 rounded-lg shadow mb-8">
        <h3 className="text-lg font-semibold mb-4">📈 Portfolio Performance</h3>
        <div className="w-full h-[300px]">
          <ResponsiveContainer>
            <AreaChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="day" />
              <YAxis />
              <Tooltip />
              <Legend />
              <Area
                type="monotone"
                dataKey="value"
                stroke="#8884d8"
                fill="#8884d8"
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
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
