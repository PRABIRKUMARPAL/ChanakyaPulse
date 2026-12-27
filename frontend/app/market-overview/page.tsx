'use client'

import { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { stockAPI, type StockData } from '@/lib/api'

const MARKET_SYMBOLS = ['^NSEI', '^BSESN', 'RELIANCE.NS', 'TCS.NS', 'INFY.NS']

const MARKET_NAMES: Record<string, string> = {
  '^NSEI': 'NIFTY 50',
  '^BSESN': 'SENSEX',
  'RELIANCE.NS': 'Reliance Industries',
  'TCS.NS': 'Tata Consultancy Services',
  'INFY.NS': 'Infosys',
}

function formatPrice(value: number) {
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 2,
  }).format(value)
}

export default function MarketOverviewPage() {
  const [stocks, setStocks] = useState<Record<string, StockData>>({})
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadMarketData = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const result = await stockAPI.getMultipleStocks(MARKET_SYMBOLS)
      setStocks(result)
      if (Object.keys(result).length === 0) {
        setError('Market data is temporarily unavailable. Please try again shortly.')
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load market data right now.')
      setStocks({})
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadMarketData()
  }, [loadMarketData])

  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <Link href="/dashboard" className="text-sm font-medium text-blue-600 hover:underline">
            ← Back to Dashboard
          </Link>
          <h1 className="mt-2 text-3xl font-bold text-gray-900">Market Overview</h1>
          <p className="mt-1 text-sm text-gray-600">
            Indian market indices and selected large-cap stocks.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadMarketData()}
          disabled={loading}
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {loading ? 'Refreshing…' : 'Refresh market data'}
        </button>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
          {error}
        </div>
      )}

      {loading && Object.keys(stocks).length === 0 ? (
        <div className="rounded-lg border bg-white p-8 text-center text-gray-600">
          Loading market data…
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {MARKET_SYMBOLS.map((symbol) => {
            const stock = stocks[symbol]
            const positive = (stock?.change ?? 0) >= 0
            return (
              <Link href={`/research/${encodeURIComponent(symbol)}`} key={symbol} className="block rounded-xl border border-gray-200 bg-white p-5 shadow-sm transition-all hover:-translate-y-1 hover:border-blue-400 hover:shadow-lg focus:outline-none focus:ring-2 focus:ring-blue-500">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-sm font-medium text-gray-500">{symbol}</p>
                    <h2 className="mt-1 text-lg font-semibold text-gray-900">
                      {MARKET_NAMES[symbol]}
                    </h2>
                  </div>
                  <span className="rounded-md bg-gray-100 px-2 py-1 text-xs font-medium text-gray-600">
                    {symbol.endsWith('.NS') ? 'NSE' : 'Index'}
                  </span>
                </div>
                {stock ? (
                  <>
                    <p className="mt-5 text-2xl font-bold tabular-nums text-gray-900">
                      {formatPrice(stock.price)}
                    </p>
                    <p className={`mt-2 text-sm font-semibold ${positive ? 'text-green-700' : 'text-red-700'}`}>
                      {positive ? '+' : ''}{stock.change.toFixed(2)} ({positive ? '+' : ''}{stock.change_percent.toFixed(2)}%)
                    </p>
                    <p className="mt-3 text-xs text-gray-500">
                      Updated {new Date(stock.last_updated).toLocaleString('en-IN')}
                    </p>
                  </>
                ) : (
                  <p className="mt-5 text-sm text-gray-500">Data unavailable for this symbol.</p>
                )}
              </Link>
            )
          })}
        </div>
      )}

      <p className="text-xs text-gray-500">
        Market quotes are supplied by the configured stock-data provider and may be delayed.
        This page is for information only, not investment advice.
      </p>
    </section>
  )
}
