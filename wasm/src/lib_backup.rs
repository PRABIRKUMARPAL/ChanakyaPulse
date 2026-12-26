use wasm_bindgen::prelude::*;
use serde::{Deserialize, Serialize};
use ta::{
    indicators::{ExponentialMovingAverage, RelativeStrengthIndex, MovingAverageConvergenceDivergence, SimpleMovingAverage},
    Next, 
    DataItem
};
use ndarray::{Array1, Array2};
use rand::prelude::*;
use std::f64;

// Register panic hook for better error messages
#[wasm_bindgen(start)]
pub fn init() {
    console_error_panic_hook::set_once();
}

// Data structures for serialization
#[wasm_bindgen]
#[derive(Serialize, Deserialize, Debug)]
pub struct StockData {
    pub timestamp: Vec<f64>,
    pub open: Vec<f64>,
    pub high: Vec<f64>,
    pub low: Vec<f64>,
    pub close: Vec<f64>,
    pub volume: Vec<f64>,
}

#[wasm_bindgen]
#[derive(Serialize, Deserialize, Debug)]
pub struct TechnicalIndicators {
    pub sma_20: Vec<f64>,
    pub sma_50: Vec<f64>,
    pub ema_12: Vec<f64>,
    pub ema_26: Vec<f64>,
    pub rsi: Vec<f64>,
    pub macd: Vec<f64>,
    pub macd_signal: Vec<f64>,
    pub macd_histogram: Vec<f64>,
    pub bollinger_upper: Vec<f64>,
    pub bollinger_lower: Vec<f64>,
}

#[wasm_bindgen]
#[derive(Serialize, Deserialize, Debug)]
pub struct MonteCarloResult {
    pub paths: Vec<Vec<f64>>,
    pub final_prices: Vec<f64>,
    pub expected_price: f64,
    pub confidence_95: (f64, f64),
    pub probabilities: MonteCarloProbabilities,
}

#[wasm_bindgen]
#[derive(Serialize, Deserialize, Debug)]
pub struct MonteCarloProbabilities {
    pub profit: f64,
    pub loss_10_percent: f64,
    pub gain_10_percent: f64,
    pub gain_25_percent: f64,
}

#[wasm_bindgen]
#[derive(Serialize, Deserialize, Debug)]
pub struct CorrelationMatrix {
    pub symbols: Vec<String>,
    pub matrix: Vec<Vec<f64>>,
    pub highly_correlated: Vec<CorrelatedPair>,
}

#[wasm_bindgen]
#[derive(Serialize, Deserialize, Debug)]
pub struct CorrelatedPair {
    pub symbol_a: String,
    pub symbol_b: String,
    pub correlation: f64,
}


impl StockData {
    #[wasm_bindgen(constructor)]
    pub fn new(
        timestamp: Vec<f64>,
        open: Vec<f64>,
        high: Vec<f64>,
        low: Vec<f64>,
        close: Vec<f64>,
        volume: Vec<f64>,
    ) -> Self {
        Self {
            timestamp,
            open,
            high,
            low,
            close,
            volume,
        }
    }
}

// Technical Analysis Module

pub fn calculate_technical_indicators(data: &StockData) -> Result<JsValue, JsValue> {
    let close_prices = &data.close;
    
    if close_prices.len() < 50 {
        return Err(JsValue::from_str("Insufficient data for technical indicators"));
    }

    let mut indicators = TechnicalIndicators {
        sma_20: vec![],
        sma_50: vec![],
        ema_12: vec![],
        ema_26: vec![],
        rsi: vec![],
        macd: vec![],
        macd_signal: vec![],
        macd_histogram: vec![],
        bollinger_upper: vec![],
        bollinger_lower: vec![],
    };

    // Calculate SMAs
    calculate_sma(close_prices, 20, &mut indicators.sma_20);
    calculate_sma(close_prices, 50, &mut indicators.sma_50);

    // Calculate EMAs
    calculate_ema(close_prices, 12, &mut indicators.ema_12);
    calculate_ema(close_prices, 26, &mut indicators.ema_26);

    // Calculate RSI
    calculate_rsi(close_prices, 14, &mut indicators.rsi);

    // Calculate MACD
    calculate_macd(close_prices, &mut indicators);

    // Calculate Bollinger Bands
    calculate_bollinger_bands(close_prices, 20, &mut indicators);

    serde_wasm_bindgen::to_value(&indicators)
        .map_err(|e| JsValue::from_str(&format!("Serialization error: {}", e)))
}

