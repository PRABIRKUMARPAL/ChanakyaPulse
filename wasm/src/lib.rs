
use wasm_bindgen::prelude::*;
use serde::{Deserialize, Serialize};
use rand::prelude::*;

// ============================================================
// INITIALIZATION
// ============================================================

#[wasm_bindgen(start)]
pub fn init() {
    console_error_panic_hook::set_once();
}

// ============================================================
// DATA STRUCTURES
// These are internal Rust/Serde structures.
// JavaScript receives them through JsValue serialization.
// ============================================================

#[derive(Serialize, Deserialize, Debug)]
pub struct StockData {
    pub timestamp: Vec<f64>,
    pub open: Vec<f64>,
    pub high: Vec<f64>,
    pub low: Vec<f64>,
    pub close: Vec<f64>,
    pub volume: Vec<f64>,
}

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

#[derive(Serialize, Deserialize, Debug)]
pub struct MonteCarloResult {
    pub paths: Vec<Vec<f64>>,
    pub final_prices: Vec<f64>,
    pub expected_price: f64,
    pub confidence_95: (f64, f64),
    pub probabilities: MonteCarloProbabilities,
}

#[derive(Serialize, Deserialize, Debug)]
pub struct MonteCarloProbabilities {
    pub profit: f64,
    pub loss_10_percent: f64,
    pub gain_10_percent: f64,
    pub gain_25_percent: f64,
}

#[derive(Serialize, Deserialize, Debug)]
pub struct CorrelationMatrix {
    pub symbols: Vec<String>,
    pub matrix: Vec<Vec<f64>>,
    pub highly_correlated: Vec<CorrelatedPair>,
}

#[derive(Serialize, Deserialize, Debug)]
pub struct CorrelatedPair {
    pub symbol_a: String,
    pub symbol_b: String,
    pub correlation: f64,
}

#[derive(Clone, Serialize, Deserialize, Debug)]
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

// ============================================================
// COMMON VALIDATION AND SERIALIZATION
// ============================================================

fn serialize_result<T: Serialize>(value: &T) -> Result<JsValue, JsValue> {
    serde_wasm_bindgen::to_value(value)
        .map_err(|e| JsValue::from_str(&format!("Serialization error: {e}")))
}

fn validate_finite(values: &[f64], name: &str) -> Result<(), JsValue> {
    if values.iter().any(|v| !v.is_finite()) {
        return Err(JsValue::from_str(
            &format!("{name} contains invalid numeric values")
        ));
    }
    Ok(())
}

// ============================================================
// TECHNICAL ANALYSIS
// ============================================================

#[wasm_bindgen]
pub fn calculate_technical_indicators(
    data: JsValue,
) -> Result<JsValue, JsValue> {

    let data: StockData = serde_wasm_bindgen::from_value(data)
        .map_err(|e| JsValue::from_str(
            &format!("Invalid stock data: {e}")
        ))?;

    let close_prices = &data.close;

    if close_prices.len() < 50 {
        return Err(JsValue::from_str(
            "At least 50 closing prices are required"
        ));
    }

    validate_finite(close_prices, "Closing prices")?;

    if close_prices.iter().any(|p| *p <= 0.0) {
        return Err(JsValue::from_str(
            "Closing prices must be positive"
        ));
    }

    let mut indicators = TechnicalIndicators {
        sma_20: Vec::new(),
        sma_50: Vec::new(),
        ema_12: Vec::new(),
        ema_26: Vec::new(),
        rsi: Vec::new(),
        macd: Vec::new(),
        macd_signal: Vec::new(),
        macd_histogram: Vec::new(),
        bollinger_upper: Vec::new(),
        bollinger_lower: Vec::new(),
    };

    calculate_sma(close_prices, 20, &mut indicators.sma_20);
    calculate_sma(close_prices, 50, &mut indicators.sma_50);

    calculate_ema(close_prices, 12, &mut indicators.ema_12);
    calculate_ema(close_prices, 26, &mut indicators.ema_26);

    calculate_rsi(close_prices, 14, &mut indicators.rsi);

    calculate_macd(close_prices, &mut indicators);

    calculate_bollinger_bands(
        close_prices,
        20,
        &mut indicators
    );

    serialize_result(&indicators)
}

fn calculate_sma(
    prices: &[f64],
    period: usize,
    result: &mut Vec<f64>,
) {
    if period == 0 || prices.len() < period {
        return;
    }

    for i in (period - 1)..prices.len() {
        let sum: f64 = prices[i + 1 - period..=i]
            .iter()
            .sum();

        result.push(sum / period as f64);
    }
}

