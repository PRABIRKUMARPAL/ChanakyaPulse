'use client'

import { useState } from 'react'
import { portfolioAPI, stockAPI } from '@/lib/api'

interface TradeModalProps {
  isOpen: boolean
  onClose: () => void
  symbol?: string
  type: 'buy' | 'sell'
  currentPrice?: number
}

export default function TradeModal({ isOpen, onClose, symbol, type, currentPrice }: TradeModalProps) {
  const [tradeSymbol, setTradeSymbol] = useState(symbol || '')
  const [shares, setShares] = useState('')
  const [price, setPrice] = useState(currentPrice?.toString() || '')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [stockInfo, setStockInfo] = useState<any>(null)

  const handleSymbolChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const newSymbol = e.target.value.toUpperCase()
    setTradeSymbol(newSymbol)
    
    if (newSymbol.length >= 2) {
      try {
        const data = await stockAPI.getStock(newSymbol)
        setStockInfo(data)
        setPrice(data.price.toString())
      } catch (err) {
        setStockInfo(null)
        setPrice('')
      }
    }
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)

    try {
      await portfolioAPI.addTransaction({
        symbol: tradeSymbol,
        transaction_type: type,
        shares: parseInt(shares),
        price: parseFloat(price)
      })
      
      // Reset form and close
      setTradeSymbol('')
      setShares('')
      setPrice('')
      setStockInfo(null)
      onClose()
      
      // Refresh the page to show updated portfolio
      window.location.reload()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Transaction failed')
    } finally {
      setLoading(false)
    }
  }

  if (!isOpen) return null

  const totalCost = parseFloat(price) * parseInt(shares || '0')

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center p-4 z-50">
      <div className="bg-white rounded-lg shadow-xl max-w-md w-full">
        <div className="p-6">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-xl font-semibold capitalize">{type} Stocks</h2>
            <button onClick={onClose} className="text-gray-500 hover:text-gray-700">
              ×
            </button>
          </div>

          {error && (
            <div className="bg-red-50 border border-red-200 text-red-600 px-4 py-3 rounded mb-4">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Stock Symbol
              </label>
              <input
                type="text"
                value={tradeSymbol}
                onChange={handleSymbolChange}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                placeholder="e.g., AAPL"
                required
                disabled={!!symbol} // Disable if symbol is provided
              />
              {stockInfo && (
                <div className="mt-1 text-sm text-gray-600">
                  {stockInfo.name} - ₹{stockInfo.price}
                </div>
              )}
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Shares
              </label>
              <input
                type="number"
                value={shares}
                onChange={(e) => setShares(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                placeholder="Number of shares"
                min="1"
                required
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Price per Share (₹)
              </label>
              <input
                type="number"
                value={price}
                onChange={(e) => setPrice(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                placeholder="Price per share"
                step="0.01"
                min="0.01"
                required
              />
            </div>

            {shares && price && (
              <div className="p-3 bg-gray-50 rounded">
                <div className="flex justify-between text-sm">
                  <span>Total {type === 'buy' ? 'Cost' : 'Proceeds'}:</span>
                  <span className="font-semibold">₹{totalCost.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</span>
                </div>
              </div>
            )}

            <div className="flex space-x-3 pt-4">
              <button
                type="button"
                onClick={onClose}
                className="flex-1 px-4 py-2 border border-gray-300 text-gray-700 rounded-md hover:bg-gray-50"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={loading}
                className={`flex-1 px-4 py-2 text-white rounded-md ${
  type === 'buy'
    ? 'bg-green-600 hover:bg-green-700'
    : 'bg-red-600 hover:bg-red-700'
} disabled:opacity-50`}
              >
                {loading ? 'Processing...' : `Confirm ${type === 'buy' ? 'Buy' : 'Sell'}`}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  )
}