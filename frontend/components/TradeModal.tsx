'use client'

import { useEffect, useRef, useState } from 'react'
import { portfolioAPI, stockAPI } from '@/lib/api'

interface TradeModalProps {
  isOpen: boolean
  onClose: () => void
  symbol?: string
  type: 'buy' | 'sell'
  currentPrice?: number
}

export default function TradeModal({
  isOpen,
  onClose,
  symbol,
  type,
  currentPrice,
}: TradeModalProps) {
  const [tradeSymbol, setTradeSymbol] = useState(symbol || '')
  const [shares, setShares] = useState('')
  const [price, setPrice] = useState(currentPrice?.toString() || '')
  const [loading, setLoading] = useState(false)
  const [quoteLoading, setQuoteLoading] = useState(false)
  const [error, setError] = useState('')
  const [stockName, setStockName] = useState('')
  const quoteRequestId = useRef(0)

  useEffect(() => {
    if (!isOpen) return
    const requestId = ++quoteRequestId.current
    const initialSymbol = (symbol || '').trim().toUpperCase()
    setTradeSymbol(initialSymbol)
    setShares('')
    setPrice(currentPrice?.toString() || '')
    setError('')
    setStockName('')

    if (initialSymbol && !currentPrice) {
      setQuoteLoading(true)
      stockAPI.getStock(initialSymbol)
        .then((quote) => {
          if (requestId !== quoteRequestId.current) return
          setStockName(quote.name)
          setPrice(String(quote.price))
        })
        .catch(() => {
          if (requestId === quoteRequestId.current) {
            setError('Could not retrieve a market quote for this symbol.')
          }
        })
        .finally(() => {
          if (requestId === quoteRequestId.current) setQuoteLoading(false)
        })
    }

    return () => {
      quoteRequestId.current += 1
    }
  }, [isOpen, symbol, currentPrice])

  const handleSymbolChange = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const nextSymbol = event.target.value.toUpperCase().trim()
    const requestId = ++quoteRequestId.current
    setTradeSymbol(nextSymbol)
    setStockName('')
    if (!nextSymbol) {
      setPrice('')
      return
    }
    if (nextSymbol.length < 1) return

    setQuoteLoading(true)
    try {
      const quote = await stockAPI.getStock(nextSymbol)
      if (requestId === quoteRequestId.current) {
        setStockName(quote.name)
        setPrice(String(quote.price))
        setError('')
      }
    } catch {
      if (requestId === quoteRequestId.current) {
        setStockName('')
        setPrice('')
        setError('Could not retrieve a market quote for this symbol.')
      }
    } finally {
      if (requestId === quoteRequestId.current) setQuoteLoading(false)
    }
  }

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const quantity = Number(shares)
    const executionPrice = Number(price)

    if (!/^[A-Z0-9.^=-]{1,20}$/.test(tradeSymbol)) {
      setError('Enter a valid stock ticker.')
      return
    }
    if (!Number.isInteger(quantity) || quantity <= 0) {
      setError('Shares must be a positive whole number.')
      return
    }
    if (!Number.isFinite(executionPrice) || executionPrice <= 0) {
      setError('Enter a valid price greater than zero.')
      return
    }

    setError('')
    setLoading(true)
    try {
      await portfolioAPI.addTransaction({
        symbol: tradeSymbol,
        transaction_type: type,
        shares: quantity,
        price: executionPrice,
      })
      window.dispatchEvent(new Event('chanakya:portfolio-updated'))
      onClose()
    } catch (err: unknown) {
      const message =
        typeof err === 'object' && err !== null && 'message' in err
          ? String((err as { message: unknown }).message)
          : 'Transaction failed. Please try again.'
      setError(message)
    } finally {
      setLoading(false)
    }
  }

  if (!isOpen) return null

  const total = Number(price) * Number(shares || 0)
  const validTotal = Number.isFinite(total) ? total : 0

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" role="presentation">
      <div className="w-full max-w-md rounded-lg bg-white shadow-xl" role="dialog" aria-modal="true" aria-labelledby="trade-modal-title">
        <div className="p-6">
          <div className="mb-4 flex items-center justify-between">
            <h2 id="trade-modal-title" className="text-xl font-semibold capitalize">{type} Stocks</h2>
            <button type="button" onClick={onClose} aria-label="Close trade dialog" className="text-2xl text-gray-500 hover:text-gray-700">×</button>
          </div>

          {error && <p role="alert" className="mb-4 rounded border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="trade-symbol" className="mb-1 block text-sm font-medium text-gray-700">Stock Symbol</label>
              <input
                id="trade-symbol"
                type="text"
                value={tradeSymbol}
                onChange={handleSymbolChange}
                className="w-full rounded-md border border-gray-300 px-3 py-2 uppercase"
                placeholder="e.g. AAPL or RELIANCE.NS"
                maxLength={20}
                required
                disabled={!!symbol || loading}
              />
              {quoteLoading && <p className="mt-1 text-xs text-gray-500">Fetching market quote…</p>}
              {stockName && <p className="mt-1 text-sm text-gray-600">{stockName}</p>}
            </div>

            <div>
              <label htmlFor="trade-shares" className="mb-1 block text-sm font-medium text-gray-700">Shares</label>
              <input
                id="trade-shares"
                type="number"
                value={shares}
                onChange={(event) => setShares(event.target.value)}
                className="w-full rounded-md border border-gray-300 px-3 py-2"
                placeholder="Number of shares"
                min="1"
                step="1"
                required
                disabled={loading}
              />
            </div>

            <div>
              <label htmlFor="trade-price" className="mb-1 block text-sm font-medium text-gray-700">Price per Share</label>
              <input
                id="trade-price"
                type="number"
                value={price}
                onChange={(event) => setPrice(event.target.value)}
                className="w-full rounded-md border border-gray-300 px-3 py-2"
                placeholder="Price per share"
                min="0.01"
                step="0.01"
                required
                disabled={loading}
              />
            </div>

            {shares && price && (
              <div className="rounded bg-gray-50 p-3 text-sm">
                <div className="flex justify-between">
                  <span>Total {type === 'buy' ? 'cost' : 'proceeds'}</span>
                  <strong>{validTotal.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</strong>
                </div>
              </div>
            )}

            <div className="flex gap-3 pt-2">
              <button type="button" onClick={onClose} disabled={loading} className="flex-1 rounded-md border border-gray-300 px-4 py-2 text-gray-700 hover:bg-gray-50 disabled:opacity-50">Cancel</button>
              <button type="submit" disabled={loading || quoteLoading} className={`flex-1 rounded-md px-4 py-2 text-white disabled:opacity-50 ${type === 'buy' ? 'bg-green-600 hover:bg-green-700' : 'bg-red-600 hover:bg-red-700'}`}>
                {loading ? 'Processing…' : `Confirm ${type === 'buy' ? 'Buy' : 'Sell'}`}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  )
}
