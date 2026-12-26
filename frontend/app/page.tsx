
import Link from 'next/link'
import {
  ArrowRight,
  BarChart3,
  BrainCircuit,
  BriefcaseBusiness,
  ChartNoAxesCombined,
  ShieldCheck,
  TrendingUp,
} from 'lucide-react'

const features = [
  {
    icon: ChartNoAxesCombined,
    title: 'Stock Analysis',
    description:
      'Explore stock prices, historical trends and market information through an intuitive interface.',
  },
  {
    icon: BrainCircuit,
    title: 'AI-Powered Insights',
    description:
      'Explore machine-learning-based analysis, sentiment and forecasting capabilities.',
  },
  {
    icon: BriefcaseBusiness,
    title: 'Portfolio Management',
    description:
      'Organize your holdings, track transactions and monitor portfolio performance.',
  },
]

export default function Home() {
  return (
    <div className="min-h-screen bg-white text-slate-900">
      {/* Navigation */}
      <nav className="border-b border-slate-200 bg-white/90">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-5">
          <Link href="/" className="text-2xl font-extrabold tracking-tight">
            Chanakya <span className="text-blue-600">Pulse</span>
          </Link>

          <div className="hidden items-center gap-8 text-sm font-medium text-slate-600 md:flex">
            <a href="#features" className="hover:text-blue-600">
              Features
            </a>
            <a href="#about" className="hover:text-blue-600">
              About
            </a>
          </div>

          <div className="flex items-center gap-3">
            <Link
              href="/login"
              className="hidden rounded-lg px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-100 sm:block"
            >
              Login
            </Link>
            <Link
              href="/register"
              className="rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-700"
            >
              Get Started
            </Link>
          </div>
        </div>
      </nav>

      {/* Hero */}
      <section className="relative overflow-hidden bg-gradient-to-br from-blue-50 via-white to-indigo-100">
        <div className="mx-auto grid max-w-7xl items-center gap-12 px-6 py-24 md:grid-cols-2 md:py-32">
          <div>
            <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-blue-200 bg-white px-4 py-2 text-sm font-medium text-blue-700">
              <TrendingUp size={16} />
              Intelligent Stock Analysis Platform
            </div>

            <h1 className="text-5xl font-extrabold leading-tight tracking-tight sm:text-6xl lg:text-7xl">
              Understand the market.
              <span className="mt-2 block text-blue-600">
                Make informed decisions.
              </span>
            </h1>

            <p className="mt-6 max-w-xl text-lg leading-8 text-slate-600">
              Explore stock market information, analyze your portfolio and
              discover intelligent financial insights with ChanakyaPulse.
            </p>

            <div className="mt-9 flex flex-wrap gap-4">
              <Link
                href="/register"
                className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-7 py-4 font-semibold text-white shadow-lg shadow-blue-200 transition hover:-translate-y-1 hover:bg-blue-700"
              >
                Get Started
                <ArrowRight size={19} />
              </Link>

              <Link
                href="/dashboard"
                className="rounded-xl border border-slate-300 bg-white px-7 py-4 font-semibold text-slate-700 transition hover:border-blue-500 hover:text-blue-600"
              >
                Explore Dashboard
              </Link>
            </div>

            <p className="mt-5 text-sm text-slate-500">
              Financial analysis and research tools in one platform.
            </p>
          </div>

          {/* Visual panel */}
          <div className="relative">
            <div className="rounded-3xl border border-blue-100 bg-white p-7 shadow-2xl shadow-blue-100">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm text-slate-500">Market Analysis</p>
                  <h2 className="mt-1 text-2xl font-bold">Your market overview</h2>
                </div>
                <div className="rounded-xl bg-blue-50 p-3 text-blue-600">
                  <BarChart3 size={26} />
                </div>
              </div>

              <div className="mt-10 flex h-40 items-end gap-3">
                {[35, 50, 42, 68, 55, 78, 64, 90, 72, 100, 82, 95].map(
                  (height, index) => (
                    <div
                      key={index}
                      className="flex-1 rounded-t-md bg-gradient-to-t from-blue-600 to-blue-300"
                      style={{ height: `${height}%` }}
                    />
                  )
                )}
              </div>

              <div className="mt-8 grid grid-cols-2 gap-4">
                <div className="rounded-xl bg-slate-50 p-4">
                  <p className="text-sm text-slate-500">Stock research</p>
                  <p className="mt-2 font-bold text-slate-800">
                    Market insights
                  </p>
                </div>
                <div className="rounded-xl bg-slate-50 p-4">
                  <p className="text-sm text-slate-500">Portfolio tools</p>
                  <p className="mt-2 font-bold text-slate-800">
                    Performance tracking
                  </p>
                </div>
              </div>

              <p className="mt-4 text-xs text-slate-400">
                Illustrative visualization, not live market data.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Features */}
      <section id="features" className="mx-auto max-w-7xl px-6 py-24">
        <div className="mx-auto mb-14 max-w-2xl text-center">
          <p className="font-semibold text-blue-600">PLATFORM FEATURES</p>
          <h2 className="mt-3 text-3xl font-bold tracking-tight sm:text-4xl">
            Everything you need to analyze the market
          </h2>
          <p className="mt-4 leading-7 text-slate-600">
            A unified platform for stock research, financial analysis and
            portfolio management.
          </p>
        </div>

        <div className="grid gap-7 md:grid-cols-3">
          {features.map((feature) => {
            const Icon = feature.icon

            return (
              <div
                key={feature.title}
                className="rounded-2xl border border-slate-200 bg-white p-8 transition hover:-translate-y-1 hover:border-blue-300 hover:shadow-xl"
              >
                <div className="inline-flex rounded-xl bg-blue-50 p-4 text-blue-600">
                  <Icon size={28} />
                </div>

                <h3 className="mt-6 text-xl font-bold">
                  {feature.title}
                </h3>

                <p className="mt-3 leading-7 text-slate-600">
                  {feature.description}
                </p>
              </div>
            )
          })}
        </div>
      </section>

      {/* About */}
      <section id="about" className="bg-slate-950 px-6 py-20 text-white">
        <div className="mx-auto flex max-w-7xl flex-col items-start justify-between gap-8 md:flex-row md:items-center">
          <div>
            <div className="flex items-center gap-3">
              <ShieldCheck className="text-blue-400" size={30} />
              <h2 className="text-3xl font-bold">Research with clarity.</h2>
            </div>
            <p className="mt-4 max-w-2xl leading-7 text-slate-400">
              ChanakyaPulse brings financial information and analytical
              capabilities together to support more informed research.
            </p>
          </div>

          <Link
            href="/register"
            className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-blue-600 px-7 py-4 font-semibold transition hover:bg-blue-500"
          >
            Join ChanakyaPulse
            <ArrowRight size={18} />
          </Link>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-200 bg-white px-6 py-8">
        <div className="mx-auto flex max-w-7xl flex-col justify-between gap-4 text-sm text-slate-500 sm:flex-row">
          <p>
            © {new Date().getFullYear()} ChanakyaPulse. All rights reserved.
          </p>
          <p>Financial research and analysis platform.</p>
        </div>
      </footer>
    </div>
  )
}
