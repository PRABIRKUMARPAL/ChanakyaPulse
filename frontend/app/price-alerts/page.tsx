'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'

type PriceAlert = {
  id: string
  symbol: string
  targetPrice: number
  condition: 'above' | 'below'
  createdAt: string
}

const STORAGE_KEY = 'chanakyapulse-price-alerts'

export default function PriceAlertsPage() {
  const [alerts, setAlerts] = useState<PriceAlert[]>([])
  const [symbol, setSymbol] = useState('')
  const [targetPrice, setTargetPrice] = useState('')
  const [condition, setCondition] = useState<'above' | 'below'>('above')
  const [message, setMessage] = useState('')

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY)
      if (saved) setAlerts(JSON.parse(saved) as PriceAlert[])
    } catch {
      setMessage('Could not load locally saved alerts in this browser.')
    }
  }, [])

  function saveAlerts(next: PriceAlert[]) {
    setAlerts(next)
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
      setMessage('Alert rule saved in this browser.')
    } catch {
      setMessage('Browser storage is unavailable. The alert was not saved.')
    }
  }

  function addAlert(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const cleanSymbol = symbol.trim().toUpperCase()
    const price = Number(targetPrice)
    if (!cleanSymbol || !Number.isFinite(price) || price <= 0) {
      setMessage('Enter a valid stock symbol and target price.')
      return
    }
    const next = [{
      id: crypto.randomUUID(),
      symbol: cleanSymbol,
      targetPrice: price,
      condition,
      createdAt: new Date().toISOString(),
    }, ...alerts]
    saveAlerts(next)
    setSymbol('')
    setTargetPrice('')
  }

  function removeAlert(id: string) {
    saveAlerts(alerts.filter((alert) => alert.id !== id))
    setMessage('Alert rule removed.')
  }

  return (
    <section className="mx-auto max-w-4xl space-y-6">
      <div>
        <Link href="/dashboard" className="text-sm font-medium text-blue-600 hover:underline">
          ← Back to Dashboard
        </Link>
        <h1 className="mt-2 text-3xl font-bold text-gray-900">Price Alerts</h1>
        <p className="mt-1 text-sm text-gray-600">
          Create and manage target-price rules for stocks.
        </p>
      </div>

      <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
        These rules are currently saved only in this browser. Automatic background monitoring,
        push notifications, and cross-device sync are not connected to the backend yet.
      </div>

      <form onSubmit={addAlert} className="grid gap-4 rounded-xl border bg-white p-6 shadow-sm sm:grid-cols-2">
        <label className="space-y-1 text-sm font-medium text-gray-700">
          Stock symbol
          <input
            value={symbol}
            onChange={(event) => setSymbol(event.target.value)}
            placeholder="e.g. RELIANCE.NS"
            className="w-full rounded-lg border border-gray-300 px-3 py-2"
            required
            maxLength={20}
          />
        </label>
        <label className="space-y-1 text-sm font-medium text-gray-700">
          Target price (₹)
          <input
            type="number"
            min="0.01"
            step="0.01"
            value={targetPrice}
            onChange={(event) => setTargetPrice(event.target.value)}
            placeholder="e.g. 1500"
            className="w-full rounded-lg border border-gray-300 px-3 py-2"
            required
          />
        </label>
        <label className="space-y-1 text-sm font-medium text-gray-700">
          Trigger condition
          <select
            value={condition}
            onChange={(event) => setCondition(event.target.value as 'above' | 'below')}
            className="w-full rounded-lg border border-gray-300 px-3 py-2"
          >
            <option value="above">Price rises above target</option>
            <option value="below">Price falls below target</option>
          </select>
        </label>
        <div className="flex items-end">
          <button type="submit" className="w-full rounded-lg bg-blue-600 px-4 py-2 font-semibold text-white hover:bg-blue-700">
            Save alert rule
          </button>
        </div>
      </form>

      {message && <p role="status" className="text-sm text-gray-600">{message}</p>}

      <div className="overflow-hidden rounded-xl border bg-white shadow-sm">
        <div className="border-b px-6 py-4">
          <h2 className="font-semibold text-gray-900">Your alert rules ({alerts.length})</h2>
        </div>
        {alerts.length === 0 ? (
          <p className="p-6 text-sm text-gray-500">No alert rules saved yet.</p>
        ) : (
          <ul className="divide-y">
            {alerts.map((alert) => (
              <li key={alert.id} className="flex flex-wrap items-center justify-between gap-3 p-5">
                <div>
                  <p className="font-semibold text-gray-900">{alert.symbol}</p>
                  <p className="text-sm text-gray-600">
                    Notify when price goes {alert.condition} ₹{alert.targetPrice.toLocaleString('en-IN')}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => removeAlert(alert.id)}
                  className="rounded-lg border border-red-200 px-3 py-1.5 text-sm font-medium text-red-700 hover:bg-red-50"
                >
                  Delete
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  )
}
