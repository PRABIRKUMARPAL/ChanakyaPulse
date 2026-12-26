
"use client";

import React, { useState, useEffect, useCallback } from "react";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { useWasm } from "@/hooks/useWasm";

import type {
  StockData,
  TechnicalIndicators,
} from "@/lib/wasm";

import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";

interface WasmChartProps {
  stockData: StockData;
  symbol: string;
}

interface ChartDataPoint {
  timestamp: number;
  close: number;
  sma20: number;
  sma50: number;
  rsi: number;
  upperBB: number;
  lowerBB: number;
}

export const WasmChart: React.FC<WasmChartProps> = ({
  stockData,
  symbol,
}) => {
  const {
    isInitialized,
    isLoading,
    error,
    calculateTechnicalIndicators,
    runBenchmark,
    performance,
  } = useWasm();

  const [indicators, setIndicators] =
    useState<TechnicalIndicators | null>(null);

  const [isCalculating, setIsCalculating] = useState(false);
  const [isBenchmarking, setIsBenchmarking] = useState(false);
  const [calculationError, setCalculationError] = useState<string | null>(null);

  const [chartData, setChartData] =
    useState<ChartDataPoint[]>([]);

  // -------------------- VALIDATE STOCK DATA --------------------

  const hasValidStockData =
    stockData.timestamp.length === stockData.close.length &&
    stockData.open.length === stockData.close.length &&
    stockData.high.length === stockData.close.length &&
    stockData.low.length === stockData.close.length &&
    stockData.volume.length === stockData.close.length &&
    stockData.close.length >= 50;

  // -------------------- CALCULATE INDICATORS --------------------

  const calculateIndicators = useCallback(async () => {
    if (!isInitialized || !hasValidStockData) return;

    setIsCalculating(true);
    setCalculationError(null);

    try {
      // Use actual OHLCV market data. No fabricated prices.
      const result = await calculateTechnicalIndicators(stockData);

      setIndicators(result);

      const data: ChartDataPoint[] = stockData.close.map(
        (close, index) => ({
          timestamp: stockData.timestamp[index],
          close,
          sma20: result.sma_20[index],
          sma50: result.sma_50[index],
          rsi: result.rsi[index],
          upperBB: result.bollinger_upper[index],
          lowerBB: result.bollinger_lower[index],
        })
      );

      setChartData(data);
    } catch (err) {
      console.error("Error calculating indicators:", err);

      setCalculationError(
        err instanceof Error
          ? err.message
          : "Failed to calculate technical indicators."
      );
    } finally {
      setIsCalculating(false);
    }
  }, [
    isInitialized,
    hasValidStockData,
    stockData,
    calculateTechnicalIndicators,
  ]);

  useEffect(() => {
    if (isInitialized && hasValidStockData) {
      void calculateIndicators();
    }
  }, [isInitialized, hasValidStockData, calculateIndicators]);

  // -------------------- BENCHMARK --------------------

  const handleBenchmark = async () => {
    if (!isInitialized || isBenchmarking) return;

    setIsBenchmarking(true);

    try {
      const time = await runBenchmark();

      console.log(`WASM Benchmark: ${time.toFixed(2)}ms`);
    } catch (err) {
      console.error("WASM benchmark failed:", err);
    } finally {
      setIsBenchmarking(false);
    }
  };

  // -------------------- LOADING STATE --------------------

  if (isLoading) {
    return (
      <Card>
        <CardContent className="p-6">
          <div className="text-center">
            Loading WASM module...
          </div>
        </CardContent>
      </Card>
    );
  }

  // -------------------- INITIALIZATION ERROR --------------------

  if (error) {
    return (
      <Card>
        <CardContent className="p-6">
          <div className="text-center text-red-500">
            WASM Error: {error}
          </div>
        </CardContent>
      </Card>
    );
  }

  // -------------------- INVALID DATA --------------------

  if (!hasValidStockData) {
    return (
      <Card>
        <CardContent className="p-6">
          <div className="text-center text-muted-foreground">
            At least 50 complete OHLCV stock records are required.
            Please provide timestamp, open, high, low, close and volume data.
          </div>
        </CardContent>
      </Card>
    );
  }

  // -------------------- UI --------------------

  return (
    <Card>
      <CardHeader>
        <div className="flex justify-between items-center gap-4">
          <div>
            <CardTitle>
              Technical Analysis - {symbol}
            </CardTitle>

            <CardDescription>
              Powered by Rust and WebAssembly
            </CardDescription>
          </div>

          <div className="flex items-center gap-2">
            <Badge variant={isInitialized ? "default" : "secondary"}>
              {isInitialized ? "WASM Ready" : "WASM Loading"}
            </Badge>

            <Button
              variant="outline"
              size="sm"
              onClick={handleBenchmark}
              disabled={!isInitialized || isBenchmarking}
            >
              {isBenchmarking ? "Benchmarking..." : "Benchmark"}
            </Button>
          </div>
        </div>
      </CardHeader>

      <CardContent>
        {isCalculating && (
          <div className="text-center py-4">
            Calculating technical indicators...
          </div>
        )}

        {calculationError && (
          <div className="text-center py-4 text-red-500">
            {calculationError}
          </div>
        )}

        {indicators && chartData.length > 0 && (
          <div className="space-y-6">

            {/* PRICE CHART */}

            <div className="h-80">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" />

                  <XAxis
                    dataKey="timestamp"
                    tickFormatter={(value) =>
                      new Date(value).toLocaleDateString()
                    }
                  />

                  <YAxis />

                  <Tooltip
                    labelFormatter={(value) =>
                      new Date(String(value)).toLocaleDateString()
                    }
                  />

                  <Legend />

                  <Line
                    type="monotone"
                    dataKey="close"
                    stroke="#3b82f6"
                    strokeWidth={2}
                    dot={false}
                    name="Price"
                  />

                  <Line
                    type="monotone"
                    dataKey="sma20"
                    stroke="#ef4444"
                    strokeWidth={1}
                    dot={false}
                    name="SMA 20"
                  />

                  <Line
                    type="monotone"
                    dataKey="sma50"
                    stroke="#10b981"
                    strokeWidth={1}
                    dot={false}
                    name="SMA 50"
                  />

                  <Line
                    type="monotone"
                    dataKey="upperBB"
                    stroke="#6b7280"
                    strokeWidth={1}
                    strokeDasharray="3 3"
                    dot={false}
                    name="Upper Bollinger Band"
                  />

                  <Line
                    type="monotone"
                    dataKey="lowerBB"
                    stroke="#6b7280"
                    strokeWidth={1}
                    strokeDasharray="3 3"
                    dot={false}
                    name="Lower Bollinger Band"
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>

            {/* RSI CHART */}

            <div className="h-40">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" />

                  <XAxis
                    dataKey="timestamp"
                    tickFormatter={(value) =>
                      new Date(value).toLocaleDateString()
                    }
                  />

                  <YAxis domain={[0, 100]} />

                  <Tooltip />

                  <Legend />

                  <Line
                    type="monotone"
                    dataKey="rsi"
                    stroke="#8b5cf6"
                    strokeWidth={2}
                    dot={false}
                    name="RSI"
                  />

                  <Line
                    type="monotone"
                    dataKey={() => 70}
                    stroke="#ef4444"
                    strokeWidth={1}
                    strokeDasharray="3 3"
                    dot={false}
                    name="Overbought (70)"
                  />

                  <Line
                    type="monotone"
                    dataKey={() => 30}
                    stroke="#10b981"
                    strokeWidth={1}
                    strokeDasharray="3 3"
                    dot={false}
                    name="Oversold (30)"
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>

            {/* PERFORMANCE */}

            {performance !== null && (
              <div className="text-sm text-muted-foreground">
                WASM Benchmark: {performance.toFixed(2)} ms
              </div>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  );
};
