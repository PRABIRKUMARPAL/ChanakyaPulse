'use client'

import { useAuth } from '@/hooks/useAuth'
import Link from 'next/link'
import { usePathname } from 'next/navigation'

export default function DashboardShell({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth()
  const pathname = usePathname()

  const navigation = [
    { name: 'Dashboard', href: '/dashboard' },
    { name: 'Portfolio', href: '/portfolio' },
    { name: 'Watchlist', href: '/watchlist' },
    { name: 'Market Overview', href: '/market-overview' },
    { name: 'Research', href: '/research' },
    { name: 'Price Alerts', href: '/price-alerts' },
  ]

  return (
    <div className="min-h-screen bg-gray-50 flex flex-col">
      <nav className="bg-white shadow-sm border-b">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-center justify-between min-h-16 gap-3 py-3">
            <div className="flex flex-wrap items-center gap-3 sm:gap-6">
              <Link href="/dashboard" className="text-xl font-bold text-gray-900">Chanakya Pulse</Link>
              <div className="flex flex-wrap gap-1 sm:gap-2">
                {navigation.map((item) => (
                  <Link
                    key={item.name}
                    href={item.href}
                    aria-current={pathname === item.href || (item.href === '/research' && pathname.startsWith('/research/')) ? 'page' : undefined}
                    className={`rounded-md px-3 py-2 text-sm font-medium transition-colors duration-200 ${pathname === item.href || (item.href === '/research' && pathname.startsWith('/research/')) ? 'bg-blue-100 text-blue-700' : 'text-gray-700 hover:bg-blue-50 hover:text-blue-700'}`}
                  >
                    {item.name}
                  </Link>
                ))}
              </div>
            </div>
            <div className="flex items-center gap-4">
              <span className="text-sm text-gray-700">Welcome, {user?.full_name || user?.email || 'User'}</span>
              <button type="button" onClick={logout} className="text-sm font-medium text-gray-500 transition-colors hover:text-red-600">Logout</button>
            </div>
          </div>
        </div>
      </nav>
      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
        {children}
      </main>
    </div>
  )
}
