
'use client'

import { useEffect, useState } from 'react'
import PortfolioSummary from '@/components/PortfolioSummary'
import TradeModal from '@/components/TradeModal'
import { useAuth } from '@/hooks/useAuth'
import { portfolioAPI, Transaction } from '@/lib/api'

export default function PortfolioPage() {
  const [isTradeModalOpen, setIsTradeModalOpen] = useState(false)
  const [tradeType, setTradeType] = useState<'buy' | 'sell'>('buy')
  const [selectedSymbol, setSelectedSymbol] = useState('')
  const [transactions, setTransactions] = useState<Transaction[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const { isAuthenticated } = useAuth()

  const fetchTransactions = async () => {
    try {
      setLoading(true)
      setError('')
      const data = await portfolioAPI.getTransactions(50)
      setTransactions(data)
    } catch (err) {
      console.error('Failed to fetch transactions:', err)
      setError('Unable to load transaction history.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (isAuthenticated) {
      fetchTransactions()
    }
  }, [isAuthenticated])

  if (!isAuthenticated) {
    return (
      <div className="max-w-7xl mx-auto py-6 sm:px-6 lg:px-8">
       <div className="px-4 py-12 sm:px-0 text-center">
          <h2 className="text-2xl font-bold text-gray-900 mb-4">
            Authentication Required
          </h2>
          <p className="text-gray-600">
            Please log in to view your portfolio.
          </p>
        </div>
      </div>
    )
  }

  const handleOpenTradeModal = (
    type: 'buy' | 'sell',
    symbol: string = ''
  ) => {
    setTradeType(type)
    setSelectedSymbol(symbol)
    setIsTradeModalOpen(true)
  }

  return (
    <div className="max-w-7xl mx-auto py-6 sm:px-6 lg:px-8">
      <div className="px-4 py-6 sm:px-0">

        {/* Header */}
        <div className="mb-6 flex justify-between items-center">
          <h1 className="text-2xl font-bold text-gray-900">
            My Portfolio
          </h1>

          <div className="space-x-3">
            <button
              onClick={() => handleOpenTradeModal('sell')}
              className="bg-red-600 text-white px-4 py-2 rounded-md hover:bg-red-700"
            >
              Sell Stocks
            </button>

            <button
              onClick={() => handleOpenTradeModal('buy')}
              className="bg-green-600 text-white px-4 py-2 rounded-md hover:bg-green-700"
            >
              Buy Stocks
            </button>
          </div>
        </div>

        {/* Portfolio Summary */}
        <PortfolioSummary />

        {/* Transaction History */}
        <div className="mt-8 bg-white shadow rounded-lg overflow-hidden">
          <div className="px-6 py-5 border-b border-gray-200 flex justify-between items-center">
            <h2 className="text-xl font-bold text-gray-900">
              Transaction History
            </h2>

            <button
              onClick={fetchTransactions}
              className="text-sm text-blue-600 hover:text-blue-800"
            >
              Refresh
            </button>
          </div>

          {loading ? (
            <div className="p-6 text-center text-gray-500">
              Loading transactions...
            </div>
          ) : error ? (
            <div className="p-6 text-center text-red-600">
              {error}
            </div>
          ) : transactions.length === 0 ? (
            <div className="p-6 text-center text-gray-500">
              No transactions found.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-gray-200">
                <thead className="bg-gray-50">
                  <tr>
                    {[
                      'Stock',
                      'Type',
                      'Shares',
                      'Price',
                      'Total Amount',
                      'Date',
                    ].map((heading) => (
                      <th
                        key={heading}
                        className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider"
                      >
                        {heading}
                      </th>
                    ))}
                  </tr>
                </thead>

                <tbody className="bg-white divide-y divide-gray-200">
                  {transactions.map((transaction) => (
                    <tr key={transaction.id}>
                      <td className="px-6 py-4 whitespace-nowrap font-medium text-gray-900">
                        {transaction.symbol}
                      </td>

                      <td className="px-6 py-4 whitespace-nowrap">
                        <span
                          className={`px-2 py-1 text-xs font-semibold rounded-full ${
                            transaction.transaction_type === 'buy'
                              ? 'bg-green-100 text-green-800'
                              : 'bg-red-100 text-red-800'
                          }`}
                        >
                          {transaction.transaction_type.toUpperCase()}
                        </span>
                      </td>

                      <td className="px-6 py-4 whitespace-nowrap text-gray-700">
                        {transaction.shares}
                      </td>

                      <td className="px-6 py-4 whitespace-nowrap text-gray-700">
                        ₹{Number(transaction.price).toLocaleString('en-IN', {
                          minimumFractionDigits: 2,
                        })}
                      </td>

                      <td className="px-6 py-4 whitespace-nowrap text-gray-700">
                        ₹{(transaction.shares * transaction.price).toLocaleString('en-IN', {
                          minimumFractionDigits: 2,
                        })}
                      </td>

                      <td className="px-6 py-4 whitespace-nowrap text-gray-500 text-sm">
                        {new Date(transaction.transaction_date).toLocaleString('en-IN')}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Trade Modal */}
        <TradeModal
          isOpen={isTradeModalOpen}
          onClose={() => {
            setIsTradeModalOpen(false)
            fetchTransactions()
          }}
          type={tradeType}
          symbol={selectedSymbol}
        />

      </div>
    </div>
  )
}