fn calculate_ema(
    prices: &[f64],
    period: usize,
    result: &mut Vec<f64>,
) {
    if period == 0 || prices.is_empty() {
        return;
    }

    let multiplier = 2.0 / (period as f64 + 1.0);
    let mut ema = prices[0];

    result.push(ema);

    for &price in &prices[1..] {
        ema = (price - ema) * multiplier + ema;
        result.push(ema);
    }
}

fn calculate_rsi(
    prices: &[f64],
    period: usize,
    result: &mut Vec<f64>,
) {
    if period == 0 || prices.len() <= period {
        return;
    }

    let mut gains = Vec::new();
    let mut losses = Vec::new();

    for i in 1..prices.len() {
        let change = prices[i] - prices[i - 1];

        gains.push(change.max(0.0));
        losses.push((-change).max(0.0));
    }

    let mut avg_gain =
        gains[..period].iter().sum::<f64>() / period as f64;

    let mut avg_loss =
        losses[..period].iter().sum::<f64>() / period as f64;

    let first_rsi = if avg_loss == 0.0 {
        100.0
    } else {
        let rs = avg_gain / avg_loss;
        100.0 - (100.0 / (1.0 + rs))
    };

    result.push(first_rsi);

    for i in period..gains.len() {
        avg_gain =
            (avg_gain * (period - 1) as f64 + gains[i])
            / period as f64;

        avg_loss =
            (avg_loss * (period - 1) as f64 + losses[i])
            / period as f64;

        let rsi = if avg_loss == 0.0 {
            100.0
        } else {
            let rs = avg_gain / avg_loss;
            100.0 - (100.0 / (1.0 + rs))
        };

        result.push(rsi);
    }
}

fn calculate_macd(
    prices: &[f64],
    indicators: &mut TechnicalIndicators,
) {
    let mut ema_12 = Vec::new();
    let mut ema_26 = Vec::new();

    calculate_ema(prices, 12, &mut ema_12);
    calculate_ema(prices, 26, &mut ema_26);

    for i in 0..prices.len() {
        indicators.macd.push(ema_12[i] - ema_26[i]);
    }

    calculate_ema(
        &indicators.macd,
        9,
        &mut indicators.macd_signal
    );

    for i in 0..indicators.macd.len() {
        indicators.macd_histogram.push(
            indicators.macd[i] - indicators.macd_signal[i]
        );
    }
}

fn calculate_bollinger_bands(
    prices: &[f64],
    period: usize,
    indicators: &mut TechnicalIndicators,
) {
    if period == 0 || prices.len() < period {
        return;
    }

    for i in (period - 1)..prices.len() {
        let window = &prices[i + 1 - period..=i];

        let sma =
            window.iter().sum::<f64>() / period as f64;

        let variance = window
            .iter()
            .map(|&x| (x - sma).powi(2))
            .sum::<f64>() / period as f64;

        let std_dev = variance.sqrt();

        indicators.bollinger_upper.push(sma + 2.0 * std_dev);
        indicators.bollinger_lower.push(sma - 2.0 * std_dev);
    }
}

// ============================================================
// MONTE CARLO SIMULATION
// ============================================================

#[wasm_bindgen]
pub fn monte_carlo_simulation(
    initial_price: f64,
    mu: f64,
    sigma: f64,
    time_horizon: usize,
    num_simulations: usize,
) -> Result<JsValue, JsValue> {

    if !initial_price.is_finite()
        || !mu.is_finite()
        || !sigma.is_finite()
        || initial_price <= 0.0
        || sigma < 0.0
        || time_horizon == 0
        || num_simulations < 40
    {
        return Err(JsValue::from_str(
            "Invalid simulation parameters. Use a positive price, non-negative volatility, positive time horizon and at least 40 simulations."
        ));
    }

    let mut rng = thread_rng();

    let mut paths = Vec::with_capacity(num_simulations);
    let mut final_prices = Vec::with_capacity(num_simulations);

    let drift = mu - 0.5 * sigma.powi(2);

    for _ in 0..num_simulations {
        let mut path = Vec::with_capacity(time_horizon);
        let mut price = initial_price;

        for _ in 0..time_horizon {
            // Box-Muller transformation:
            // Generates a standard normally distributed shock.
            let u1: f64 = rng.gen_range(f64::MIN_POSITIVE..1.0);
            let u2: f64 = rng.gen_range(0.0..1.0);

            let normal = (-2.0 * u1.ln()).sqrt()
                * (2.0 * std::f64::consts::PI * u2).cos();

            price *= (drift + sigma * normal).exp();

            if !price.is_finite() {
                return Err(JsValue::from_str(
                    "Simulation produced an invalid price"
                ));
            }

            path.push(price);
        }

        final_prices.push(price);
        paths.push(path);
    }

    let expected_price =
        final_prices.iter().sum::<f64>() / num_simulations as f64;

    let mut sorted_prices = final_prices.clone();

    sorted_prices.sort_by(|a, b| {
        a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal)
    });

    let lower_index =
        ((num_simulations as f64 * 0.025) as usize)
        .min(num_simulations - 1);

    let upper_index =
        ((num_simulations as f64 * 0.975) as usize)
        .min(num_simulations - 1);

    let confidence_95 = (
        sorted_prices[lower_index],
        sorted_prices[upper_index],
    );

    let probabilities =
        calculate_probabilities(&final_prices, initial_price);

    let result = MonteCarloResult {
        paths,
        final_prices,
        expected_price,
        confidence_95,
        probabilities,
    };

    serialize_result(&result)
}

