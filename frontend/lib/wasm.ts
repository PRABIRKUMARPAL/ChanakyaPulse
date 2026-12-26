
/* frontend/lib/wasm.ts */

// ============================================================
// CHANAKYAPULSE — RUST / WEBASSEMBLY BRIDGE
// ============================================================

// -------------------- DATA TYPES --------------------

export interface StockData {
  timestamp: number[];
  open: number[];
  high: number[];
  low: number[];
  close: number[];
  volume: number[];
}

export interface TechnicalIndicators {
  sma_20: number[];
  sma_50: number[];
  ema_12: number[];
  ema_26: number[];
  rsi: number[];
  macd: number[];
  macd_signal: number[];
  macd_histogram: number[];
  bollinger_upper: number[];
  bollinger_lower: number[];
}

export interface MonteCarloProbabilities {
  profit: number;
  loss_10_percent: number;
  gain_10_percent: number;
  gain_25_percent: number;
}

export interface MonteCarloResult {
  paths: number[][];
  final_prices: number[];
  expected_price: number;
  confidence_95: [number, number];
  probabilities: MonteCarloProbabilities;
}

export interface CorrelatedPair {
  symbol_a: string;
  symbol_b: string;
  correlation: number;
}

export interface CorrelationMatrix {
  symbols: string[];
  matrix: number[][];
  highly_correlated: CorrelatedPair[];
}

export interface PortfolioResult {
  weights: number[];
  expected_return: number;
  volatility: number;
  sharpe_ratio: number;
}

export interface PortfolioOptimizationResult {
  portfolios: PortfolioResult[];
  efficient_frontier: PortfolioResult[];
}

export interface MonteCarloParams {
  initialPrice: number;
  mu: number;
  sigma: number;
  timeHorizon: number;
  simulations: number;
}

// -------------------- WASM MODULE --------------------

interface WasmModule {
  default: (
    input?: string | URL | Request | Response | WebAssembly.Module
  ) => Promise<unknown>;

  calculate_technical_indicators: (
    data: StockData
  ) => TechnicalIndicators;

  monte_carlo_simulation: (
    initialPrice: number,
    mu: number,
    sigma: number,
    timeHorizon: number,
    simulations: number
  ) => MonteCarloResult;

  calculate_correlation_matrix: (
    symbols: string[],
    priceData: number[][]
  ) => CorrelationMatrix;

  optimize_portfolio: (
    returns: number[][],
    numPortfolios: number
  ) => PortfolioOptimizationResult;

  benchmark_operations: () => number;
}

let wasmModule: WasmModule | null = null;
let initializationPromise: Promise<WasmModule> | null = null;

// -------------------- INITIALIZATION --------------------

async function getWasm(): Promise<WasmModule> {
  if (typeof window === "undefined") {
    throw new Error("WebAssembly can only run in the browser.");
  }

  if (wasmModule) {
    return wasmModule;
  }

  if (!initializationPromise) {
    initializationPromise = (async () => {
      const moduleUrl = new URL(
        "/wasm/stock_wasm.js",
        window.location.origin
      );

      // Import the generated JavaScript directly in the browser.
      // webpackIgnore prevents Next.js from bundling this module.
      const module = (await import(
        /* webpackIgnore: true */ moduleUrl.href
      )) as WasmModule;

      // Explicitly initialize the generated WASM binary.
      await module.default(
        new URL(
          "/wasm/stock_wasm_bg.wasm",
          window.location.origin
        )
      );

      wasmModule = module;
      return module;
    })().catch((error) => {
      initializationPromise = null;

      throw new Error(
        `Failed to initialize Stock WASM: ${
          error instanceof Error
            ? error.message
            : String(error)
        }`
      );
    });
  }

  return initializationPromise;
}

// -------------------- VALIDATION --------------------

