'use client'

import { useEffect, useState } from 'react'
import StockCard from '@/components/StockCard'
import StockSearch from '@/components/StockSearch'

const STORAGE_KEY = 'chanakya-watchlist'

export default function Watchlist() {
  const [symbols, setSymbols] = useState<string[]>([])

  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]')
      if (Array.isArray(saved)) {
        setSymbols(saved.filter((s): s is string => typeof s === 'string'))
      }
    } catch {
      // Unreadable storage: start with an empty list.
    }
  }, [])

  const save = (next: string[]) => {
    setSymbols(next)
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
    } catch {
      // Storage unavailable: keep the list for this visit only.
    }
  }

  return (
    <div className="space-y-4">
      <StockSearch
        onStockSelect={(symbol) => {
          if (!symbols.includes(symbol)) save([...symbols, symbol])
        }}
      />
      {symbols.length === 0 ? (
        <p className="text-gray-500">Your watchlist is empty. Search for a stock to add it.</p>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {symbols.map((symbol) => (
            <StockCard
              key={symbol}
              symbol={symbol}
              onRemove={() => save(symbols.filter((s) => s !== symbol))}
            />
          ))}
        </div>
      )}
    </div>
  )
}