fn calculate_sma(prices: &[f64], period: usize, result: &mut Vec<f64>) {
    for i in (period - 1)..prices.len() {
        let sum: f64 = prices[i + 1 - period..=i].iter().sum();
        result.push(sum / period as f64);
    }
}

fn calculate_ema(prices: &[f64], period: usize, result: &mut Vec<f64>) {
    let multiplier = 2.0 / (period as f64 + 1.0);
    let mut ema = prices[0];

    result.push(ema);

    for &price in &prices[1..] {
        ema = (price - ema) * multiplier + ema;
        result.push(ema);
    }
}

fn calculate_rsi(prices: &[f64], period: usize, result: &mut Vec<f64>) {
    let mut gains = Vec::new();
    let mut losses = Vec::new();

    // Calculate gains and losses
    for i in 1..prices.len() {
        let change = prices[i] - prices[i - 1];
        gains.push(if change > 0.0 { change } else { 0.0 });
        losses.push(if change < 0.0 { change.abs() } else { 0.0 });
    }

    // Calculate initial averages
    let mut avg_gain: f64 = gains[..period].iter().sum::<f64>() / period as f64;
    let mut avg_loss: f64 = losses[..period].iter().sum::<f64>() / period as f64;

    // First RSI value
    if avg_loss == 0.0 {
        result.push(100.0);
    } else {
        let rs = avg_gain / avg_loss;
        result.push(100.0 - (100.0 / (1.0 + rs)));
    }

    // Calculate subsequent RSI values
    for i in period..gains.len() {
        avg_gain = ((avg_gain * (period - 1) as f64) + gains[i]) / period as f64;
        avg_loss = ((avg_loss * (period - 1) as f64) + losses[i]) / period as f64;

        if avg_loss == 0.0 {
            result.push(100.0);
        } else {
            let rs = avg_gain / avg_loss;
            result.push(100.0 - (100.0 / (1.0 + rs)));
        }
    }
}

fn calculate_macd(prices: &[f64], indicators: &mut TechnicalIndicators) {
    let mut ema_12 = vec![];
    let mut ema_26 = vec![];
    
    calculate_ema(prices, 12, &mut ema_12);
    calculate_ema(prices, 26, &mut ema_26);

    // Calculate MACD line (12-day EMA - 26-day EMA)
    for i in 0..prices.len().min(ema_12.len()).min(ema_26.len()) {
        indicators.macd.push(ema_12[i] - ema_26[i]);
    }

    // Calculate MACD signal line (9-day EMA of MACD line)
    calculate_ema(&indicators.macd, 9, &mut indicators.macd_signal);

    // Calculate MACD histogram
    for i in 0..indicators.macd.len().min(indicators.macd_signal.len()) {
        indicators.macd_histogram.push(indicators.macd[i] - indicators.macd_signal[i]);
    }
}

fn calculate_bollinger_bands(prices: &[f64], period: usize, indicators: &mut TechnicalIndicators) {
    for i in (period - 1)..prices.len() {
        let window = &prices[i + 1 - period..=i];
        let sma: f64 = window.iter().sum::<f64>() / period as f64;
        let variance: f64 = window.iter().map(|&x| (x - sma).powi(2)).sum::<f64>() / period as f64;
        let std_dev = variance.sqrt();

        indicators.bollinger_upper.push(sma + 2.0 * std_dev);
        indicators.bollinger_lower.push(sma - 2.0 * std_dev);
    }
}

