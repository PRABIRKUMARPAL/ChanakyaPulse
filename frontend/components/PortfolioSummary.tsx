
'use client'

import { useState, useEffect } from 'react'
import { portfolioAPI } from '@/lib/api'

type FinancialValue = number | string | null

interface PortfolioHolding {
  symbol: string
  shares: number
  avg_price: FinancialValue
  current_value: FinancialValue
  gain_loss: FinancialValue
  gain_loss_percent: FinancialValue
}

interface PortfolioSummaryData {
  total_invested: FinancialValue
  current_value: FinancialValue
  total_gain_loss: FinancialValue
  total_gain_loss_percent: FinancialValue
  holdings: PortfolioHolding[]
}

function toNumber(value: FinancialValue): number | null {
  if (value === null || value === undefined) return null

  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : null
}

function normalizePortfolio(data: any): PortfolioSummaryData {
  return {
    total_invested: toNumber(data.total_invested) ?? 0,
    current_value: toNumber(data.current_value) ?? 0,
    total_gain_loss: toNumber(data.total_gain_loss) ?? 0,
    total_gain_loss_percent: toNumber(data.total_gain_loss_percent) ?? 0,
    holdings: (data.holdings ?? []).map((holding: any) => ({
      ...holding,
      avg_price: toNumber(holding.avg_price),
      current_value: toNumber(holding.current_value),
      gain_loss: toNumber(holding.gain_loss),
      gain_loss_percent: toNumber(holding.gain_loss_percent),
    })),
  }
}

function formatMoney(value: FinancialValue): string {
  const number = toNumber(value)
  if (number === null) return '—'

  return number.toLocaleString('en-IN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })
}

export default function PortfolioSummary() {
  const [portfolio, setPortfolio] = useState<PortfolioSummaryData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true

    const fetchPortfolio = async () => {
      try {
        const data = await portfolioAPI.getPortfolio()
        console.log('PORTFOLIO API RESPONSE:', data)

        if (active) {
          setPortfolio(normalizePortfolio(data))
          setError(null)
        }
      } catch (err) {
        if (active) {
          setError('Failed to load portfolio')
          console.error('Portfolio error:', err)
        }
      } finally {
        if (active) setLoading(false)
      }
    }

    fetchPortfolio()

    const onPortfolioUpdated = () => { void fetchPortfolio() }
    window.addEventListener('chanakya:portfolio-updated', onPortfolioUpdated)
    const interval = setInterval(fetchPortfolio, 30000)

    return () => {
      active = false
      clearInterval(interval)
      window.removeEventListener('chanakya:portfolio-updated', onPortfolioUpdated)
    }
  }, [])

  if (loading) {
    return (
      <div className="bg-white rounded-lg shadow p-6">
        <h2 className="text-xl font-semibold mb-4">Portfolio Summary</h2>
        <div className="animate-pulse space-y-4">
          <div className="h-8 bg-gray-300 rounded w-1/2"></div>
          <div className="h-6 bg-gray-200 rounded w-1/3"></div>
        </div>
      </div>
    )
  }

  if (error || !portfolio) {
    return (
      <div className="bg-white rounded-lg shadow p-6">
        <h2 className="text-xl font-semibold mb-4">Portfolio Summary</h2>
        <div className="text-red-500">
          {error || 'No portfolio data'}
        </div>
      </div>
    )
  }

const totalGainLoss = toNumber(portfolio.total_gain_loss) ?? 0
const isPositive = totalGainLoss >= 0
  return (
    <div className="bg-white rounded-lg shadow p-6">
      <h2 className="text-xl font-semibold mb-4">Portfolio Summary</h2>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
        <div className="text-center p-4 bg-gray-50 rounded">
          <div className="text-2xl font-bold text-gray-900">
            ₹{formatMoney(portfolio.current_value)}
          </div>
          <div className="text-sm text-gray-600">Current Value</div>
        </div>

        <div className="text-center p-4 bg-gray-50 rounded">
          <div className="text-2xl font-bold text-gray-900">
            ₹{formatMoney(portfolio.total_invested)}
          </div>
          <div className="text-sm text-gray-600">Total Invested</div>
        </div>

        <div className="text-center p-4 bg-gray-50 rounded">
          <div className={`text-2xl font-bold ${isPositive ? 'text-green-600' : 'text-red-600'}`}>
            {isPositive ? '+' : ''}₹{formatMoney(portfolio.total_gain_loss)}
          </div>
          <div className="text-sm text-gray-600">Total P&amp;L</div>
        </div>

        <div className="text-center p-4 bg-gray-50 rounded">
          <div className={`text-2xl font-bold ${isPositive ? 'text-green-600' : 'text-red-600'}`}>
            {isPositive ? '+' : ''}{formatMoney(portfolio.total_gain_loss_percent)}%
          </div>
          <div className="text-sm text-gray-600">Return %</div>
        </div>
      </div>

      <div>
        <h3 className="text-lg font-semibold mb-3">Your Holdings</h3>

        {portfolio.holdings.length === 0 ? (
          <div className="text-center py-8 text-gray-500">
            <p>No holdings yet</p>
            <p className="text-sm">Start by buying some stocks!</p>
          </div>
        ) : (
          <div className="space-y-3">
            {portfolio.holdings.map((holding) => {
              const gainLoss = toNumber(holding.gain_loss)
              const positive = gainLoss !== null && gainLoss >= 0

              return (
                <div
                  key={holding.symbol}
                  className="flex justify-between items-center p-3 border rounded"
                >
                  <div>
                    <div className="font-semibold">{holding.symbol}</div>
                    <div className="text-sm text-gray-600">
                      {holding.shares} shares @ ₹{formatMoney(holding.avg_price)}
                    </div>
                  </div>

                  <div className="text-right">
                    <div className="font-semibold">
                      ₹{formatMoney(holding.current_value)}
                    </div>
                    <div className={`text-sm ${positive ? 'text-green-600' : 'text-red-600'}`}>
                      {gainLoss !== null && gainLoss >= 0 ? '+' : ''}
                      ₹{formatMoney(holding.gain_loss)} (
                      {formatMoney(holding.gain_loss_percent)}%)
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}
