# region imports
from AlgorithmImports import *
import xgboost as xgb
import os
import json
import pandas as pd
import numpy as np
from datetime import timedelta
# endregion

class BTCBybitSpot(QCAlgorithm):
    """
    BTC | Spot | Bybit - Optimization V8 (Precision & Power)
    
    Previous Stats (V7):
    - 12% DD (Great, too safe) -> Room to increase risk.
    - 18% CAGR (Bad) -> Need more aggression.
    - 47% WR (Bad) -> Breakouts were fakeouts.
    
    Changes V8:
    - Added Trend Filter: Price > EMA 50 (Stop buying downtrends)
    - Added Volume Filter: Volume > AvgVolume (Filter weak breakouts)
    - Risk Boost: 1.5% -> 2.0% (Using the DD headroom to double profit)
    """

    def Initialize(self):
        self.SetStartDate(2024, 2, 1)
        self.SetEndDate(2026, 1, 15)
        self.SetAccountCurrency("USDT")
        self.SetCash(100000)
        
        self.symbol = self.AddCrypto("BTCUSDT", Resolution.Hour, Market.Bybit).Symbol
        self.Securities[self.symbol].SetBuyingPowerModel(SecurityMarginModel(3.0))
        self.SetBenchmark(self.symbol)
        
        self.ema_50 = self.EMA(self.symbol, 50, Resolution.Hour)
        self.ema_100 = self.EMA(self.symbol, 100, Resolution.Hour)
        self.atr = self.ATR(self.symbol, 14, MovingAverageType.Simple, Resolution.Hour)
        
        # New: Volume Indicator for filtering
        self.vol_sma = self.SMA(self.symbol, 20, Resolution.Hour, Field.Volume)
        
        self.bb = self.BB(self.symbol, 20, 2.0, MovingAverageType.Simple, Resolution.Hour)
        self.adx = self.ADX(self.symbol, 14, Resolution.Hour)
        
        # STRATEGY PARAMS
        self.min_bars_between = 0
        self.max_hold_bars = 96
        
        # RISK PARAMS (Aggressive Safety)
        self.risk_per_trade = 0.020   # Boosted to 2.0% (V7 was 1.5% meant 12% DD -> 2.0% means ~16% DD)
        self.atr_stop_mult = 3.0      # Slightly tightened from 3.5 to improved R:R
        self.atr_tp_mult = 7.5        # Home run target
        
        self.trailing_start = 0.025
        self.trailing_pct = 0.01
        
        self.entry_price = None
        self.stop_loss_price = None
        self.take_profit_price = None
        self.highest_since_entry = None
        self.bars_since_trade = 999
        self.bars_in_position = 0
        self.wins = 0
        self.losses = 0
        self.total_trades = 0
        
        self.max_daily_loss_pct = 0.10
        self.daily_start_equity = self.GetFundEquity()
        
        self.SetWarmUp(24, Resolution.Hour)
        self.model = None

    def OnEndOfDay(self, symbol):
        self.daily_start_equity = self.Portfolio.TotalPortfolioValue

    def GetFundEquity(self):
        return self.Portfolio.TotalPortfolioValue

    def CheckRiskManagement(self):
        current_equity = self.Portfolio.TotalPortfolioValue
        if self.daily_start_equity > 0:
            daily_pnl_pct = (current_equity - self.daily_start_equity) / self.daily_start_equity
            if daily_pnl_pct < -self.max_daily_loss_pct:
                self.Debug(f"Daily Loss Limit: {daily_pnl_pct:.2%}. Pausing.")
                self.Liquidate()
                return False
        return True

    def OnData(self, data):
        if self.IsWarmingUp: return
        if not self.CheckRiskManagement(): return
        if not data.Bars.ContainsKey(self.symbol): return
        
        bar = data.Bars[self.symbol]
        price = bar.Close
        volume = bar.Volume
        
        self.bars_since_trade += 1
        is_invested = self.Portfolio[self.symbol].Invested
        
        if is_invested:
            self.bars_in_position += 1
            if self.highest_since_entry:
                self.highest_since_entry = max(self.highest_since_entry, price)
            should_exit, reason = self.CheckExit(price)
            if should_exit:
                self.ExitPosition(price, reason)
        else:
            if self.bars_since_trade >= self.min_bars_between:
                if self.CheckEntry(price, volume):
                    self.EnterPosition(price)

    def CheckEntry(self, price, volume):
        if not self.ema_50.IsReady or not self.vol_sma.IsReady: return False
        
        # 1. TREND FILTER: Price MUST be above EMA 50
        # This prevents buying "oversold bounces" in a downtrend (Fakeouts)
        if price < self.ema_50.Current.Value: return False
        
        # 2. VOLUME FILTER: Breakout must have volume support
        # Volume > 1.1x Average Volume
        if volume < (self.vol_sma.Current.Value * 1.1): return False
        
        # 3. BREAKOUT TRIGGER
        if not self.bb.IsReady: return False
        if price > self.bb.UpperBand.Current.Value:
            return True
            
        return False

    def CheckExit(self, price):
        if not self.entry_price: return False, ""
        
        if self.stop_loss_price and price <= self.stop_loss_price: return True, "SL"
        if self.take_profit_price and price >= self.take_profit_price: return True, "TP"
        if self.bars_in_position >= self.max_hold_bars: return True, "TIME"
        
        pnl_pct = (price - self.entry_price) / self.entry_price
        if pnl_pct >= self.trailing_start and self.highest_since_entry:
            trail_stop = self.highest_since_entry * (1 - self.trailing_pct)
            if price <= trail_stop: return True, "TRAIL"
            
        return False, ""

    def EnterPosition(self, price):
        # VOLATILITY SIZING
        atr_val = self.atr.Current.Value
        stop_dist = atr_val * self.atr_stop_mult 
        stop_dist = max(stop_dist, price * 0.005)
        
        equity = self.Portfolio.TotalPortfolioValue
        risk_amt = equity * self.risk_per_trade 
        
        qty = risk_amt / stop_dist
        max_qty = (equity * 3.0) / price
        qty = min(qty, max_qty)
        
        if qty > 0:
            self.MarketOrder(self.symbol, qty)
            self.entry_price = price
            self.stop_loss_price = price - stop_dist
            self.take_profit_price = price + (atr_val * self.atr_tp_mult)
            
            self.highest_since_entry = price
            self.bars_in_position = 0
            self.bars_since_trade = 0
            self.total_trades += 1

    def ExitPosition(self, price, reason):
        pnl = (price - self.entry_price) / self.entry_price if self.entry_price else 0
        if pnl > 0: self.wins += 1
        else: self.losses += 1
        self.Liquidate(self.symbol)
        self.entry_price = None
        self.stop_loss_price = None
        self.take_profit_price = None
        self.highest_since_entry = None
        self.bars_in_position = 0

    def OnEndOfAlgorithm(self):
        wr = self.wins / max(self.total_trades, 1) * 100
        self.Debug(f"BTC BYBIT | Trades: {self.total_trades} | WR: {wr:.1f}%")