// Monte Carlo Simulation Module
#[wasm_bindgen]
pub fn monte_carlo_simulation(
    initial_price: f64,
    mu: f64,      // Expected return
    sigma: f64,   // Volatility
    time_horizon: usize,
    num_simulations: usize,
) -> Result<JsValue, JsValue> {
    let mut rng = thread_rng();
    let mut paths = Vec::with_capacity(num_simulations);
    let mut final_prices = Vec::with_capacity(num_simulations);

    for _ in 0..num_simulations {
        let mut path = Vec::with_capacity(time_horizon);
        let mut price = initial_price;

        for _ in 0..time_horizon {
            // Geometric Brownian Motion
            let drift = mu - 0.5 * sigma.powi(2);
            let shock = sigma * rng.gen::<f64>();
            price *= (drift + shock).exp();
            path.push(price);
        }

        paths.push(path);
        final_prices.push(price);
    }

    // Calculate statistics
    let expected_price = final_prices.iter().sum::<f64>() / num_simulations as f64;
    
    let mut sorted_prices = final_prices.clone();
    sorted_prices.sort_by(|a, b| a.partial_cmp(b).unwrap());
    
    let confidence_95 = (
        sorted_prices[(num_simulations as f64 * 0.025) as usize],
        sorted_prices[(num_simulations as f64 * 0.975) as usize],
    );

    let probabilities = calculate_probabilities(&final_prices, initial_price);

    let result = MonteCarloResult {
        paths,
        final_prices,
        expected_price,
        confidence_95,
        probabilities,
    };

    serde_wasm_bindgen::to_value(&result)
        .map_err(|e| JsValue::from_str(&format!("Serialization error: {}", e)))
}

fn calculate_probabilities(final_prices: &[f64], initial_price: f64) -> MonteCarloProbabilities {
    let total = final_prices.len() as f64;
    
    let profit = final_prices.iter().filter(|&&p| p > initial_price).count() as f64 / total;
    let loss_10_percent = final_prices.iter().filter(|&&p| p <= initial_price * 0.9).count() as f64 / total;
    let gain_10_percent = final_prices.iter().filter(|&&p| p >= initial_price * 1.1).count() as f64 / total;
    let gain_25_percent = final_prices.iter().filter(|&&p| p >= initial_price * 1.25).count() as f64 / total;

    MonteCarloProbabilities {
        profit,
        loss_10_percent,
        gain_10_percent,
        gain_25_percent,
    }
}

// Correlation Analysis Module
#[wasm_bindgen]
pub fn calculate_correlation_matrix(
    symbols: Vec<String>,
    price_data: Vec<Vec<f64>>, // 2D array of price data for each symbol
) -> Result<JsValue, JsValue> {
    if symbols.len() != price_data.len() {
        return Err(JsValue::from_str("Symbols and price data length mismatch"));
    }

    let n = symbols.len();
    let mut matrix = vec![vec![0.0; n]; n];
    let mut highly_correlated = Vec::new();

    // Calculate correlation for each pair
    for i in 0..n {
        for j in i..n {
            if i == j {
                matrix[i][j] = 1.0;
            } else {
                let correlation = pearson_correlation(&price_data[i], &price_data[j]);
                matrix[i][j] = correlation;
                matrix[j][i] = correlation;

                // Track highly correlated pairs
                if correlation.abs() > 0.7 {
                    highly_correlated.push(CorrelatedPair {
                        symbol_a: symbols[i].clone(),
                        symbol_b: symbols[j].clone(),
                        correlation,
                    });
                }
            }
        }
    }

    // Sort by absolute correlation strength
    highly_correlated.sort_by(|a, b| {
        b.correlation.abs()
            .partial_cmp(&a.correlation.abs())
            .unwrap()
    });

    let result = CorrelationMatrix {
        symbols,
        matrix,
        highly_correlated,
    };

    serde_wasm_bindgen::to_value(&result)
        .map_err(|e| JsValue::from_str(&format!("Serialization error: {}", e)))
}

fn pearson_correlation(x: &[f64], y: &[f64]) -> f64 {
    let n = x.len().min(y.len());
    if n == 0 {
        return 0.0;
    }

    let mean_x = x[..n].iter().sum::<f64>() / n as f64;
    let mean_y = y[..n].iter().sum::<f64>() / n as f64;

    let numerator: f64 = x[..n]
        .iter()
        .zip(&y[..n])
        .map(|(&xi, &yi)| (xi - mean_x) * (yi - mean_y))
        .sum();

    let denominator_x: f64 = x[..n].iter().map(|&xi| (xi - mean_x).powi(2)).sum();
    let denominator_y: f64 = y[..n].iter().map(|&yi| (yi - mean_y).powi(2)).sum();

    if denominator_x == 0.0 || denominator_y == 0.0 {
        0.0
    } else {
        numerator / (denominator_x.sqrt() * denominator_y.sqrt())
    }
}

