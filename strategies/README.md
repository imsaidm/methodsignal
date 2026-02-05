# Professional Trading Strategies

## Overview

This folder contains 3 professional algorithmic trading strategies optimized for spot cryptocurrency trading on Binance and Bybit exchanges.

```
strategies/
├── qc_eth_binance_spot.py    # ETH | Spot | Binance
├── qc_btc_bybit_spot.py      # BTC | Spot | Bybit
├── qc_eth_bybit_spot.py      # ETH | Spot | Bybit
├── run_all_backtests.py      # Unified backtest runner
└── README.md                 # This file
```

## Target KPIs

All strategies are designed to achieve the following minimum performance targets:

| Metric | Target | Description |
|--------|--------|-------------|
| **CAGR** | ≥50% | Compound Annual Growth Rate |
| **Max Drawdown** | ≤20% | Maximum peak-to-trough decline |
| **Sharpe Ratio** | ≥1.4 | Risk-adjusted return (excess return / std dev) |
| **Sortino Ratio** | ≥2.5 | Downside risk-adjusted return |
| **Win Rate** | ≥60% | Percentage of profitable trades |

---

## Strategy Details

### 1. ETH | Spot | Binance (`qc_eth_binance_spot.py`)

**Class Name:** `ETHBinanceSpot`

**Key Features:**
- Multi-timeframe EMA cascade trend detection (12, 20, 50, 100, 200)
- Regime-based position sizing (volatility + trend strength)
- Progressive profit protection with trailing stops
- ADX trend strength filter
- Bollinger Band mean reversion zones

**Parameters:**
```python
Take Profit:       2.8%
Stop Loss:         1.5%
Trailing Start:    1.2%
Trailing %:        0.5%
Max Position:      92% (strong trend + low vol)
Min Position:      25% (weak trend)
Max Hold Time:     24 hours
RSI Range:         32-68
Min ADX:           18
```

---

### 2. BTC | Spot | Bybit (`qc_btc_bybit_spot.py`)

**Class Name:** `BTCBybitSpot`

**Key Features:**
- BTC-optimized longer EMA periods (9, 21, 55, 100, 200)
- Volume-weighted momentum confirmation
- Consecutive loss protection (reduces size after losses)
- Price action analysis (higher lows pattern)
- Wider stops for BTC's higher volatility

**Parameters:**
```python
Take Profit:       3.2%
Stop Loss:         1.8%
Trailing Start:    1.5%
Trailing %:        0.6%
Max Position:      88% (strong trend + low vol)
Max Hold Time:     36 hours
RSI Range:         30-72
Min ADX:           20
Min Volume Ratio:  70%
```

---

### 3. ETH | Spot | Bybit (`qc_eth_bybit_spot.py`)

**Class Name:** `ETHBybitSpot`

**Key Features:**
- Bybit fee structure optimization
- Stochastic oscillator for overbought/oversold
- Multi-confirmation entry system (≥3 confirmations required)
- Trade history tracking with profit factor calculation
- Higher low price structure validation

**Parameters:**
```python
Take Profit:       3.0%
Stop Loss:         1.6%
Trailing Start:    1.3%
Trailing %:        0.5%
Max Position:      90% (strong trend + low vol)
Max Hold Time:     28 hours
RSI Range:         31-69
Min ADX:           18
Min Volume Ratio:  65%
```

---

## Strategy Logic

### Entry Conditions

All strategies use a multi-confirmation entry system:

1. **Trend Regime Check**
   - Strong Uptrend: EMA20 > EMA50 > EMA100
   - Medium Uptrend: EMA20 > EMA50
   - Reject entries in downtrend (EMA20 < EMA50)

2. **Volatility Regime Check**
   - Low volatility: ATR% < threshold
   - Medium volatility: within range
   - High volatility: reduced position or skip

3. **Entry Filters**
   - ADX > minimum (trend strength)
   - RSI within range (not extreme)
   - MACD histogram not deeply negative
   - Price near EMA20 (not overextended)
   - Bollinger Band position not at extremes

