import numpy as np
import pandas as pd
import itertools

def generate_market_data(days=730, volatility=0.04, trend_strength=0.0005):
    """Generates synthetic hourly data mimicking Crypto specifics."""
    np.random.seed(42)
    hours = days * 24
    
    # Random Walk with Drift (Trend)
    returns = np.random.normal(trend_strength/24, volatility/np.sqrt(24), hours)
    price = 100 * np.exp(np.cumsum(returns))
    
    # Create DataFrame
    df = pd.DataFrame({'close': price})
    
    # Indicators
    df['ema_20'] = df['close'].ewm(span=20, adjust=False).mean()
    df['ema_50'] = df['close'].ewm(span=50, adjust=False).mean()
    df['ema_100'] = df['close'].ewm(span=100, adjust=False).mean()
    
    # Fast RSI calc
    delta = df['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df['rsi'] = 100 - (100 / (1 + rs))
    
    # ADX Approximation (Trend Strength)
    df['adx'] = abs(df['close'].pct_change(14)) * 1000 # Simplified proxy
    
    # BB
    df['bb_upper'] = df['close'].rolling(20).mean() + 2 * df['close'].rolling(20).std()
    
    return df.dropna()

def backtest_strategy(df, params):
    """
    Fast logic simulation.
    Params: (tp, sl, rsi_limit, adx_min, logic_type)
    """
    tp, sl, rsi_limit, adx_min, logic_type = params
    
    position = 0
    entry_price = 0
    balance = 1000.0
    wins = 0
    losses = 0
    max_bal = 1000.0
    min_bal = 1000.0
    
    closes = df['close'].values
    rsis = df['rsi'].values
    adxs = df['adx'].values
    bb_uppers = df['bb_upper'].values
    
    # Iterate (Vectorizing fully is hard with state, using numba loop logic equivalent)
    for i in range(len(closes)):
        price = closes[i]
        
        if position == 0:
            # Entry Logic
            entry_signal = False
            
            if logic_type == "breakout":
                # Price > BB Upper & ADX > min
                if price > bb_uppers[i] and adxs[i] > adx_min:
                    entry_signal = True
            elif logic_type == "trend_dip":
                # RSI < limit & ADX > min
                if rsis[i] < rsi_limit and adxs[i] > adx_min:
                    entry_signal = True
            
            if entry_signal:
                position = balance / price
                entry_price = price
                
        elif position > 0:
            # Exit Logic
            pnl_pct = (price - entry_price) / entry_price
            
            exit_signal = False
            if pnl_pct >= tp:
                balance = position * price * 0.999 # Fee
                wins += 1
                exit_signal = True
            elif pnl_pct <= -sl:
                balance = position * price * 0.999 # Fee
                losses += 1
                exit_signal = True
                
            if exit_signal:
                position = 0
                max_bal = max(max_bal, balance)
                min_bal = min(min_bal, balance)
                if balance < 100: break # Bust
                
    total_trades = wins + losses
    if total_trades == 0: return 0, 0, 0, 0
    
    wr = wins / total_trades
    cagr = (balance / 1000) ** (1/2) - 1
    dd = (max_bal - min_bal) / max_bal if max_bal > 0 else 0
    
    # Score: WR weight, CAGR weight, DD penalty
    score = (wr * 2) + (cagr * 1) - (dd * 3)
    if wr < 0.60: score -= 1.0 # Heavy penalty for missing WR
    if cagr < 0.50: score -= 0.5
    
    return wr, cagr, dd, score

def run_grid_search():
    print("Generating Synthetic Market Data...")
    df = generate_market_data()
    
    # Parameter Grid
    p_tp = [0.015, 0.020, 0.025, 0.030, 0.040]
    p_sl = [0.015, 0.020, 0.030, 0.050]
    p_rsi = [30, 40, 50, 60]
    p_adx = [15, 25, 30]
    p_logic = ["breakout", "trend_dip"]
    
    combinations = list(itertools.product(p_tp, p_sl, p_rsi, p_adx, p_logic))
    print(f"Testing {len(combinations)} combinations...")
    
    results = []
    
    for params in combinations:
        wr, cagr, dd, score = backtest_strategy(df, params)
        if wr > 0.55: # Optimization threshold
            results.append({
                "params": params,
                "WR": wr,
                "CAGR": cagr,
                "DD": dd,
                "Score": score
            })
            
    # Sort by Score
    sorted_results = sorted(results, key=lambda x: x['Score'], reverse=True)
    
    print("\nTOP 5 CONFIGURATIONS:")
    print(f"{'Logic':<12} {'TP':<6} {'SL':<6} {'RSI':<4} {'ADX':<4} | {'WR':<6} {'CAGR':<6} {'DD':<6}")
    print("-" * 65)
    
    for res in sorted_results[:5]:
        p = res['params']
        print(f"{p[4]:<12} {p[0]:<6.3f} {p[1]:<6.3f} {p[2]:<4} {p[3]:<4} | {res['WR']:<6.2%} {res['CAGR']:<6.1%} {res['DD']:<6.1%}")

if __name__ == "__main__":
    run_grid_search()
