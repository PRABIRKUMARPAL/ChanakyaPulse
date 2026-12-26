/* lib/api.ts */
import axios, {
  AxiosError,
  AxiosResponse,
  AxiosHeaders,
  AxiosRequestHeaders,
} from 'axios'
import { authService } from './auth'

/* ---------------- Base Config ---------------- */

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000/api/v1'

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
 
})

/* ---------------- Custom Error Type ---------------- */

export interface ApiError {
  status: number
  message: string
  details?: any
}

/* ---------------- Interceptors ---------------- */

// Attach JWT token
api.interceptors.request.use((config) => {
  const token = authService.getToken()
  if (token) {
    // ✅ use AxiosHeaders to avoid TS2322 error
    const headers = new AxiosHeaders(config.headers as AxiosRequestHeaders)
    headers.set('Authorization', `Bearer ${token}`)
    config.headers = headers
  }
  return config
})

// Handle errors globally
api.interceptors.response.use(
  (response: AxiosResponse) => response,
  (error: AxiosError) => {
    const status = error.response?.status || 500
    const message =
      (error.response?.data as any)?.detail || error.message || 'Unknown error'

    if (status === 401) {
      authService.removeToken()
      if (typeof window !== 'undefined') {
        window.location.href = '/login'
      }
    } else {
      console.error('API Error:', message)
    }

    const apiError: ApiError = { status, message, details: error.response?.data }
    return Promise.reject(apiError)
  }
)

/* ---------------- Interfaces ---------------- */

export interface StockData {
  symbol: string
  name: string
  price: number
  change: number
  change_percent: number
  volume?: number
  last_updated: string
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
  transaction_date: string
}

/* ---------------- Auth API ---------------- */

export const authAPI = {
 login: async (email: string, password: string) => {
  const formData = new URLSearchParams()
  formData.append('username', email)
  formData.append('password', password)

  const res = await api.post('/auth/login', formData, {
    headers: {
      'Content-Type': 'application/x-www-form-urlencoded',
    },
  })

  return res.data
},
  register: async (userData: {
    email: string
    password: string
    full_name?: string
  }) => {
    const res = await api.post('/auth/register', userData)
    return res.data
  },
  getCurrentUser: async () => {
    const res = await api.get('/auth/me')
    return res.data
  },
}

/* ---------------- Stock API ---------------- */

export const stockAPI = {
  getStock: async (symbol: string): Promise<StockData> => {
    const res = await api.get<StockData>(`/stocks/${symbol}`)
    return res.data
  },
  getStockDetail: async (symbol: string): Promise<StockData> => {
    const res = await api.get<StockData>(`/stocks/${symbol}`)
    return res.data
  },
  getStockHistory: async (
    symbol: string,
    period = '1mo'
  ): Promise<StockHistoryPoint[]> => {
    const res = await api.get<StockHistoryPoint[]>(
      `/stocks/${symbol}/history?period=${period}`
    )
    return res.data
  },
  searchStocks: async (query: string): Promise<StockSearchResult[]> => {
    const res = await api.get<StockSearchResult[]>(
      `/stocks/search/${query}`
    )
    return res.data
  },
  getMultipleStocks: async (
    symbols: string[]
  ): Promise<BatchStockData> => {
    const res = await api.get<BatchStockData>(
      `/stocks/batch/${symbols.join(',')}`
    )
    return res.data
  },
}

/* ---------------- Portfolio API ---------------- */

export const portfolioAPI = {
  getPortfolio: async () => {
    const res = await api.get('/portfolio/')
    return res.data
  },
  addTransaction: async (transactionData: {
    symbol: string
    transaction_type: 'buy' | 'sell'
    shares: number
    price: number
  }) => {
    const res = await api.post('/portfolio/transactions', transactionData)
    return res.data
  },
  getTransactions: async (limit = 50): Promise<Transaction[]> => {
    const res = await api.get<Transaction[]>(
      `/portfolio/transactions?limit=${limit}`
    )
    return res.data
  },
  removeHolding: async (symbol: string) => {
    const res = await api.delete(`/portfolio/${symbol}`)
    return res.data
  },
}

/* ---------------- Health API ---------------- */

export const healthAPI = {
  check: async (): Promise<{ status: string }> => {
    const res = await api.get<{ status: string }>('/health')
    return res.data
  },
}

// ✅ Extra export to fix imports expecting `healthCheck`
export const healthCheck = healthAPI.check