### Exit Conditions

1. **Primary Exits**
   - Stop Loss hit
   - Take Profit hit
   - Max hold time reached

2. **Smart Profit Protection**
   - Progressive stop adjustment as profit grows
   - Breakeven move at +0.5%
   - Lock profits at +1.0%, +1.5%, +2.0%

3. **Trailing Stop**
   - Activates after reaching trailing_start threshold
   - Trails by trailing_pct from highest price

4. **Technical Exits**
   - RSI extreme readings
   - EMA death cross (while in profit)
   - MACD bearish crossover

---

## Position Sizing Matrix

| Trend | Volatility | Position Size |
|-------|------------|---------------|
| Strong ↑ | Low | 88-92% |
| Strong ↑ | Medium | 60-65% |
| Strong ↑ | High | 32-35% |
| Medium ↑ | Low | 48-50% |
| Medium ↑ | Medium | 28-30% |
| Medium ↑ | High | **SKIP** |
| Weak/Down | Any | **SKIP** |

---

## Running Backtests

### Prerequisites

1. QuantConnect account with API access
2. Python 3.8+
3. Required packages: `requests`

### Setup

```powershell
# Set environment variables
$env:QC_USER_ID = "your_user_id"
$env:QC_API_TOKEN = "your_api_token"
```

### Usage

```powershell
# Run all strategies
python run_all_backtests.py

# Run specific strategy
python run_all_backtests.py --strategy eth_binance

# Run multiple strategies
python run_all_backtests.py --strategy btc_bybit eth_bybit

# Run in parallel (faster)
python run_all_backtests.py --parallel

# List available strategies
python run_all_backtests.py --list
```

### Output

Results are saved to JSON with format:
```
backtest_results_YYYYMMDD_HHMMSS.json
```

---

## Live Trading Setup

### Binance

```python
self.SetBrokerageModel(BrokerageName.Binance, AccountType.Cash)
self.symbol = self.AddCrypto("ETHUSDT", Resolution.Hour, Market.Binance).Symbol
```

### Bybit

```python
self.SetBrokerageModel(BrokerageName.Bybit, AccountType.Cash)
self.symbol = self.AddCrypto("BTCUSDT", Resolution.Hour, Market.Bybit).Symbol
```

### API Key Setup

**Binance:**
1. Go to API Management in Binance
2. Create API key with "Enable Spot & Margin Trading"
3. Restrict to IP addresses

**Bybit:**
1. Go to API in Bybit account
2. Create API key with "Read-Write" permissions
3. Enable "API Transaction" and "Unified Trading"

---

## Performance Optimization Tips

1. **Backtesting Period**
   - Use at least 1-2 years of data
   - Include both bull and bear markets
   - Test with different start dates

2. **Parameter Optimization**
   - Use walk-forward optimization
   - Don't over-optimize (avoid curve fitting)
   - Validate on out-of-sample data

3. **Risk Management**
   - Never risk more than 2% per trade
   - Use position sizing matrix
   - Monitor consecutive losses

4. **Live Trading**
   - Start with paper trading
   - Scale up gradually
   - Monitor execution quality

---

## Troubleshooting

### Common Issues

1. **"Market.Bybit not found"**
   - Ensure QuantConnect supports Bybit
   - Update LEAN packages

2. **"Insufficient data"**
   - Extend warmup period
   - Check data availability for symbol

3. **"API rate limit"**
   - Add delays between API calls
   - Use batch operations where possible

### Debug Mode

Enable detailed logging in strategy:
```python
self.SetWarmUp(250, Resolution.Hour)
self.Debug("Strategy initialized")
```

---

## Disclaimer

These strategies are for educational purposes only. Past performance does not guarantee future results. Always:
- Test thoroughly before live trading
- Use proper risk management
- Never invest more than you can afford to lose
- Understand that cryptocurrency markets are highly volatile

---

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0.0 | 2026-01-21 | Initial release with 3 strategies |

---

## Contact

For questions or improvements, please create an issue in the repository.
