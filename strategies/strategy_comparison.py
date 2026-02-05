"""
══════════════════════════════════════════════════════════════════════════════════
STRATEGY COMPARISON TOOL
══════════════════════════════════════════════════════════════════════════════════

Compares all 3 trading strategies and their parameters.
Run this to see a quick overview of all strategies.

Usage:
    python strategy_comparison.py
══════════════════════════════════════════════════════════════════════════════════
"""

import json
from pathlib import Path

def load_config():
    """Load configuration file."""
    config_path = Path(__file__).parent / 'config.json'
    with open(config_path, 'r', encoding='utf-8') as f:
        return json.load(f)

def print_comparison():
    """Print strategy comparison table."""
    config = load_config()
    strategies = config['strategies']
    
    print("\n" + "═" * 90)
    print("  PROFESSIONAL TRADING STRATEGIES - COMPARISON")
    print("═" * 90)
    
    # KPI Targets
    print("\n┌─────────────────────────────────────────────────────────────────────┐")
    print("│                         TARGET KPIs                                  │")
    print("├─────────────────┬───────────┬────────────────────────────────────────┤")
    print("│ Metric          │ Target    │ Description                            │")
    print("├─────────────────┼───────────┼────────────────────────────────────────┤")
    
    for key, kpi in config['kpi_targets'].items():
        value = f"{kpi['value']*100:.0f}%" if key in ['cagr', 'max_drawdown', 'win_rate'] else f"{kpi['value']}"
        print(f"│ {key.upper():15} │ {value:9} │ {kpi['description'][:38]:38} │")
    
    print("└─────────────────┴───────────┴────────────────────────────────────────┘")
    
    # Strategy Overview
    print("\n┌" + "─" * 88 + "┐")
    print("│" + " " * 30 + "STRATEGY OVERVIEW" + " " * 41 + "│")
    print("├────────────────────┬──────────────┬────────────┬───────────────────────────────┤")
    print("│ Strategy           │ Symbol       │ Exchange   │ File                          │")
    print("├────────────────────┼──────────────┼────────────┼───────────────────────────────┤")
    
    for key, strat in strategies.items():
        print(f"│ {strat['name']:18} │ {strat['symbol']:12} │ {strat['exchange']:10} │ {strat['file']:29} │")
    
    print("└────────────────────┴──────────────┴────────────┴───────────────────────────────┘")
    
    # Risk Management Comparison
    print("\n┌" + "─" * 88 + "┐")
    print("│" + " " * 28 + "RISK MANAGEMENT PARAMETERS" + " " * 34 + "│")
    print("├────────────────────┬──────────┬──────────┬───────────────┬───────────────────┤")
    print("│ Strategy           │ TP %     │ SL %     │ Trail Start   │ Trail %           │")
    print("├────────────────────┼──────────┼──────────┼───────────────┼───────────────────┤")
    
    for key, strat in strategies.items():
        rm = strat['parameters']['risk_management']
        print(f"│ {strat['name']:18} │ {rm['take_profit_pct']*100:6.1f}%  │ {rm['stop_loss_pct']*100:6.1f}%  │ "
              f"{rm['trailing_start']*100:11.1f}%  │ {rm['trailing_pct']*100:15.1f}%  │")
    
    print("└────────────────────┴──────────┴──────────┴───────────────┴───────────────────┘")
    
    # Position Sizing Comparison
    print("\n┌" + "─" * 88 + "┐")
    print("│" + " " * 27 + "POSITION SIZING (Strong Trend)" + " " * 30 + "│")
    print("├────────────────────┬─────────────────┬─────────────────┬─────────────────────┤")
    print("│ Strategy           │ Low Vol         │ Med Vol         │ High Vol            │")
    print("├────────────────────┼─────────────────┼─────────────────┼─────────────────────┤")
    
    for key, strat in strategies.items():
        ps = strat['parameters']['position_sizing']
        print(f"│ {strat['name']:18} │ {ps['strong_low_vol']*100:13.0f}%  │ "
              f"{ps['strong_med_vol']*100:13.0f}%  │ {ps['strong_high_vol']*100:17.0f}%  │")
    
    print("└────────────────────┴─────────────────┴─────────────────┴─────────────────────┘")
    
    # Entry Filters Comparison
    print("\n┌" + "─" * 88 + "┐")
    print("│" + " " * 32 + "ENTRY FILTERS" + " " * 43 + "│")
    print("├────────────────────┬─────────────┬─────────────┬────────────────────────────┤")
    print("│ Strategy           │ RSI Range   │ Min ADX     │ Max Hold (hrs)             │")
    print("├────────────────────┼─────────────┼─────────────┼────────────────────────────┤")
    
    for key, strat in strategies.items():
        ef = strat['parameters']['entry_filters']
        tm = strat['parameters']['trade_management']
        rsi_range = f"{ef['rsi_oversold']}-{ef['rsi_overbought']}"
        print(f"│ {strat['name']:18} │ {rsi_range:11} │ {ef['min_adx']:11} │ {tm['max_hold_bars']:26} │")
    
    print("└────────────────────┴─────────────┴─────────────┴────────────────────────────┘")
    
    # Volatility Thresholds
    print("\n┌" + "─" * 88 + "┐")
    print("│" + " " * 29 + "VOLATILITY THRESHOLDS (ATR%)" + " " * 31 + "│")
    print("├────────────────────┬────────────────────────┬────────────────────────────────┤")
    print("│ Strategy           │ Low Vol Threshold      │ High Vol Threshold             │")
    print("├────────────────────┼────────────────────────┼────────────────────────────────┤")
    
    for key, strat in strategies.items():
        vt = strat['parameters']['volatility_thresholds']
        print(f"│ {strat['name']:18} │ < {vt['low']*100:18.1f}%  │ > {vt['high']*100:26.1f}%  │")
    
    print("└────────────────────┴────────────────────────┴────────────────────────────────┘")
    
    # Notes
    print("\n┌" + "─" * 88 + "┐")
    print("│" + " " * 40 + "NOTES" + " " * 43 + "│")
    print("├" + "─" * 88 + "┤")
    
    for key, note in config['notes'].items():
        # Word wrap for notes
        words = note.split()
        lines = []
        current_line = ""
        for word in words:
            if len(current_line) + len(word) + 1 <= 84:
                current_line += word + " "
            else:
                lines.append(current_line.strip())
                current_line = word + " "
        if current_line:
            lines.append(current_line.strip())
        
        print(f"│ • {key.upper()}:")
        for line in lines:
            print(f"│   {line:85} │")
    
    print("└" + "─" * 88 + "┘")
    
    print("\n" + "═" * 90)
    print("  Strategy files located in: strategies/")
    print("  Run backtests with: python run_all_backtests.py")
    print("═" * 90 + "\n")


def print_risk_reward_analysis():
    """Print risk/reward analysis for each strategy."""
    config = load_config()
    strategies = config['strategies']
    
    print("\n" + "═" * 60)
    print("  RISK/REWARD ANALYSIS")
    print("═" * 60)
    
    for key, strat in strategies.items():
        rm = strat['parameters']['risk_management']
        tp = rm['take_profit_pct']
        sl = rm['stop_loss_pct']
        rr_ratio = tp / sl
        
        # Calculate breakeven win rate needed
        be_wr = 1 / (1 + rr_ratio)
        
        print(f"\n  {strat['name']}")
        print("  " + "─" * 40)
        print(f"  Take Profit:        {tp*100:.1f}%")
        print(f"  Stop Loss:          {sl*100:.1f}%")
        print(f"  Risk/Reward Ratio:  1:{rr_ratio:.2f}")
        print(f"  Breakeven Win Rate: {be_wr*100:.1f}%")
        print(f"  Target Win Rate:    60%")
        print(f"  Safety Margin:      {(0.60 - be_wr)*100:.1f}% above breakeven")
    
    print("\n" + "═" * 60)


if __name__ == '__main__':
    print_comparison()
    print_risk_reward_analysis()
