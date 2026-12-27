'use client'

import { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { useParams } from 'next/navigation'
import { researchAPI } from '@/lib/api'

type ResearchResult = {
  symbol: string
  as_of: string
  market_data: { source: string; observations: number; last_close: number }
  market_regime: { benchmark: string; label: string; benchmark_return_60d: number }
  direction: { label: string; method: string }
  technical_evidence: Record<string, number>
  news_sentiment: { sentiment: string; confidence: number; headline_count: number; available: boolean; headlines?: string[] }
  portfolio_risk: { symbols_analyzed: string[]; annualized_volatility: number | null; historical_var_95: number | null; method?: string }
  research_score: { score: number; scale: string; confidence: string; components: { factor: string; score: number; weight: number }[] }
  limitations: string[]
  agentic_analysis?: { orchestrator: string; agent_count: number; completed_count: number; unavailable_count: number; agents: { agent: string; status: string; conclusion: string; evidence: string[]; confidence: string }[]; disclaimer: string }
}

const pct = (value?: number | null) => value == null ? 'Unavailable' : `${(value * 100).toFixed(2)}%`
const money = (value?: number | null) => value == null ? 'Unavailable' : new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 }).format(value)

export default function StockResearchPage() {
  const params = useParams<{ symbol: string }>()
  const symbol = decodeURIComponent(params.symbol || '').toUpperCase()
  const [result, setResult] = useState<ResearchResult | null>(null)
  const [portfolioSymbols, setPortfolioSymbols] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const runAnalysis = useCallback(async () => {
    if (!symbol) return
    setLoading(true)
    setError('')
    try {
      const symbols = portfolioSymbols.split(',').map(item => item.trim().toUpperCase()).filter(Boolean)
      const data = await researchAPI.analyzeStock(symbol, symbols)
      setResult(data as ResearchResult)
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Research analysis failed.'
      setError(message)
      setResult(null)
    } finally {
      setLoading(false)
    }
  }, [symbol, portfolioSymbols])

  useEffect(() => { void runAnalysis() }, [runAnalysis])

  return (
    <section className="space-y-6">
      <div>
        <Link href="/market-overview" className="text-sm font-medium text-blue-600 hover:underline">← Back to Market Overview</Link>
        <h1 className="mt-2 text-3xl font-bold text-gray-900">ML Research: {symbol}</h1>
        <p className="mt-1 text-sm text-gray-600">Explainable technical, market-regime, news and risk analysis.</p>
      </div>

      <div className="flex flex-col gap-3 rounded-xl border bg-white p-4 sm:flex-row">
        <label className="flex-1 text-sm font-medium text-gray-700">
          Optional portfolio symbols (comma-separated)
          <input value={portfolioSymbols} onChange={event => setPortfolioSymbols(event.target.value)} placeholder="e.g. TCS.NS, INFY.NS" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" />
        </label>
        <button onClick={() => void runAnalysis()} disabled={loading} className="self-end rounded-lg bg-blue-600 px-5 py-2.5 font-semibold text-white hover:bg-blue-700 disabled:opacity-60">
          {loading ? 'Analysing…' : 'Run research'}
        </button>
      </div>

      {loading && <div className="rounded-lg border bg-white p-6 text-gray-600">Fetching and validating market data, then running analysis…</div>}
      {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800">{error}. Check that the ML service is running and market data is available.</div>}

      {result && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <article className="rounded-xl border bg-white p-5">
              <p className="text-sm text-gray-500">Research score</p>
              <p className="mt-2 text-3xl font-bold text-blue-700">{result.research_score.score}/100</p>
              <p className="mt-1 text-xs text-gray-500">{result.research_score.confidence} confidence · not a probability</p>
            </article>
            <article className="rounded-xl border bg-white p-5">
              <p className="text-sm text-gray-500">Stock direction</p>
              <p className="mt-2 text-2xl font-bold capitalize text-gray-900">{result.direction.label}</p>
              <p className="mt-1 text-xs text-gray-500">EMA trend + 20-day momentum</p>
            </article>
            <article className="rounded-xl border bg-white p-5">
              <p className="text-sm text-gray-500">Market regime</p>
              <p className="mt-2 text-2xl font-bold capitalize text-gray-900">{result.market_regime.label}</p>
              <p className="mt-1 text-xs text-gray-500">Benchmark: {result.market_regime.benchmark}</p>
            </article>
            <article className="rounded-xl border bg-white p-5">
              <p className="text-sm text-gray-500">News sentiment</p>
              <p className="mt-2 text-2xl font-bold capitalize text-gray-900">{result.news_sentiment.sentiment}</p>
              <p className="mt-1 text-xs text-gray-500">{result.news_sentiment.headline_count} headlines · {result.news_sentiment.available ? 'model analysed' : 'not available'}</p>
            </article>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <section className="rounded-xl border bg-white p-5">
              <h2 className="text-lg font-semibold text-gray-900">Evidence behind the score</h2>
              <p className="mt-1 text-xs text-gray-500">{result.research_score.scale}</p>
              <div className="mt-4 space-y-4">
                {result.research_score.components.map(item => (
                  <div key={item.factor}>
                    <div className="mb-1 flex justify-between text-sm"><span className="capitalize text-gray-700">{item.factor.replaceAll('_', ' ')}</span><strong>{item.score}/100 · {(item.weight * 100).toFixed(0)}%</strong></div>
                    <div className="h-2 overflow-hidden rounded-full bg-gray-100"><div className="h-full rounded-full bg-blue-600" style={{ width: `${item.score}%` }} /></div>
                  </div>
                ))}
              </div>
            </section>
            <section className="rounded-xl border bg-white p-5">
              <h2 className="text-lg font-semibold text-gray-900">Market data & risk</h2>
              <dl className="mt-4 grid grid-cols-2 gap-4 text-sm">
                <div><dt className="text-gray-500">Last close</dt><dd className="mt-1 font-semibold">{money(result.market_data.last_close)}</dd></div>
                <div><dt className="text-gray-500">Data source</dt><dd className="mt-1 font-semibold">{result.market_data.source}</dd></div>
                <div><dt className="text-gray-500">20-day return</dt><dd className="mt-1 font-semibold">{pct(result.technical_evidence.return_20d)}</dd></div>
                <div><dt className="text-gray-500">RSI (14)</dt><dd className="mt-1 font-semibold">{result.technical_evidence.rsi14?.toFixed(1) ?? 'Unavailable'}</dd></div>
                <div><dt className="text-gray-500">Annualized volatility</dt><dd className="mt-1 font-semibold">{pct(result.portfolio_risk.annualized_volatility)}</dd></div>
                <div><dt className="text-gray-500">Historical daily VaR 95%</dt><dd className="mt-1 font-semibold">{pct(result.portfolio_risk.historical_var_95)}</dd></div>
              </dl>
              <p className="mt-4 text-xs text-gray-500">Risk symbols: {result.portfolio_risk.symbols_analyzed.join(', ') || 'None'}</p>
            </section>
          </div>

          <section className="rounded-xl border bg-white p-5">
            <h2 className="text-lg font-semibold text-gray-900">News evidence</h2>
            {result.news_sentiment.headlines?.length ? <ul className="mt-3 list-disc space-y-2 pl-5 text-sm text-gray-700">{result.news_sentiment.headlines.map((headline, index) => <li key={index}>{headline}</li>)}</ul> : <p className="mt-2 text-sm text-gray-500">No usable headlines were returned by the configured provider.</p>}
          </section>


          {result.agentic_analysis && (
            <section className="rounded-xl border bg-white p-5">
              <h2 className="text-lg font-semibold text-gray-900">Agentic Intelligence Council</h2>
              <p className="mt-1 text-sm text-gray-500">{result.agentic_analysis.orchestrator} · {result.agentic_analysis.agent_count} agents · {result.agentic_analysis.completed_count} completed · {result.agentic_analysis.unavailable_count} unavailable</p>
              <div className="mt-4 grid gap-3 md:grid-cols-2">
                {result.agentic_analysis.agents.map(agent => (
                  <article key={agent.agent} className="rounded-lg border p-4">
                    <div className="flex items-start justify-between gap-2">
                      <h3 className="font-semibold text-gray-900">{agent.agent}</h3>
                      <span className="rounded-full bg-gray-100 px-2 py-1 text-xs text-gray-700">{agent.status}</span>
                    </div>
                    <p className="mt-2 text-sm text-gray-800">{agent.conclusion}</p>
                    <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-gray-600">{agent.evidence.map((item, index) => <li key={index}>{item}</li>)}</ul>
                    <p className="mt-2 text-xs text-gray-400">Confidence: {agent.confidence}</p>
                  </article>
                ))}
              </div>
              <p className="mt-4 text-xs text-gray-500">{result.agentic_analysis.disclaimer}</p>
            </section>
          )}

          <section className="rounded-xl border border-amber-200 bg-amber-50 p-5">
            <h2 className="font-semibold text-amber-900">Uncertainty and limitations</h2>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-amber-900">{result.limitations.map(item => <li key={item}>{item}</li>)}</ul>
            <p className="mt-3 text-xs text-amber-800">Analysis timestamp: {new Date(result.as_of).toLocaleString()}</p>
          </section>
        </>
      )}
    </section>
  )
}
