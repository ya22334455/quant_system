import pandas as pd
from typing import List, Optional
from src.strategies.base import BaseStrategy


class TrendBreakoutStrategy(BaseStrategy):
    """
    Stock Trend Breakout Strategy

    Buy conditions:
    - Break 20-day high
    - MA5 > MA10 > MA20 (multiple alignment)
    - Volume > 1.5x 20-day avg
    - Above minimum price

    Sell conditions:
    - Break below 10-day MA or 20-day MA
    - Loss > 8%
    - Profit > 20% (take profit)
    """

    def __init__(self, config: dict = None):
        super().__init__(name="Trend_Breakout", config=config or {})
        self.min_price = self.config.get('min_price', 5)
        self.max_price = self.config.get('max_price', 500)
        self.min_vol_ratio = self.config.get('min_vol_ratio', 1.5)
        self.max_loss_pct = self.config.get('max_loss_pct', 0.08)
        self.take_profit_pct = self.config.get('take_profit_pct', 0.20)
        self.min_listing_days = self.config.get('min_listing_days', 365)

    def generate_signals(self, df: pd.DataFrame, market_df: pd.DataFrame = None) -> pd.DataFrame:
        """
        Generate trend breakout signals

        Parameters:
            df: DataFrame with columns: code, trade_date, close, ma5, ma10, ma20, volume, vol_ma20, ...
            market_df: Market indices data for environment check

        Returns:
            DataFrame with BUY/SELL signals
        """
        signals = []

        # Get latest data for each stock
        latest_data = df.sort_values('trade_date').groupby('code').tail(1)

        # Filter by price range
        filtered = self.filter_by_price(latest_data, self.min_price, self.max_price)

        # Market environment check
        market_strength = self._check_market_strength(market_df) if market_df is not None else True

        if market_strength:
            # Generate BUY signals
            buy_candidates = self._find_buy_signals(filtered)
            for idx, row in buy_candidates.iterrows():
                signals.append({
                    'code': row['code'],
                    'signal': 'BUY',
                    'reason': row['buy_reason'],
                    'score': row['score'],
                })

        # Generate SELL signals (applies regardless of market condition)
        sell_candidates = self._find_sell_signals(filtered)
        for idx, row in sell_candidates.iterrows():
            signals.append({
                'code': row['code'],
                'signal': 'SELL',
                'reason': row['sell_reason'],
                'score': -1,
            })

        return pd.DataFrame(signals) if signals else pd.DataFrame()

    def _find_buy_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """Find buy signal candidates"""
        buy_signals = []

        for idx, row in df.iterrows():
            code = row['code']
            close = row.get('close', 0)
            high_20 = row.get('high_20', 0)
            ma5 = row.get('ma5', 0)
            ma10 = row.get('ma10', 0)
            ma20 = row.get('ma20', 0)
            vol_ratio = row.get('vol_ratio', 0)

            conditions = []

            # Condition 1: Break 20-day high
            if self.is_break_high(close, high_20):
                conditions.append('break_high_20')

            # Condition 2: MA alignment (MA5 > MA10 > MA20)
            if ma5 > ma10 > ma20 > 0:
                conditions.append('ma_aligned')

            # Condition 3: Volume expansion
            if vol_ratio >= self.min_vol_ratio:
                conditions.append('vol_expand')

            # Generate buy signal if all conditions met
            if len(conditions) >= 3:
                reason = f"Breakout: {','.join(conditions)}"
                score = sum([
                    (close - ma20) / ma20 if ma20 > 0 else 0,  # Distance from MA20
                    min(vol_ratio - 1, 0.5),  # Volume ratio bonus
                ]) / 2

                buy_signals.append({
                    'code': code,
                    'buy_reason': reason,
                    'score': score,
                })

        return pd.DataFrame(buy_signals) if buy_signals else pd.DataFrame()

    def _find_sell_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """Find sell signal candidates"""
        sell_signals = []

        for idx, row in df.iterrows():
            code = row['code']
            close = row.get('close', 0)
            ma10 = row.get('ma10', 0)
            ma20 = row.get('ma20', 0)

            reasons = []

            # Condition 1: Break below 10-day MA
            if self.is_break_low(close, ma10) and ma10 > 0:
                reasons.append(f"Below MA10 ({close:.2f} < {ma10:.2f})")

            # Condition 2: Break below 20-day MA
            if self.is_break_low(close, ma20) and ma20 > 0:
                reasons.append(f"Below MA20 ({close:.2f} < {ma20:.2f})")

            if reasons:
                sell_signals.append({
                    'code': code,
                    'sell_reason': '; '.join(reasons),
                })

        return pd.DataFrame(sell_signals) if sell_signals else pd.DataFrame()

    def _check_market_strength(self, market_df: pd.DataFrame) -> bool:
        """Check if market environment supports new positions"""
        if market_df.empty:
            return True

        latest = market_df.sort_values('trade_date').tail(1).iloc[0]

        close = latest.get('close', 0)
        ma20 = latest.get('ma20', 0)
        ma60 = latest.get('ma60', 0)

        # Market is strong if main index is above MA20
        ma20_strong = close > ma20 if ma20 > 0 else True

        return ma20_strong
