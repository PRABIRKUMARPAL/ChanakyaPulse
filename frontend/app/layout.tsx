import type { Metadata, Viewport } from 'next'
import { Inter } from 'next/font/google'
import './globals.css'
import { AuthProvider } from '@/hooks/useAuth'

const inter = Inter({
  subsets: ['latin'],
  display: 'swap', // ✅ Better font performance
})

// ✅ Rich SEO metadata
export const metadata: Metadata = {
  title: 'Chanakya Pulse - Stock Analyzer',
  description: 'Advanced stock analysis platform with AI insights',
  keywords: 'stock analysis, financial data, investment tools, AI insights',
  authors: [{ name: 'Chanakya Pulse Team' }],
  robots: 'index, follow',
  openGraph: {
    title: 'Chanakya Pulse - Stock Analyzer',
    description: 'AI-powered advanced stock analysis platform',
    type: 'website',
    url: 'https://chanakyapulse.com',
    siteName: 'Chanakya Pulse',
  },
  twitter: {
    card: 'summary_large_image',
    title: 'Chanakya Pulse - Stock Analyzer',
    description: 'Advanced AI-powered stock analysis platform',
  },
}

// ✅ Viewport for mobile-friendly scaling
export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  themeColor: '#1e3a8a', // matches Tailwind indigo-900 for branding
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className={`${inter.className} antialiased`}>
        {/* ✅ Auth context provider available globally */}
        <AuthProvider>
          <main
            role="main"
            className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100"
          >
            {children}
          </main>
        </AuthProvider>
      </body>
    </html>
  )
}
