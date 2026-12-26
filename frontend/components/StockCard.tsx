import { useState, useEffect } from 'react'
import { stockAPI } from '@/lib/api'

interface StockCardProps {
  symbol: string
  onRemove?: () => void
}

interface StockData {
  symbol: string
  name: string
  price: number
  change: number
  change_percent: number
  volume?: number
  last_updated: string
  currency?: string
}

// Type guard to validate the API response
function isValidStockData(data: unknown): data is StockData {
  return (
    typeof data === 'object' &&
    data !== null &&
    'symbol' in data &&
    'name' in data &&
    'price' in data &&
    'change' in data &&
    'change_percent' in data &&
    'last_updated' in data
  )
}

export default function StockCard({ symbol, onRemove }: StockCardProps) {
  const [stockData, setStockData] = useState<StockData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const fetchStockData = async () => {
      try {
        setLoading(true)
        const data = await stockAPI.getStock(symbol)
        
        // Validate the API response using the type guard
        if (isValidStockData(data)) {
          setStockData(data)
          setError(null)
        } else {
          throw new Error('Invalid stock data format received from API')
        }
      } catch (err) {
        setError('Failed to fetch stock data')
        console.error('Error fetching stock:', err)
      } finally {
        setLoading(false)
      }
    }

    fetchStockData()
    // Refresh data every 30 seconds
    const interval = setInterval(fetchStockData, 30000)
    return () => clearInterval(interval)
  }, [symbol])

  if (loading) {
    return (
      <div className="bg-white p-4 rounded-lg shadow-md border animate-pulse">
        <div className="flex justify-between items-start mb-2">
          <div>
            <div className="h-4 bg-gray-300 rounded w-16 mb-2"></div>
            <div className="h-3 bg-gray-200 rounded w-24"></div>
          </div>
          <div className="h-6 bg-gray-300 rounded w-12"></div>
        </div>
        <div className="h-6 bg-gray-300 rounded w-20"></div>
      </div>
    )
  }

  if (error || !stockData) {
    return (
      <div className="bg-white p-4 rounded-lg shadow-md border border-red-200">
        <div className="flex justify-between items-center">
          <span className="font-semibold text-red-600">{symbol}</span>
          {onRemove && (
            <button
              onClick={onRemove}
              className="text-red-500 hover:text-red-700"
            >
              ×
            </button>
          )}
        </div>
        <p className="text-red-500 text-sm mt-1">{error || 'Stock not found'}</p>
      </div>
    )
  }

  const isPositive = stockData.change >= 0

  return (
    <div className="bg-white p-4 rounded-lg shadow-md border hover:shadow-lg transition-shadow">
      <div className="flex justify-between items-start mb-2">
        <div>
          <h3 className="font-bold text-lg">{stockData.symbol}</h3>
          <p className="text-gray-600 text-sm truncate max-w-[150px]">
            {stockData.name}
          </p>
        </div>
        <div className="flex items-center space-x-2">
          <span className={`px-2 py-1 rounded text-xs font-medium ${
            isPositive ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'
          }`}>
            {isPositive ? '↑' : '↓'} {Math.abs(stockData.change_percent).toFixed(2)}%
          </span>
          {onRemove && (
            <button
              onClick={onRemove}
              className="text-gray-400 hover:text-red-500 transition-colors"
              title="Remove from watchlist"
            >
              ×
            </button>
          )}
        </div>
      </div>
      
      <div className="flex justify-between items-center">
        <span className="text-2xl font-bold">{new Intl.NumberFormat('en-IN', { style: 'currency', currency: stockData.currency || 'USD', maximumFractionDigits: 2 }).format(stockData.price)}</span>
        <span className={`text-sm font-medium ${isPositive ? 'text-green-600' : 'text-red-600'}`}>
          {isPositive ? '+' : ''}{stockData.change.toFixed(2)}
        </span>
      </div>
      
      <div className="mt-2 text-xs text-gray-500">
        Updated: {new Date(stockData.last_updated).toLocaleTimeString()}
      </div>
    </div>
  )
}