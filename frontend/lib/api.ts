import axios, {
  AxiosError,
  AxiosResponse,
  AxiosHeaders,
  AxiosRequestHeaders,
} from 'axios'
import { authService } from './auth'

/**
 * The FastAPI application listens on port 8000 and mounts its routes under
 * /api/v1. Override this in deployment with NEXT_PUBLIC_API_URL.
 */
const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000/api/v1'

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 120000,
})

export interface ApiError {
  status: number
  message: string
  details?: unknown
}

api.interceptors.request.use((config) => {
  const token = authService.getToken()
  if (token) {
    const headers = new AxiosHeaders(config.headers as AxiosRequestHeaders)
    headers.set('Authorization', `Bearer ${token}`)
    config.headers = headers
  }
  return config
})

api.interceptors.response.use(
  (response: AxiosResponse) => response,
  (error: AxiosError) => {
    const status = error.response?.status ?? 500
    const responseData = error.response?.data as
      | { detail?: string }
      | undefined
    const message =
      responseData?.detail || error.message || 'Unknown API error'

    if (status === 401) {
      authService.removeToken()
      if (typeof window !== 'undefined' && window.location.pathname !== '/login') {
        window.location.href = '/login'
      }
    } else {
      console.error('API Error:', message)
    }

    const apiError: ApiError = {
      status,
      message,
      details: error.response?.data,
    }
    return Promise.reject(apiError)
  }
)

export interface StockData {
  symbol: string
  name: string
  price: number
  change: number
  change_percent: number
  volume?: number
  last_updated: string
  currency?: string
}

export interface StockHistoryPoint {
  date: string
  open: number
  high: number
  low: number
  close: number
  volume: number
}

export interface StockSearchResult {
  symbol: string
  name: string
  exchange?: string
}

export interface BatchStockData {
  [symbol: string]: StockData
}

export interface Transaction {
  id: number
  symbol: string
  transaction_type: 'buy' | 'sell'
  shares: number
  price: number
  date: string
}

type BackendStock = {
  symbol: string
  name?: string
  current_price?: number | null
  price?: number | null
  change?: number | null
  change_percent?: number | null
  volume?: number | null
  timestamp?: string
  last_updated?: string
  currency?: string
}

function normalizeStock(stock: BackendStock): StockData {
  return {
    symbol: stock.symbol,
    name: stock.name || stock.symbol,
    price: Number(stock.current_price ?? stock.price ?? 0),
    change: Number(stock.change ?? 0),
    change_percent: Number(stock.change_percent ?? 0),
    volume: stock.volume ?? undefined,
    last_updated: stock.timestamp ?? stock.last_updated ?? new Date().toISOString(),
    currency: stock.currency ?? 'USD',
  }
}

type BackendTransaction = Omit<Transaction, 'date'> & {
  date?: string
  transaction_date?: string
}

function normalizeTransaction(transaction: BackendTransaction): Transaction {
  return {
    id: transaction.id,
    symbol: transaction.symbol,
    transaction_type: transaction.transaction_type,
    shares: transaction.shares,
    price: Number(transaction.price),
    date: transaction.date ?? transaction.transaction_date ?? '',
  }
}

/* Authentication API */
export const authAPI = {
  login: async (email: string, password: string) => {
    const formData = new URLSearchParams()
    formData.append('username', email)
    formData.append('password', password)

    const response = await api.post('/auth/login', formData, {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    })
    return response.data
  },

  register: async (userData: {
    email: string
    password: string
    full_name?: string
  }) => {
    const response = await api.post('/auth/register', userData)
    return response.data
  },

  getCurrentUser: async () => {
    const response = await api.get('/auth/me')
    return response.data
  },
}

/* Stock API — normalize FastAPI response envelopes for frontend components. */
export const stockAPI = {
  getStock: async (symbol: string): Promise<StockData> => {
    const response = await api.get<BackendStock>(`/stocks/${encodeURIComponent(symbol)}`)
    return normalizeStock(response.data)
  },

  getStockDetail: async (symbol: string): Promise<StockData> => {
    return stockAPI.getStock(symbol)
  },

  getStockHistory: async (
    symbol: string,
    period = '1mo'
  ): Promise<StockHistoryPoint[]> => {
    const response = await api.get<{ data?: StockHistoryPoint[] }>(
      `/stocks/${encodeURIComponent(symbol)}/history`,
      { params: { period } }
    )
    return response.data.data ?? []
  },

  searchStocks: async (query: string): Promise<StockSearchResult[]> => {
    const response = await api.get<{ results?: StockSearchResult[] }>(
      `/stocks/search/${encodeURIComponent(query)}`
    )
    return response.data.results ?? []
  },

  getMultipleStocks: async (symbols: string[]): Promise<BatchStockData> => {
    if (symbols.length === 0) return {}

    const response = await api.get<{ stocks?: BackendStock[] }>(
      `/stocks/batch/${symbols.map(encodeURIComponent).join(',')}`
    )

    return (response.data.stocks ?? []).reduce<BatchStockData>((result, stock) => {
      result[stock.symbol] = normalizeStock(stock)
      return result
    }, {})
  },
}

/* Portfolio API */
export const portfolioAPI = {
  getPortfolio: async () => {
    const response = await api.get('/portfolio/')
    return response.data
  },

  addTransaction: async (transactionData: {
    symbol: string
    transaction_type: 'buy' | 'sell'
    shares: number
    price: number
  }) => {
    const response = await api.post('/portfolio/transactions', transactionData)
    return response.data
  },

  getTransactions: async (limit = 50): Promise<Transaction[]> => {
    const response = await api.get<BackendTransaction[]>(
      '/portfolio/transactions',
      { params: { limit } }
    )
    return response.data.map(normalizeTransaction)
  },

  removeHolding: async (symbol: string) => {
    const response = await api.delete(`/portfolio/${encodeURIComponent(symbol)}`)
    return response.data
  },
}

/* Health API */
export const healthAPI = {
  check: async (): Promise<{ status: string }> => {
    const response = await api.get<{ status: string }>('/health')
    return response.data
  },
}

export const healthCheck = healthAPI.check


/* Explainable ML research API */
export const researchAPI = {
  analyzeStock: async (symbol: string, portfolioSymbols: string[] = []) => {
    const response = await api.post(`/ml/agents/research/${encodeURIComponent(symbol)}`, {
      portfolio_symbols: portfolioSymbols,
    })
    return response.data
  },
}
