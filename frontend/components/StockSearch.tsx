'use client'

import { useState, useEffect } from 'react'
import { stockAPI } from '@/lib/api'

interface StockResult {
  symbol: string
  name: string
  exchange?: string
}

interface StockSearchResponse {
  results?: StockResult[]
}

// Type guard to validate the search API response
function isValidStockSearchResponse(data: unknown): data is StockSearchResponse {
  return (
    typeof data === 'object' &&
    data !== null &&
    (!('results' in data) || 
     (Array.isArray((data as any).results) && 
      (data as any).results.every((item: unknown) => 
        typeof item === 'object' &&
        item !== null &&
        'symbol' in item &&
        'name' in item
      ))
    )
  )
}

export default function StockSearch({ onStockSelect }: { onStockSelect: (symbol: string) => void }) {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<StockResult[]>([])
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    const searchStocks = async () => {
      if (query.length < 2) {
        setResults([])
        return
      }

      setLoading(true)
      try {
        const data = await stockAPI.searchStocks(query)
        
        // Validate the API response using the type guard
        if (isValidStockSearchResponse(data)) {
          setResults(data.results || [])
        } else {
          console.error('Invalid search response format:', data)
          setResults([])
        }
      } catch (error) {
        console.error('Search error:', error)
        setResults([])
      } finally {
        setLoading(false)
      }
    }

    const timeoutId = setTimeout(searchStocks, 300)
    return () => clearTimeout(timeoutId)
  }, [query])

  return (
    <div className="relative">
      <input
        type="text"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="Search stocks (e.g., AAPL, TSLA)..."
        className="w-full p-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
      />
      
      {(results.length > 0 || loading) && (
        <div className="absolute z-10 w-full mt-1 bg-white border border-gray-300 rounded-lg shadow-lg max-h-60 overflow-y-auto">
          {loading ? (
            <div className="p-3 text-gray-500">Searching...</div>
          ) : (
            results.map((stock) => (
              <button
                key={stock.symbol}
                onClick={() => {
                  onStockSelect(stock.symbol)
                  setQuery('')
                  setResults([])
                }}
                className="w-full p-3 text-left hover:bg-gray-100 border-b last:border-b-0"
              >
                <div className="font-semibold">{stock.symbol}</div>
                <div className="text-sm text-gray-600">{stock.name}</div>
                {stock.exchange && (
                  <div className="text-xs text-gray-500">{stock.exchange}</div>
                )}
              </button>
            ))
          )}
        </div>
      )}
    </div>
  )
}