function validateFiniteArray(
  values: number[],
  name: string
): void {
  if (!Array.isArray(values) || values.length === 0) {
    throw new Error(`${name} must be a non-empty array.`);
  }

  if (!values.every(Number.isFinite)) {
    throw new Error(`${name} contains invalid numeric values.`);
  }
}

function validateStockData(data: StockData): void {
  const fields: (keyof StockData)[] = [
    "timestamp",
    "open",
    "high",
    "low",
    "close",
    "volume",
  ];

  const expectedLength = data.close?.length;

  if (!expectedLength || expectedLength < 50) {
    throw new Error("At least 50 stock records are required.");
  }

  for (const field of fields) {
    validateFiniteArray(data[field], field);

    if (data[field].length !== expectedLength) {
      throw new Error(
        `Stock data field '${field}' has an inconsistent length.`
      );
    }
  }
}

// -------------------- TECHNICAL INDICATORS --------------------

export async function calculateTechnicalIndicators(
  data: StockData
): Promise<TechnicalIndicators> {
  validateStockData(data);

  const wasm = await getWasm();

  return wasm.calculate_technical_indicators(data);
}

// -------------------- MONTE CARLO SIMULATION --------------------

export async function runMonteCarloSimulation(
  params: MonteCarloParams
): Promise<MonteCarloResult> {
  const {
    initialPrice,
    mu,
    sigma,
    timeHorizon,
    simulations,
  } = params;

  if (
    !Number.isFinite(initialPrice) ||
    !Number.isFinite(mu) ||
    !Number.isFinite(sigma) ||
    initialPrice <= 0 ||
    sigma < 0 ||
    !Number.isInteger(timeHorizon) ||
    timeHorizon <= 0 ||
    !Number.isInteger(simulations) ||
    simulations < 40
  ) {
    throw new Error("Invalid Monte Carlo parameters.");
  }

  const wasm = await getWasm();

  return wasm.monte_carlo_simulation(
    initialPrice,
    mu,
    sigma,
    timeHorizon,
    simulations
  );
}

// -------------------- CORRELATION ANALYSIS --------------------

export async function calculateCorrelationMatrix(
  symbols: string[],
  priceData: number[][]
): Promise<CorrelationMatrix> {
  if (
    !symbols.length ||
    symbols.length !== priceData.length
  ) {
    throw new Error("Symbols and price data must match.");
  }

  const observations = priceData[0]?.length ?? 0;

  if (observations < 2) {
    throw new Error("At least two observations are required.");
  }

  for (const prices of priceData) {
    if (prices.length !== observations) {
      throw new Error(
        "All assets must have equal observation counts."
      );
    }

    validateFiniteArray(prices, "Price data");
  }

  const wasm = await getWasm();

  return wasm.calculate_correlation_matrix(
    symbols,
    priceData
  );
}

// -------------------- PORTFOLIO OPTIMIZATION --------------------

export async function optimizePortfolio(
  returns: number[][],
  numPortfolios: number = 10000
): Promise<PortfolioOptimizationResult> {
  if (
    !returns.length ||
    !Number.isInteger(numPortfolios) ||
    numPortfolios <= 0
  ) {
    throw new Error(
      "Invalid portfolio optimization parameters."
    );
  }

  const observations = returns[0]?.length ?? 0;

  if (observations < 2) {
    throw new Error(
      "At least two return observations are required."
    );
  }

  for (const assetReturns of returns) {
    if (assetReturns.length !== observations) {
      throw new Error(
        "All assets must have equal return observations."
      );
    }

    validateFiniteArray(assetReturns, "Asset returns");
  }

  const wasm = await getWasm();

  return wasm.optimize_portfolio(
    returns,
    numPortfolios
  );
}

// -------------------- PERFORMANCE BENCHMARK --------------------

export async function benchmarkWasm(): Promise<number> {
  const wasm = await getWasm();

  return wasm.benchmark_operations();
}

// -------------------- INITIALIZATION STATUS --------------------

export async function initializeStockWasm(): Promise<boolean> {
  await getWasm();
  return true;
}
