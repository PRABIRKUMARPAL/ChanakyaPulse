import React, { useState, useEffect } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Slider } from '@/components/ui/slider';
import { Badge } from '@/components/ui/badge';
import { useWasm } from '@/hooks/useWasm';
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';

interface SimulationResult {
  paths: number[][];
  expected_price: number;
  probabilities: {
    profit: number;
    gain_10_percent: number;
    loss_10_percent: number;
  };
  confidence_95: [number, number];
}

interface WasmMonteCarloProps {
  initialPrice: number;
  expectedReturn: number;
  volatility: number;
  symbol: string;
}

export const WasmMonteCarlo: React.FC<WasmMonteCarloProps> = ({
  initialPrice,
  expectedReturn,
  volatility,
  symbol,
}) => {
  const { isInitialized, runMonteCarloSimulation } = useWasm();

  const [simulationResult, setSimulationResult] = useState<SimulationResult | null>(null);
  const [isRunning, setIsRunning] = useState(false);
  const [numSimulations, setNumSimulations] = useState(1000);
  const [timeHorizon, setTimeHorizon] = useState(252);

  const runSimulation = async () => {
    if (!isInitialized) return;
    if (initialPrice <= 0 || volatility < 0 || timeHorizon <= 0 || numSimulations <= 0) return;

    setIsRunning(true);
    try {
      const result = await runMonteCarloSimulation(
        initialPrice,
        expectedReturn,
        volatility,
        timeHorizon,
        numSimulations
      );
      setSimulationResult(result);
    } catch (error) {
      console.error('Error running Monte Carlo simulation:', error);
    } finally {
      setIsRunning(false);
    }
  };

  useEffect(() => {
    if (isInitialized) {
      runSimulation();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isInitialized, initialPrice, expectedReturn, volatility, timeHorizon, numSimulations]);

  const samplePaths = simulationResult?.paths?.slice(0, 50) || [];
  const chartData =
    samplePaths.length > 0
      ? samplePaths[0].map((_, index) => {
          return samplePaths.reduce(
            (acc: any, path, i) => {
              acc[`path_${i}`] = path[index];
              return acc;
            },
            { day: index }
          );
        })
      : [];

  return (
    <Card>
      <CardHeader>
        <CardTitle>Monte Carlo Simulation - {symbol}</CardTitle>
        <CardDescription>Risk analysis using WebAssembly for high-performance computations</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="space-y-4">
          {/* Controls */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="text-sm font-medium">Simulations: {numSimulations}</label>
              <Slider
                value={[numSimulations]}
                onValueChange={(value) => setNumSimulations(value[0])}
                min={100}
                max={10000}
                step={100}
                className="mt-2"
              />
            </div>
            <div>
              <label className="text-sm font-medium">Time Horizon: {timeHorizon} days</label>
              <Slider
                value={[timeHorizon]}
                onValueChange={(value) => setTimeHorizon(value[0])}
                min={30}
                max={1000}
                step={10}
                className="mt-2"
              />
            </div>
          </div>

          <Button onClick={runSimulation} disabled={isRunning || !isInitialized} className="w-full">
            {isRunning ? 'Running Simulation...' : 'Run Monte Carlo Simulation'}
          </Button>

          {simulationResult && (
            <div className="space-y-6">
              {/* Price Paths Chart */}
              <div className="h-80">
                <ResponsiveContainer width="100%" height="300%">
                  <AreaChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="day" />
                    <YAxis />
                    <Tooltip />
                    <Legend />
                    {samplePaths.slice(0, 10).map((_, index) => (
                      <Area
                        key={index}
                        type="monotone"
                        dataKey={`path_${index}`}
                        stroke={`hsl(${index * 36}, 70%, 50%)`}
                        fill={`hsl(${index * 36}, 70%, 50%)`}
                        fillOpacity={0.1}
                        strokeWidth={1}
                        dot={false}
                        name={`Path ${index + 1}`}
                      />
                    ))}
                  </AreaChart>
                </ResponsiveContainer>
              </div>

              {/* Statistics */}
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <Card>
                  <CardContent className="p-4 text-center">
                    <div className="text-2xl font-bold text-green-600">${simulationResult.expected_price.toFixed(2)}</div>
                    <div className="text-sm text-muted-foreground">Expected Price</div>
                  </CardContent>
                </Card>
                <Card>
                  <CardContent className="p-4 text-center">
                    <div className="text-2xl font-bold text-blue-600">
                      {(simulationResult.probabilities.profit * 100).toFixed(1)}%
                    </div>
                    <div className="text-sm text-muted-foreground">Probability of Profit</div>
                  </CardContent>
                </Card>
                <Card>
                  <CardContent className="p-4 text-center">
                    <div className="text-2xl font-bold text-orange-600">
                      {(simulationResult.probabilities.gain_10_percent * 100).toFixed(1)}%
                    </div>
                    <div className="text-sm text-muted-foreground">10%+ Gain Probability</div>
                  </CardContent>
                </Card>
                <Card>
                  <CardContent className="p-4 text-center">
                    <div className="text-2xl font-bold text-red-600">
                      {(simulationResult.probabilities.loss_10_percent * 100).toFixed(1)}%
                    </div>
                    <div className="text-sm text-muted-foreground">10%+ Loss Probability</div>
                  </CardContent>
                </Card>
              </div>

              {/* Confidence Intervals */}
              <Card>
                <CardHeader>
                  <CardTitle className="text-lg">Confidence Intervals</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="space-y-2">
                    <div className="flex justify-between">
                      <span>95% Confidence Range:</span>
                      <Badge variant="outline">
                        ${simulationResult.confidence_95[0].toFixed(2)} - ${simulationResult.confidence_95[1].toFixed(2)}
                      </Badge>
                    </div>
                    <div className="flex justify-between">
                      <span>Current Price:</span>
                      <Badge variant="secondary">${initialPrice.toFixed(2)}</Badge>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </div>
          )}

          {!isInitialized && <div className="text-center text-muted-foreground">WASM module initializing...</div>}
        </div>
      </CardContent>
    </Card>
  );
};