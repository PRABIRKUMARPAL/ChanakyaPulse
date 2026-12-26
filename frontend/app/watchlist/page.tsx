'use client'

import Watchlist from '@/components/Watchlist'

export default function WatchlistPage() {
  return (
    <div className="bg-white p-6 rounded-lg shadow">
      <h2 className="text-xl font-bold mb-4">📋 My Watchlist</h2>
      <Watchlist />
    </div>
  )
}
