from AlgorithmImports import *

class DataProbe(QCAlgorithm):
    def Initialize(self):
        self.SetStartDate(2024, 2, 1)
        self.SetEndDate(2026, 1, 15)
        self.SetCash(100000)
        self.symbol = self.AddCrypto("BTCUSDT", Resolution.Hour, Market.Bybit).Symbol
        
    def OnData(self, data):
        if self.Time.hour == 0:
            self.Debug(f"Data Check: {self.Time} - Price: {data[self.symbol].Close}")
