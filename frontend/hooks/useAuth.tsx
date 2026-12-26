'use client'

import {
  useState,
  useEffect,
  createContext,
  useContext,
  ReactNode,
} from 'react'
import axios, { isAxiosError } from 'axios'   // ✅ import both
import { authService, User, LoginData, RegisterData } from '@/lib/auth'
import { api } from '@/lib/api'

interface AuthContextType {
  user: User | null
  loading: boolean
  login: (data: LoginData) => Promise<void>
  register: (data: RegisterData) => Promise<void>
  logout: () => void
  isAuthenticated: boolean
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const checkAuth = async () => {
      const token = authService.getToken()
      if (token) {
        try {
          const response = await api.get<User>('/auth/me', {
            headers: { Authorization: `Bearer ${token}` },
          })
          setUser(response.data)
        } catch (err: unknown) {
          handleAxiosError(err, 'Auth check failed')
          authService.removeToken()
        }
      }
      setLoading(false)
    }

    checkAuth()
  }, [])

  const login = async (data: LoginData) => {
  try {
       const formData = new URLSearchParams()
    formData.append("username", data.email)  // IMPORTANT
    formData.append("password", data.password)

    const response = await api.post(
      "/auth/login",
      formData,
      {
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded',
        },
      }
    )

    const { access_token } = response.data
    authService.setToken(access_token)

    const userResponse = await api.get<User>('/auth/me', {
      headers: { Authorization: `Bearer ${access_token}` },
    })

    setUser(userResponse.data)
  } catch (err: unknown) {
    handleAxiosError(err, 'Login failed', true)
  }
}
  const register = async (data: RegisterData) => {
    try {
      await api.post('/auth/register', data)

    // After successful registration, login automatically
    await login({
      email: data.email,
      password: data.password,
    })
      
    } catch (err: unknown) {
      const detail = (err as { details?: { detail?: unknown } })?.details?.detail
    if (Array.isArray(detail)) throw new Error(detail.map((d) => d.msg).join('. '))
    if (typeof detail === 'string') throw new Error(detail)
    handleAxiosError(err, 'Registration failed', true)
    }
  }

  const logout = () => {
    authService.removeToken()
    setUser(null)
  }

  const value: AuthContextType = {
    user,
    loading,
    login,
    register,
    logout,
    isAuthenticated: !!user,
  }

  return (
    <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
  )
}

/* ---------------- Utility Error Handler ---------------- */
function handleAxiosError(
  err: unknown,
  defaultMsg: string,
  shouldThrow: boolean = false
) {
  if (isAxiosError(err)) {   // ✅ now works
    const msg =
      (err.response?.data as { detail?: string })?.detail ||
      err.message ||
      defaultMsg
    console.error(defaultMsg, msg)
    if (shouldThrow) throw new Error(msg)
  } else {
    console.error('Unexpected error:', err)
    if (shouldThrow) throw new Error(defaultMsg)
  }
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}
