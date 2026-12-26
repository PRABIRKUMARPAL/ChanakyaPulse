
"use client";

import { useState } from "react";

import {
  initializeStockWasm,
  calculateTechnicalIndicators,
  runMonteCarloSimulation,
  calculateCorrelationMatrix,
  optimizePortfolio,
  benchmarkWasm,
} from "../../lib/wasm";

type TestResult = {
  name: string;
  status: "PASS" | "FAIL";
  details: string;
};






let jsBenchmarkSink = 0;

function runJavaScriptBenchmark(): number {
  const start = performance.now();

  let result = 0;

  for (let i = 0; i < 1_000_000; i++) {
    result += Math.cos(Math.sin(i));
  }

  jsBenchmarkSink = result;

  return performance.now() - start;
}

export default function WasmTestPage() {



  const [running, setRunning] = useState(false);
  const [results, setResults] = useState<TestResult[]>([]);
  const [error, setError] = useState("");
    const [benchmarkReport, setBenchmarkReport] = useState<{
    rust: number;
    javascript: number;
    speedup: number;
  } | null>(null);
  const runPerformanceComparison = async () => {
  setBenchmarkReport(null);

  // Warm-up both implementations.
  for (let i = 0; i < 2; i++) {
    runJavaScriptBenchmark();
    await benchmarkWasm();
  }

  const rustTimes: number[] = [];
  const jsTimes: number[] = [];

  // Seven measurements for each implementation.
  for (let i = 0; i < 7; i++) {
    jsTimes.push(runJavaScriptBenchmark());
    rustTimes.push(await benchmarkWasm());
  }

  const median = (values: number[]) => {
    const sorted = [...values].sort((a, b) => a - b);
    return sorted[Math.floor(sorted.length / 2)];
  };

  const rust = median(rustTimes);
  const javascript = median(jsTimes);

  setBenchmarkReport({
    rust,
    javascript,
    speedup:
      rust > 0
        ? javascript / rust
        : 0,
  });
};

  const runTests = async () => {
    setRunning(true);
    setResults([]);
    setError("");

    const tests: TestResult[] = [];

    const execute = async (
      name: string,
      test: () => Promise<string>
    ) => {
      try {
        const details = await test();

        tests.push({ name, status: "PASS", details });
      } catch (err) {
        tests.push({
          name,
          status: "FAIL",
          details:
            err instanceof Error ? err.message : String(err),
        });
      }

      setResults([...tests]);
    };

    try {
      await initializeStockWasm();

      const prices = Array.from(
        { length: 100 },
        (_, i) => 100 + i * 0.4 + Math.sin(i / 5) * 3
      );

      const stockData = {
        timestamp: prices.map((_, i) => i),
        open: prices.map((p) => p - 0.5),
        high: prices.map((p) => p + 1),
        low: prices.map((p) => p - 1),
        close: prices,
        volume: prices.map((_, i) => 10000 + i * 100),
      };

      // TEST 1: Technical Indicators
      await execute("Technical Indicators", async () => {
        const result =
          await calculateTechnicalIndicators(stockData);

        if (
          result.sma_20.length !== 81 ||
          result.sma_50.length !== 51 ||
          result.rsi.length !== 86 ||
          result.macd.length !== 100
        ) {
          throw new Error("Unexpected indicator array lengths.");
        }

        return [
          `SMA20: ${result.sma_20.length}`,
          `SMA50: ${result.sma_50.length}`,
          `RSI: ${result.rsi.length}`,
          `MACD: ${result.macd.length}`,
          `Latest RSI: ${result.rsi[result.rsi.length - 1]?.toFixed(2)}`,
        ].join(" | ");
      });

      // TEST 2: Monte Carlo Simulation
      await execute("Monte Carlo Simulation", async () => {
        const result = await runMonteCarloSimulation({
          initialPrice: 100,
          mu: 0.08,
          sigma: 0.20,
          timeHorizon: 252,
          simulations: 1000,
        });

        if (
          !result ||
          result.final_prices.length !== 1000 ||
          !Number.isFinite(result.expected_price)
        ) {
          throw new Error("Invalid Monte Carlo output.");
        }

        return [
          `Simulations: ${result.final_prices.length}`,
          `Expected price: ${result.expected_price.toFixed(2)}`,
          `95% CI: ${result.confidence_95.join(" - ")}`,
          `Profit probability: ${result.probabilities.profit}`,
        ].join(" | ");
      });

      // TEST 3: Correlation Matrix
      await execute("Correlation Matrix", async () => {
        const symbols = ["STOCK_A", "STOCK_B", "STOCK_C"];

        const priceData = [
          prices,
          prices.map((p, i) => p * 1.02 + Math.sin(i)),
          prices.map((p, i) => 200 - p + Math.cos(i)),
        ];

        const result = await calculateCorrelationMatrix(
          symbols,
          priceData
        );

        if (
          !result ||
          result.matrix.length !== 3 ||
          result.matrix.some((row) => row.length !== 3)
        ) {
          throw new Error("Invalid correlation matrix dimensions.");
        }

        if (
          !result.matrix.every((row) =>
            row.every(Number.isFinite)
          )
        ) {
          throw new Error("Correlation matrix contains invalid values.");
        }

        return `Assets: ${result.symbols.join(", ")} | Matrix: 3 × 3 | Highly correlated pairs: ${result.highly_correlated.length}`;
      });

      // TEST 4: Portfolio Optimization
      await execute("Portfolio Optimization", async () => {
        const returns = [
          Array.from({ length: 60 }, (_, i) =>
            0.001 + Math.sin(i / 4) * 0.01
          ),
          Array.from({ length: 60 }, (_, i) =>
            0.002 + Math.cos(i / 5) * 0.008
          ),
          Array.from({ length: 60 }, (_, i) =>
            0.0005 + Math.sin(i / 7) * 0.006
          ),
        ];

        const result = await optimizePortfolio(returns, 1000);

        if (
          !result ||
          !Array.isArray(result.portfolios) ||
          !Array.isArray(result.efficient_frontier) ||
          result.portfolios.length === 0
        ) {
          throw new Error("Invalid portfolio optimizer output.");
        }

        const portfolio = result.portfolios[0];

        if (
          !portfolio.weights ||
          portfolio.weights.length !== 3 ||
          !portfolio.weights.every(Number.isFinite)
        ) {
          throw new Error("Invalid portfolio weights.");
        }

        return [
          `Portfolios: ${result.portfolios.length}`,
          `Efficient frontier: ${result.efficient_frontier.length}`,
          `Sample weights: ${JSON.stringify(portfolio.weights)}`,
          `Sharpe ratio: ${portfolio.sharpe_ratio}`,
        ].join(" | ");
      });

      // DIAGNOSTIC 3A: Technical indicator reference values
      await execute("Technical Indicator Accuracy", async () => {
        const linearPrices = Array.from(
          { length: 100 },
          (_, i) => i + 1
        );

        const linearData = {
          timestamp: linearPrices.map((_, i) => i),
          open: linearPrices,
          high: linearPrices,
          low: linearPrices,
          close: linearPrices,
          volume: linearPrices.map(() => 1000),
        };

        const result =
          await calculateTechnicalIndicators(linearData);

        const lastSMA20 =
          result.sma_20[result.sma_20.length - 1];

        const lastSMA50 =
          result.sma_50[result.sma_50.length - 1];

        if (Math.abs(lastSMA20 - 90.5) > 0.0001) {
          throw new Error(
            `SMA20 mismatch: expected 90.5, got ${lastSMA20}`
          );
        }

        if (Math.abs(lastSMA50 - 75.5) > 0.0001) {
          throw new Error(
            `SMA50 mismatch: expected 75.5, got ${lastSMA50}`
          );
        }

        return `Reference SMA20: ${lastSMA20} | Reference SMA50: ${lastSMA50}`;
      });

      // DIAGNOSTIC 3B: Monte Carlo deterministic boundary
      await execute("Monte Carlo Numerical Accuracy", async () => {
        const result = await runMonteCarloSimulation({
          initialPrice: 100,
          mu: 0,
          sigma: 0,
          timeHorizon: 252,
          simulations: 100,
        });

        const allPricesUnchanged =
          result.final_prices.every(
            (price) => Math.abs(price - 100) < 0.0001
          );

        if (!allPricesUnchanged) {
          throw new Error(
            "Zero drift and zero volatility should preserve the initial price."
          );
        }

        if (Math.abs(result.expected_price - 100) > 0.0001) {
          throw new Error(
            `Expected price should be 100, got ${result.expected_price}`
          );
        }

        return `All ${result.final_prices.length} simulations preserved price 100.`;
      });

      // DIAGNOSTIC 3C: Correlation reference values
      await execute("Correlation Numerical Accuracy", async () => {
        const result = await calculateCorrelationMatrix(
          ["IDENTICAL", "SCALED", "INVERSE"],
          [
            [1, 2, 3, 4, 5],
            [2, 4, 6, 8, 10],
            [5, 4, 3, 2, 1],
          ]
        );

        const positive = result.matrix[0][1];
        const negative = result.matrix[0][2];

        if (
          Math.abs(positive - 1) > 0.0001 ||
          Math.abs(negative + 1) > 0.0001
        ) {
          throw new Error(
            `Expected correlations +1 and -1. Received ${positive} and ${negative}.`
          );
        }

        return `Positive correlation: ${positive} | Negative correlation: ${negative}`;
      });

      // DIAGNOSTIC 3D: Portfolio constraints
      await execute("Portfolio Numerical Validation", async () => {
        const returns = [
          Array.from({ length: 60 }, (_, i) =>
            0.001 + Math.sin(i / 4) * 0.01
          ),
          Array.from({ length: 60 }, (_, i) =>
            0.002 + Math.cos(i / 5) * 0.008
          ),
          Array.from({ length: 60 }, (_, i) =>
            0.0005 + Math.sin(i / 7) * 0.006
          ),
        ];

        const result = await optimizePortfolio(returns, 1000);

        if (!result.portfolios.length) {
          throw new Error("No portfolios returned.");
        }

        for (const portfolio of result.portfolios) {
          const sum = portfolio.weights.reduce(
            (total, weight) => total + weight,
            0
          );

          if (
            portfolio.weights.length !== 3 ||
            !portfolio.weights.every(Number.isFinite) ||
            Math.abs(sum - 1) > 0.001 ||
            !Number.isFinite(portfolio.expected_return) ||
            !Number.isFinite(portfolio.volatility) ||
            !Number.isFinite(portfolio.sharpe_ratio)
          ) {
            throw new Error(
              "Portfolio contains invalid weights or metrics."
            );
          }
        }

        return `Validated ${result.portfolios.length} portfolios. Weight totals and metrics are valid.`;
      });

      // TEST 5: Rust Performance Benchmark
      await execute("Rust Performance Benchmark", async () => {
        const result = await benchmarkWasm();

        if (!Number.isFinite(result) || result < 0) {
          throw new Error("Invalid benchmark result.");
        }

        return `Execution time: ${result.toFixed(3)} ms`;
      });
    } catch (err) {
      setError(
        err instanceof Error ? err.message : String(err)
      );
    } finally {
      setRunning(false);
    }
  };

  const passed = results.filter(
    (test) => test.status === "PASS"
  ).length;

  const failed = results.filter(
    (test) => test.status === "FAIL"
  ).length;

  return (
    <main
      style={{
        minHeight: "100vh",
        padding: 32,
        background: "#020617",
        color: "#f8fafc",
        fontFamily: "Arial, sans-serif",
      }}
    >
      <h1 style={{ fontSize: 32, fontWeight: "bold" }}>
        ChanakyaPulse — Rust/WASM Diagnostics
      </h1>

      <p style={{ color: "#94a3b8", marginTop: 12 }}>
        Diagnostic 2/3: Testing all five Rust functions.
      </p>

      <button
        onClick={runTests}
        disabled={running}
        style={{
          marginTop: 24,
          padding: "15px 25px",
          background: running ? "#475569" : "#2563eb",
          color: "white",
          border: "none",
          borderRadius: 10,
          cursor: running ? "not-allowed" : "pointer",
          fontSize: 16,
          fontWeight: "bold",
        }}
      >
        {running ? "Running Tests..." : "Run All 9 Tests"}
      </button>
<button
  onClick={runPerformanceComparison}
  style={{
    marginTop: 16,
    marginLeft: 12,
    padding: "15px 25px",
    background: "#7c3aed",
    color: "white",
    border: "none",
    borderRadius: 10,
    cursor: "pointer",
    fontSize: 16,
    fontWeight: "bold",
  }}
>
  Compare Rust vs JavaScript
</button>
{benchmarkReport && (
  <section style={{
    marginTop: 24,
    padding: 24,
    background: "#0f172a",
    borderRadius: 14,
    color: "white",
  }}>
    <h2>Performance Comparison</h2>
    <p>Rust/WASM: {benchmarkReport.rust.toFixed(3)} ms</p>
    <p>JavaScript: {benchmarkReport.javascript.toFixed(3)} ms</p>
    <p>Speedup: {benchmarkReport.speedup.toFixed(2)}x</p>
  </section>
)}
      <section
        style={{
          marginTop: 28,
          padding: 24,
          background: "#0f172a",
          border: "1px solid #334155",
          borderRadius: 14,
        }}
      >
        <h2 style={{ fontSize: 22 }}>Diagnostic Results</h2>

        <p style={{ marginTop: 12 }}>
          <span style={{ color: "#22c55e" }}>
            Passed: {passed}
          </span>
          {" | "}
          <span style={{ color: "#ef4444" }}>
            Failed: {failed}
          </span>
          {" | "}
          Total: {results.length}/9
        </p>

        {results.map((test) => (
          <div
            key={test.name}
            style={{
              marginTop: 18,
              padding: 16,
              background: "#1e293b",
              borderRadius: 10,
              borderLeft: `4px solid ${
                test.status === "PASS" ? "#22c55e" : "#ef4444"
              }`,
            }}
          >
            <h3 style={{ fontSize: 17 }}>
              {test.status === "PASS" ? "✓" : "✗"} {test.name}
            </h3>

            <p
              style={{
                marginTop: 8,
                color: "#cbd5e1",
                overflowWrap: "anywhere",
              }}
            >
              {test.details}
            </p>
          </div>
        ))}

        {error && (
          <p style={{ color: "#f87171", marginTop: 16 }}>
            Initialization error: {error}
          </p>
        )}

        {results.length === 9 && failed === 0 && (
          <h2 style={{ color: "#22c55e", marginTop: 24 }}>
            All five tests passed!
          </h2>
        )}
      </section>
    </main>
  );
}