fn calculate_probabilities(
    final_prices: &[f64],
    initial_price: f64,
) -> MonteCarloProbabilities {

    let total = final_prices.len() as f64;

    let profit = final_prices
        .iter()
        .filter(|&&p| p > initial_price)
        .count() as f64 / total;

    let loss_10_percent = final_prices
        .iter()
        .filter(|&&p| p <= initial_price * 0.9)
        .count() as f64 / total;

    let gain_10_percent = final_prices
        .iter()
        .filter(|&&p| p >= initial_price * 1.1)
        .count() as f64 / total;

    let gain_25_percent = final_prices
        .iter()
        .filter(|&&p| p >= initial_price * 1.25)
        .count() as f64 / total;

    MonteCarloProbabilities {
        profit,
        loss_10_percent,
        gain_10_percent,
        gain_25_percent,
    }
}

// ============================================================
// CORRELATION ANALYSIS
// ============================================================

#[wasm_bindgen]
pub fn calculate_correlation_matrix(
    symbols: JsValue,
    price_data: JsValue,
) -> Result<JsValue, JsValue> {

    let symbols: Vec<String> =
        serde_wasm_bindgen::from_value(symbols)
            .map_err(|e| JsValue::from_str(
                &format!("Invalid symbols: {e}")
            ))?;

    let price_data: Vec<Vec<f64>> =
        serde_wasm_bindgen::from_value(price_data)
            .map_err(|e| JsValue::from_str(
                &format!("Invalid price data: {e}")
            ))?;

    if symbols.is_empty() || symbols.len() != price_data.len() {
        return Err(JsValue::from_str(
            "Symbols and price data must have matching non-empty lengths"
        ));
    }

    let observation_count = price_data[0].len();

    if observation_count < 2 {
        return Err(JsValue::from_str(
            "At least two observations are required per asset"
        ));
    }

    for prices in &price_data {
        if prices.len() != observation_count {
            return Err(JsValue::from_str(
                "All assets must have equal observation counts"
            ));
        }

        validate_finite(prices, "Price data")?;
    }

    let n = symbols.len();

    let mut matrix = vec![vec![0.0; n]; n];
    let mut highly_correlated = Vec::new();

    for i in 0..n {
        for j in i..n {
            if i == j {
                matrix[i][j] = 1.0;
            } else {
                let correlation =
                    pearson_correlation(&price_data[i], &price_data[j]);

                matrix[i][j] = correlation;
                matrix[j][i] = correlation;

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

    highly_correlated.sort_by(|a, b| {
        b.correlation.abs()
            .partial_cmp(&a.correlation.abs())
            .unwrap_or(std::cmp::Ordering::Equal)
    });

    let result = CorrelationMatrix {
        symbols,
        matrix,
        highly_correlated,
    };

    serialize_result(&result)
}

fn pearson_correlation(x: &[f64], y: &[f64]) -> f64 {
    let n = x.len().min(y.len());

    if n < 2 {
        return 0.0;
    }

    let mean_x = x[..n].iter().sum::<f64>() / n as f64;
    let mean_y = y[..n].iter().sum::<f64>() / n as f64;

    let numerator: f64 = x[..n]
        .iter()
        .zip(&y[..n])
        .map(|(&xi, &yi)| (xi - mean_x) * (yi - mean_y))
        .sum();

    let denominator_x: f64 = x[..n]
        .iter()
        .map(|&xi| (xi - mean_x).powi(2))
        .sum();

    let denominator_y: f64 = y[..n]
        .iter()
        .map(|&yi| (yi - mean_y).powi(2))
        .sum();

    if denominator_x <= 0.0 || denominator_y <= 0.0 {
        0.0
    } else {
        numerator / (denominator_x.sqrt() * denominator_y.sqrt())
    }
}

// ============================================================
// PORTFOLIO OPTIMIZATION
// ============================================================

#[wasm_bindgen]
pub fn optimize_portfolio(
    returns: JsValue,
    num_portfolios: usize,
) -> Result<JsValue, JsValue> {

    let returns: Vec<Vec<f64>> =
        serde_wasm_bindgen::from_value(returns)
            .map_err(|e| JsValue::from_str(
                &format!("Invalid portfolio returns: {e}")
            ))?;

    let n_assets = returns.len();

    if n_assets == 0 || num_portfolios == 0 {
        return Err(JsValue::from_str(
            "Assets and portfolio count must be greater than zero"
        ));
    }

    let n_periods = returns[0].len();

    if n_periods < 2 {
        return Err(JsValue::from_str(
            "At least two return observations are required"
        ));
    }

    for asset_returns in &returns {
        if asset_returns.len() != n_periods {
            return Err(JsValue::from_str(
                "All assets must have equal return observations"
            ));
        }

        validate_finite(asset_returns, "Portfolio returns")?;
    }

    let mut rng = thread_rng();
    let mut portfolios = Vec::with_capacity(num_portfolios);

    for _ in 0..num_portfolios {
        let mut weights: Vec<f64> = (0..n_assets)
            .map(|_| rng.gen::<f64>())
            .collect();

        let sum: f64 = weights.iter().sum();

        if sum <= 0.0 {
            return Err(JsValue::from_str(
                "Unable to generate portfolio weights"
            ));
        }

        for weight in &mut weights {
            *weight /= sum;
        }

        let (expected_return, volatility, sharpe_ratio) =
            calculate_portfolio_stats(&weights, &returns);

        portfolios.push(PortfolioResult {
            weights,
            expected_return,
            volatility,
            sharpe_ratio,
        });
    }

    let efficient_frontier =
        find_efficient_frontier(&portfolios);

    let result = PortfolioOptimizationResult {
        portfolios,
        efficient_frontier,
    };

    serialize_result(&result)
}

fn calculate_portfolio_stats(
    weights: &[f64],
    returns: &[Vec<f64>],
) -> (f64, f64, f64) {

    let n_assets = weights.len();
    let n_periods = returns[0].len();

    let mut expected_return = 0.0;

    for i in 0..n_assets {
        let asset_return =
            returns[i].iter().sum::<f64>() / n_periods as f64;

        expected_return += weights[i] * asset_return;
    }

    let mut portfolio_variance = 0.0;

    for i in 0..n_assets {
        for j in 0..n_assets {
            let covariance =
                calculate_covariance(&returns[i], &returns[j]);

            portfolio_variance +=
                weights[i] * weights[j] * covariance;
        }
    }

    let volatility = portfolio_variance.max(0.0).sqrt();

    let sharpe_ratio = if volatility > 0.0 {
        expected_return / volatility
    } else {
        0.0
    };

    (expected_return, volatility, sharpe_ratio)
}

fn calculate_covariance(x: &[f64], y: &[f64]) -> f64 {
    let n = x.len().min(y.len());

    if n < 2 {
        return 0.0;
    }

    let mean_x = x.iter().sum::<f64>() / n as f64;
    let mean_y = y.iter().sum::<f64>() / n as f64;

    x.iter()
        .zip(y.iter())
        .map(|(&xi, &yi)| (xi - mean_x) * (yi - mean_y))
        .sum::<f64>() / (n - 1) as f64
}

fn find_efficient_frontier(
    portfolios: &[PortfolioResult],
) -> Vec<PortfolioResult> {

    let mut efficient = Vec::new();
    let mut sorted_portfolios = portfolios.to_vec();

    sorted_portfolios.sort_by(|a, b| {
        a.volatility.partial_cmp(&b.volatility)
            .unwrap_or(std::cmp::Ordering::Equal)
    });

    let mut max_return_so_far = f64::NEG_INFINITY;

    for portfolio in sorted_portfolios {
        if portfolio.expected_return > max_return_so_far {
            max_return_so_far = portfolio.expected_return;
            efficient.push(portfolio);
        }
    }

    efficient
}

// ============================================================
// PERFORMANCE BENCHMARKING
// ============================================================

#[wasm_bindgen]
pub fn benchmark_operations() -> Result<f64, JsValue> {

    let performance = web_sys::window()
        .ok_or_else(|| JsValue::from_str("Browser window unavailable"))?
        .performance()
        .ok_or_else(|| JsValue::from_str("Performance API unavailable"))?;

    let start = performance.now();

    let mut result = 0.0;

    for i in 0..1_000_000 {
        result += (i as f64).sin().cos();
    }

    // Prevent the compiler from optimizing away the calculation.
    std::hint::black_box(result);

    let end = performance.now();

    Ok(end - start)
}
