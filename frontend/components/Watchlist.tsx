'use client'

import { useEffect, useState } from 'react'
import StockCard from '@/components/StockCard'

const STORAGE_KEY = 'chanakya-pulse-watchlist'

export default function Watchlist() {
  const [symbols, setSymbols] = useState<string[]>([])
  const [input, setInput] = useState('')
  const [ready, setReady] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY)
      if (saved) {
        const parsed: unknown = JSON.parse(saved)
        if (Array.isArray(parsed)) {
          setSymbols([...new Set(parsed.filter((item): item is string =>
            typeof item === 'string' && /^[A-Z0-9.^=-]{1,20}$/.test(item)
          ).map((item) => item.toUpperCase()))])
        }
      }
    } catch {
      setError('Could not load the saved watchlist.')
    } finally {
      setReady(true)
    }
  }, [])

  useEffect(() => {
    if (ready) window.localStorage.setItem(STORAGE_KEY, JSON.stringify(symbols))
  }, [symbols, ready])

  const addSymbol = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const symbol = input.trim().toUpperCase()
    if (!/^[A-Z0-9.^=-]{1,20}$/.test(symbol)) {
      setError('Enter a valid ticker symbol.')
      return
    }
    if (symbols.includes(symbol)) {
      setError(`${symbol} is already in your watchlist.`)
      return
    }
    setSymbols((current) => [...current, symbol])
    setInput('')
    setError('')
  }

  const removeSymbol = (symbol: string) => {
    setSymbols((current) => current.filter((item) => item !== symbol))
  }

  if (!ready) return <p className="text-sm text-gray-500">Loading watchlist…</p>

  return (
    <section aria-label="Stock watchlist">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mb-4">
        <div>
          <h2 className="text-xl font-semibold text-gray-900">My Watchlist</h2>
          <p className="text-sm text-gray-500">Track symbols you want to follow.</p>
        </div>
        <form onSubmit={addSymbol} className="flex gap-2">
          <label className="sr-only" htmlFor="watchlist-symbol">Stock symbol</label>
          <input
            id="watchlist-symbol"
            value={input}
            onChange={(event) => setInput(event.target.value.toUpperCase())}
            placeholder="e.g. AAPL or RELIANCE.NS"
            maxLength={20}
            className="min-w-0 rounded-md border border-gray-300 px-3 py-2 text-sm"
          />
          <button type="submit" className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700">
            Add
          </button>
        </form>
      </div>
      {error && <p role="alert" className="mb-3 text-sm text-red-600">{error}</p>}
      {symbols.length === 0 ? (
        <p className="rounded-lg border border-dashed p-6 text-center text-sm text-gray-500">
          Your watchlist is empty. Add a ticker to start tracking it.
        </p>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {symbols.map((symbol) => (
            <StockCard key={symbol} symbol={symbol} onRemove={() => removeSymbol(symbol)} />
          ))}
        </div>
      )}
    </section>
  )
}
