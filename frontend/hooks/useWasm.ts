
"use client";

import {
  useState,
  useEffect,
  useCallback,
} from "react";

import {
  initializeStockWasm,
  calculateTechnicalIndicators as calculateIndicators,
  runMonteCarloSimulation as runMonteCarlo,
  calculateCorrelationMatrix as calculateCorrelation,
  optimizePortfolio as optimize,
  benchmarkWasm,
  type StockData,
  type TechnicalIndicators,
  type MonteCarloResult,
} from "@/lib/wasm";

interface WasmState {
  isSupported: boolean;
  isInitialized: boolean;
  isLoading: boolean;
  error: string | null;
  performance: number | null;
}

export const useWasm = () => {
  const [state, setState] = useState<WasmState>({
    isSupported: false,
    isInitialized: false,
    isLoading: true,
    error: null,
    performance: null,
  });

  useEffect(() => {
    let active = true;

    const initialize = async () => {
      const supported =
        typeof WebAssembly !== "undefined" &&
        WebAssembly.validate(
          new Uint8Array([0, 97, 115, 109, 1, 0, 0, 0])
        );

      if (!active) return;

      if (!supported) {
        setState({
          isSupported: false,
          isInitialized: false,
          isLoading: false,
          error: "WebAssembly is not supported in this browser.",
          performance: null,
        });
        return;
      }

      setState((previous) => ({
        ...previous,
        isSupported: true,
        isLoading: true,
        error: null,
      }));

      try {
        await initializeStockWasm();

        if (!active) return;

        setState((previous) => ({
          ...previous,
          isInitialized: true,
          isLoading: false,
          error: null,
        }));
      } catch (error) {
        if (!active) return;

        setState((previous) => ({
          ...previous,
          isInitialized: false,
          isLoading: false,
          error:
            error instanceof Error
              ? error.message
              : "Failed to initialize WASM.",
        }));
      }
    };

    void initialize();

    return () => {
      active = false;
    };
  }, []);

  const calculateTechnicalIndicators = useCallback(
    async (data: StockData): Promise<TechnicalIndicators> => {
      if (!state.isInitialized) {
        throw new Error("WASM is not initialized.");
      }

      return calculateIndicators(data);
    },
    [state.isInitialized]
  );

  // Preserve the positional arguments used by existing components.
  const runMonteCarloSimulation = useCallback(
    async (
      initialPrice: number,
      mu: number,
      sigma: number,
      timeHorizon = 252,
      numSimulations = 1000
    ): Promise<MonteCarloResult> => {
      if (!state.isInitialized) {
        throw new Error("WASM is not initialized.");
      }

      return runMonteCarlo({
        initialPrice,
        mu,
        sigma,
        timeHorizon,
        simulations: numSimulations,
      });
    },
    [state.isInitialized]
  );

  const calculateCorrelationMatrix = useCallback(
    async (symbols: string[], priceData: number[][]) => {
      if (!state.isInitialized) {
        throw new Error("WASM is not initialized.");
      }

      return calculateCorrelation(symbols, priceData);
    },
    [state.isInitialized]
  );

  const optimizePortfolio = useCallback(
    async (returns: number[][], numPortfolios = 10000) => {
      if (!state.isInitialized) {
        throw new Error("WASM is not initialized.");
      }

      return optimize(returns, numPortfolios);
    },
    [state.isInitialized]
  );

  const runBenchmark = useCallback(async (): Promise<number> => {
    if (!state.isInitialized) {
      throw new Error("WASM is not initialized.");
    }

    const time = await benchmarkWasm();

    setState((previous) => ({
      ...previous,
      performance: time,
    }));

    return time;
  }, [state.isInitialized]);

  return {
    ...state,
    calculateTechnicalIndicators,
    runMonteCarloSimulation,
    calculateCorrelationMatrix,
    optimizePortfolio,
    runBenchmark,
  };
};
