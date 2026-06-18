import pandas as pd
from typing import List, Optional
from src.strategies.base import BaseStrategy


class ETFRotationStrategy(BaseStrategy):
    """
    ETF Rotation Strategy

    Rules:
    - Select top 2 ETFs by 20-day return
    - Only if price above 20-day MA
    - Market environment check (indices)
    - Weekly rebalance
    """

    def __init__(self, config: dict = None):
        super().__init__(name="ETF_Rotation", config=config or {})
        self.top_n = self.config.get('top_n', 2)
        self.min_price_above_ma = self.config.get('min_price_above_ma', True)
        self.min_volume = self.config.get('min_volume', 1000000)
        self.max_position = self.config.get('max_position', 0.5)

    def generate_signals(self, df: pd.DataFrame, market_df: pd.DataFrame = None) -> pd.DataFrame:
        """
        Generate ETF rotation signals

        Parameters:
            df: DataFrame with columns: code, trade_date, close, ma20, ma60, return_20, volume, ...
            market_df: Market indices data for environment check

        Returns:
            DataFrame with BUY/SELL signals
        """
        signals = []

        # Get latest data for each ETF
        latest_data = df.sort_values('trade_date').groupby('code').tail(1)

        # Filter by liquidity
        filtered = self.filter_by_liquidity(latest_data, min_volume=self.min_volume)

        # Filter by price above MA20
        if self.min_price_above_ma:
            filtered = filtered[
                (filtered['close'] > filtered['ma20']) |
                (filtered['ma20'].isna())
            ]

        # Rank by 20-day return
        ranked = self.rank_by_return(filtered, 'return_20')

        # Get top N ETFs
        top_etfs = ranked.nsmallest(self.top_n, 'rank')

        # Market environment check
        market_strength = self._check_market_strength(market_df) if market_df is not None else True

        if market_strength:
            # Generate BUY signals for top ETFs
            for idx, row in top_etfs.iterrows():
                code = row['code']
                return_20 = row.get('return_20', 0)
                reason = f"Ranked #{int(row['rank'])}, 20d return: {return_20:.2%}"

                signals.append({
                    'code': code,
                    'signal': 'BUY',
                    'reason': reason,
                    'score': return_20 if return_20 else 0,
                })

            # Generate SELL signals for others
            other_etfs = ranked[~ranked['code'].isin(top_etfs['code'])]
            for idx, row in other_etfs.iterrows():
                code = row['code']
                reason = f"Ranked #{int(row['rank'])}, out of top {self.top_n}"

                signals.append({
                    'code': code,
                    'signal': 'SELL',
                    'reason': reason,
                    'score': 0,
                })
        else:
            # Weak market: SELL all
            for idx, row in filtered.iterrows():
                code = row['code']
                reason = "Market environment weak, reduce positions"

                signals.append({
                    'code': code,
                    'signal': 'SELL',
                    'reason': reason,
                    'score': -1,
                })

        return pd.DataFrame(signals) if signals else pd.DataFrame()

    def _check_market_strength(self, market_df: pd.DataFrame) -> bool:
        """Check if market environment is strong enough to hold positions"""
        if market_df.empty:
            return True

        # Get latest market data
        latest = market_df.sort_values('trade_date').tail(1).iloc[0]

        close = latest.get('close', 0)
        ma20 = latest.get('ma20', 0)
        ma60 = latest.get('ma60', 0)

        # Market is strong if:
        # 1. Close > MA20 (short-term uptrend)
        # 2. Close > MA60 (medium-term uptrend)
        ma20_strong = close > ma20 if ma20 > 0 else True
        ma60_strong = close > ma60 if ma60 > 0 else True

        return ma20_strong and ma60_strong

    @staticmethod
    def rank_by_return(df: pd.DataFrame, return_col: str = 'return_20') -> pd.DataFrame:
        """Rank by return, descending (higher return = lower rank number)"""
        df = df.copy()
        df['rank'] = df[return_col].rank(ascending=False, method='min')
        return df
