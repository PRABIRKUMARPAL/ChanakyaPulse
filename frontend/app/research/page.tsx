'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'

export default function ResearchHomePage() {
  const [symbol, setSymbol] = useState('RELIANCE.NS')
  const router = useRouter()

  function openResearch(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const normalized = symbol.trim().toUpperCase()
    if (!normalized) return
    router.push(`/research/${encodeURIComponent(normalized)}`)
  }

  return (
    <section className="mx-auto max-w-3xl space-y-6">
      <div>
        <p className="text-sm font-semibold text-blue-600">CHANAKYAPULSE INTELLIGENCE</p>
        <h1 className="mt-2 text-3xl font-bold text-gray-900">Stock Research</h1>
        <p className="mt-2 text-gray-600">Run an explainable analysis using market regime, price trend, technical evidence, news sentiment and risk metrics.</p>
      </div>
      <form onSubmit={openResearch} className="rounded-xl border bg-white p-6 shadow-sm">
        <label htmlFor="research-symbol" className="block text-sm font-medium text-gray-700">Stock symbol</label>
        <div className="mt-2 flex flex-col gap-3 sm:flex-row">
          <input id="research-symbol" value={symbol} onChange={event => setSymbol(event.target.value)} placeholder="e.g. RELIANCE.NS or AAPL" className="min-w-0 flex-1 rounded-lg border border-gray-300 px-3 py-2.5 text-gray-900 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100" required />
          <button type="submit" className="rounded-lg bg-blue-600 px-5 py-2.5 font-semibold text-white transition-colors hover:bg-blue-700">Run research</button>
        </div>
        <p className="mt-3 text-xs text-gray-500">Examples: RELIANCE.NS, TCS.NS, INFY.NS, AAPL.</p>
      </form>
      <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">Research scores are analytical indicators, not guaranteed predictions or personalized investment advice.</div>
    </section>
  )
}
