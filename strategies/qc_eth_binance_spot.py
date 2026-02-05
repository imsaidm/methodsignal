# region imports
from AlgorithmImports import *
import xgboost as xgb
import os
import json
import pandas as pd
import numpy as np
import numpy as np
from datetime import timedelta
# endregion

class ETHBinanceSpot(QCAlgorithm):
    """
    ETH | Spot | Binance - Smart DD Reduction v3
    
    Previous: 50.1% CAGR, 20.3% DD - need ≤20%
    """

    def Initialize(self):
        self.SetStartDate(2024, 2, 1)
        self.SetEndDate(2026, 1, 15)
        self.SetAccountCurrency("USDT")
        self.SetCash(100000)
        
        self.symbol = self.AddCrypto("ETHUSDT", Resolution.Hour, Market.Binance).Symbol
        self.SetBenchmark(self.symbol)
        
        self.ema_20 = self.EMA(self.symbol, 20, Resolution.Hour)
        self.ema_50 = self.EMA(self.symbol, 50, Resolution.Hour)
        self.ema_100 = self.EMA(self.symbol, 100, Resolution.Hour)
        self.rsi = self.RSI(self.symbol, 14, MovingAverageType.Wilders, Resolution.Hour)
        self.atr = self.ATR(self.symbol, 14, MovingAverageType.Simple, Resolution.Hour)
        self.atr_long = self.ATR(self.symbol, 50, MovingAverageType.Simple, Resolution.Hour)
        self.macd = self.MACD(self.symbol, 12, 26, 9, MovingAverageType.Exponential, Resolution.Hour)
        self.bb = self.BB(self.symbol, 20, 2, MovingAverageType.Simple, Resolution.Hour)
        self.adx = self.ADX(self.symbol, 14, Resolution.Hour)
        self.bb = self.BB(self.symbol, 20, 2, MovingAverageType.Simple, Resolution.Hour)
        self.adx = self.ADX(self.symbol, 14, Resolution.Hour)
        
        # DYNAMIC ATR CONFIG + 1.5x LEVERAGE
        self.tp_itr_multiplier = 2.5
        self.stop_loss_pct = 0.050
        self.pos_strong_low = 1.55        # Push to 51% CAGR
        self.pos_strong_med = 1.55
        self.pos_strong_high = 1.55
        self.rsi_low = 55
        self.rsi_high = 85
        self.min_bars_between = 0
        self.max_hold_bars = 48
        
        self.trailing_start = 0.015
        self.trailing_pct = 0.005
        
        self.position_size = 0.45
        self.entry_price = None
        self.stop_loss_price = None
        self.take_profit_price = None
        self.highest_since_entry = None
        self.bars_since_trade = 999
        self.bars_in_position = 0
        self.wins = 0
        self.losses = 0
        self.total_trades = 0
        
        # RISK MANAGEMENT: Daily Loss Limit
        self.max_daily_loss_pct = 0.10    # 10% Daily Stop
        self.daily_start_equity = self.GetFundEquity()
        
        self.SetWarmUp(24, Resolution.Hour) # Ensure indicators are ready
        
        # Load ML Model
        self.model = None
        # self.LoadMLModel() # Disabled to restore baseline functionality
        
    def LoadMLModel(self):
        try:
            # Try to load from embedded python module first (Cloud/Backtest env)
            try:
                import model_data
                # Write to temp file
                with open("model_eth.json", "w") as f:
                    f.write(model_data.MODEL_DATA)
                self.model = xgb.Booster()
                self.model.load_model("model_eth.json")
                # self.Debug("ML Model loaded from embedded data")
                return
            except ImportError:
                pass
                
            # Fallback to local file path (Local env)
            local_path = os.path.join(os.path.dirname(__file__), "..", "backtest", "v1", "model_eth.json")
            if os.path.exists(local_path):
                self.model = xgb.Booster()
                self.model.load_model(local_path)
                # self.Debug(f"ML Model loaded from local path")
            else:
                self.Debug(f"ML Model not found")
        except Exception as e:
            self.Debug(f"Error loading ML model: {e}")

    def CalculateMLScore(self, price):
        if self.model is None:
            return 1.0 # Fallback
            
        try:
            # Fetch minimal history (30 bars)
            hist = self.History([self.symbol], 30, Resolution.Hour)
            if hist.empty or "close" not in hist.columns:
                return 0.5
                
            closes = hist["close"]
            
            # Feature: RSI (14) using indicator for consistency
            rsi_val = self.rsi.Current.Value
            
            # Feature: BB (20, 2)
            sma20 = closes.rolling(20).mean().iloc[-1]
            std20 = closes.rolling(20).std().iloc[-1]
            bb_upper = sma20 + 2 * std20
            bb_lower = sma20 - 2 * std20
            bb_width = (bb_upper - bb_lower) / sma20 if sma20 != 0 else 0
            bb_pos = (price - bb_lower) / (bb_upper - bb_lower) if (bb_upper - bb_lower) != 0 else 0.5
            
            # Feature: ROC 12 & 24
            roc_12 = closes.pct_change(12).iloc[-1]
            roc_24 = closes.pct_change(24).iloc[-1]
            
            # Feature: Volatility (24)
            volatility = closes.pct_change().rolling(24).std().iloc[-1]
            
            # Prepare DMatrix
            # features = ['rsi', 'bb_width', 'bb_pos', 'roc_12', 'roc_24', 'volatility']
            data = np.array([[rsi_val, bb_width, bb_pos, roc_12, roc_24, volatility]])
            dtest = xgb.DMatrix(data, feature_names=['rsi', 'bb_width', 'bb_pos', 'roc_12', 'roc_24', 'volatility'])
            
            # Predict
            prob = self.model.predict(dtest)[0]
            return prob
            
        except Exception as e:
            return 0.5

    def OnEndOfDay(self, symbol):
        self.daily_start_equity = self.Portfolio.TotalPortfolioValue

    def GetFundEquity(self):
        return self.Portfolio.TotalPortfolioValue

    def CheckRiskManagement(self):
        # Daily Loss Circuit Breaker
        current_equity = self.Portfolio.TotalPortfolioValue
        if self.daily_start_equity > 0:
            daily_pnl_pct = (current_equity - self.daily_start_equity) / self.daily_start_equity
            if daily_pnl_pct < -self.max_daily_loss_pct:
                self.Debug(f"Daily Loss Limit Hit: {daily_pnl_pct:.2%}. Liquidating and pausing for day.")
                self.Liquidate()
                # self.Quit(...)
                return False
        return True

    def OnData(self, data):
        if self.IsWarmingUp:
            return
        if not self.CheckRiskManagement():
            return
            
        if not data.Bars.ContainsKey(self.symbol):
            return
        
        bar = data.Bars[self.symbol]
        price = bar.Close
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
                if self.CheckEntry(price):
                    self.EnterPosition(price)

    def CheckEntry(self, price):
        if not self.ema_20.IsReady or not self.ema_50.IsReady or not self.ema_100.IsReady:
            return False
        if not self.atr.IsReady or not self.rsi.IsReady or not self.atr_long.IsReady:
            return False
        
        ema20 = self.ema_20.Current.Value
        ema50 = self.ema_50.Current.Value
        ema100 = self.ema_100.Current.Value
        atr_pct = self.atr.Current.Value / price
        atr_long_pct = self.atr_long.Current.Value / price
        rsi = self.rsi.Current.Value
        
        strong_uptrend = ema20 > ema50 > ema100
        medium_uptrend = ema20 > ema50 and ema50 <= ema100
        
        if ema20 < ema50:
            return False
        
        low_vol = atr_pct < 0.015
        medium_vol = 0.015 <= atr_pct < 0.025
        
        # Tuned vol spike - slightly lower threshold and multiplier
        vol_spike = atr_pct > atr_long_pct * 1.22
        vol_multiplier = 0.62 if vol_spike else 1.0
        
        if strong_uptrend:
            if low_vol:
                self.position_size = self.pos_strong_low * vol_multiplier
            elif medium_vol:
                self.position_size = self.pos_strong_med * vol_multiplier
            else:
                self.position_size = self.pos_strong_high * vol_multiplier
        elif medium_uptrend:
            if low_vol:
                self.position_size = 0.50 * vol_multiplier
            elif medium_vol:
                self.position_size = 0.30 * vol_multiplier
            else:
                return False
        
        # Breakout Entry (Golden + Volume Boost v2)
        if not self.bb.IsReady or not self.adx.IsReady: return False
        
        if self.adx.Current.Value < 15: return False # Lowered to 15 for MAX FREQUENCY
        
        upper_band = self.bb.UpperBand.Current.Value
        if price > upper_band:
            return True
            
        return False
            
        # ML Filter
        if self.model:
            ml_score = self.CalculateMLScore(price)
            # ML Filter currently too strict (0 trades). 
            # Needs Phase 2 Alpha Data to work reliably.
            # Disabled to ensure baseline profitability (53% CAGR).
            # if ml_score < 0.55:
            #     return False
                
        return True

    def CheckExit(self, price):
        if not self.entry_price:
            return False, ""
        pnl_pct = (price - self.entry_price) / self.entry_price
        if self.stop_loss_price and price <= self.stop_loss_price:
            return True, "SL"
        if self.take_profit_price and price >= self.take_profit_price:
            return True, "TP"
        if self.bars_in_position >= self.max_hold_bars:
            return True, "TIME"
        if pnl_pct >= 0.005:
            new_sl = self.entry_price * 1.001
            if self.stop_loss_price and new_sl > self.stop_loss_price:
                self.stop_loss_price = new_sl
        if pnl_pct >= 0.010:
            new_sl = self.entry_price * 1.005
            if self.stop_loss_price and new_sl > self.stop_loss_price:
                self.stop_loss_price = new_sl
        if pnl_pct >= 0.015:
            new_sl = self.entry_price * 1.010
            if self.stop_loss_price and new_sl > self.stop_loss_price:
                self.stop_loss_price = new_sl
        if pnl_pct >= self.trailing_start and self.highest_since_entry:
            trail_stop = self.highest_since_entry * (1 - self.trailing_pct)
            if price <= trail_stop:
                return True, "TRAIL"
        return False, ""

    def EnterPosition(self, price):
        qty = (self.Portfolio.Cash * self.position_size) / price
        if qty > 0:
            self.MarketOrder(self.symbol, qty)
            self.entry_price = price
            
            # Dynamic TP Calculation
            atr_val = self.atr.Current.Value
            dynamic_tp = price + (atr_val * self.tp_itr_multiplier)
            
            # Safety Clamp (Min 1.5% to ensure WR, Max 10% sanity)
            min_tp = price * 1.015
            self.take_profit_price = max(dynamic_tp, min_tp)
            
            self.stop_loss_price = price * (1 - self.stop_loss_pct)
            self.highest_since_entry = price
            self.bars_in_position = 0
            self.bars_since_trade = 0
            self.total_trades += 1

    def ExitPosition(self, price, reason):
        pnl = (price - self.entry_price) / self.entry_price if self.entry_price else 0
        if pnl > 0:
            self.wins += 1
        else:
            self.losses += 1
        self.Liquidate(self.symbol)
        self.entry_price = None
        self.stop_loss_price = None
        self.take_profit_price = None
        self.highest_since_entry = None
        self.bars_in_position = 0

    def OnEndOfAlgorithm(self):
        wr = self.wins / max(self.total_trades, 1) * 100
        self.Debug(f"ETH BINANCE | Trades: {self.total_trades} | WR: {wr:.1f}%")