// Portfolio Optimization Module
#[wasm_bindgen]
pub fn optimize_portfolio(
    returns: Vec<Vec<f64>>,    // Historical returns for each asset
    num_portfolios: usize,     // Number of portfolios to generate
) -> Result<JsValue, JsValue> {
    let n_assets = returns.len();
    if n_assets == 0 {
        return Err(JsValue::from_str("No return data provided"));
    }

    let mut rng = thread_rng();
    let mut portfolios = Vec::new();

    for _ in 0..num_portfolios {
        // Generate random weights that sum to 1
        let mut weights: Vec<f64> = (0..n_assets)
            .map(|_| rng.gen::<f64>())
            .collect();
        
        let sum: f64 = weights.iter().sum();
        for weight in &mut weights {
            *weight /= sum;
        }

        // Calculate portfolio statistics
        let (expected_return, volatility, sharpe_ratio) = 
            calculate_portfolio_stats(&weights, &returns);

        portfolios.push(PortfolioResult {
            weights,
            expected_return,
            volatility,
            sharpe_ratio,
        });
    }

    // Find optimal portfolios
    let efficient_frontier = find_efficient_frontier(&portfolios);

    let result = PortfolioOptimizationResult {
        portfolios,
        efficient_frontier,
    };

    serde_wasm_bindgen::to_value(&result)
        .map_err(|e| JsValue::from_str(&format!("Serialization error: {}", e)))
}

#[derive(Serialize, Deserialize, Debug)]
struct PortfolioResult {
    weights: Vec<f64>,
    expected_return: f64,
    volatility: f64,
    sharpe_ratio: f64,
}

#[derive(Serialize, Deserialize, Debug)]
struct PortfolioOptimizationResult {
    portfolios: Vec<PortfolioResult>,
    efficient_frontier: Vec<PortfolioResult>,
}

fn calculate_portfolio_stats(weights: &[f64], returns: &[Vec<f64>]) -> (f64, f64, f64) {
    let n_assets = weights.len();
    let n_periods = returns[0].len();

    // Calculate expected returns
    let mut expected_return = 0.0;
    for i in 0..n_assets {
        let asset_return = returns[i].iter().sum::<f64>() / n_periods as f64;
        expected_return += weights[i] * asset_return;
    }

    // Calculate covariance matrix and portfolio variance
    let mut portfolio_variance = 0.0;
    for i in 0..n_assets {
        for j in 0..n_assets {
            let cov = calculate_covariance(&returns[i], &returns[j]);
            portfolio_variance += weights[i] * weights[j] * cov;
        }
    }

    let volatility = portfolio_variance.sqrt();
    let sharpe_ratio = if volatility > 0.0 { expected_return / volatility } else { 0.0 };

    (expected_return, volatility, sharpe_ratio)
}

fn calculate_covariance(x: &[f64], y: &[f64]) -> f64 {
    let n = x.len().min(y.len());
    if n == 0 {
        return 0.0;
    }

    let mean_x = x[..n].iter().sum::<f64>() / n as f64;
    let mean_y = y[..n].iter().sum::<f64>() / n as f64;

    x[..n]
        .iter()
        .zip(&y[..n])
        .map(|(&xi, &yi)| (xi - mean_x) * (yi - mean_y))
        .sum::<f64>() / n as f64
}

fn find_efficient_frontier(portfolios: &[PortfolioResult]) -> Vec<PortfolioResult> {
    let mut efficient = Vec::new();
    let mut sorted_portfolios = portfolios.to_vec();
    
    // Sort by volatility
    sorted_portfolios.sort_by(|a, b| a.volatility.partial_cmp(&b.volatility).unwrap());

    let mut max_return_so_far = f64::NEG_INFINITY;
    
    for portfolio in sorted_portfolios {
        if portfolio.expected_return > max_return_so_far {
            efficient.push(portfolio);
            max_return_so_far = portfolio.expected_return;
        }
    }

    efficient
}

// Performance benchmarking
#[wasm_bindgen]
pub fn benchmark_operations() -> f64 {
    let start = web_sys::window()
        .unwrap()
        .performance()
        .unwrap()
        .now();

    // Perform some intensive calculation for benchmarking
    let mut result = 0.0;
    for i in 0..1000000 {
        result += (i as f64).sin().cos();
    }

    let end = web_sys::window()
        .unwrap()
        .performance()
        .unwrap()
        .now();

    end - start // Return time in milliseconds
}