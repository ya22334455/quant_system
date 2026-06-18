import pandas as pd
import numpy as np
from typing import Optional


class TechnicalFactors:
    """Calculate technical factors for assets"""

    @staticmethod
    def moving_average(series: pd.Series, period: int) -> pd.Series:
        """Calculate simple moving average"""
        return series.rolling(window=period, min_periods=1).mean()

    @staticmethod
    def exponential_ma(series: pd.Series, period: int) -> pd.Series:
        """Calculate exponential moving average"""
        return series.ewm(span=period, adjust=False).mean()

    @staticmethod
    def calculate_factors(df: pd.DataFrame, periods: list = None) -> pd.DataFrame:
        """
        Calculate all technical factors for a dataframe

        Expected columns: trade_date, code, open, high, low, close, volume, amount
        Default periods: [5, 10, 20, 60]
        """
        if periods is None:
            periods = [5, 10, 20, 60]

        df = df.copy()
        df = df.sort_values('trade_date').reset_index(drop=True)

        # Moving averages
        for period in periods:
            df[f'ma{period}'] = TechnicalFactors.moving_average(df['close'], period)

        # Price returns
        df['return_1'] = df['close'].pct_change()
        df['return_5'] = df['close'].pct_change(5)
        df['return_10'] = df['close'].pct_change(10)
        df['return_20'] = df['close'].pct_change(20)

        # Volume metrics
        df['vol_ma5'] = TechnicalFactors.moving_average(df['volume'], 5)
        df['vol_ma20'] = TechnicalFactors.moving_average(df['volume'], 20)
        df['vol_ratio'] = df['volume'] / df['vol_ma5'].replace(0, 1)

        # Price metrics
        df['high_20'] = df['high'].rolling(20, min_periods=1).max()
        df['low_20'] = df['low'].rolling(20, min_periods=1).min()
        df['break_high_20'] = (df['close'] >= df['high_20']).astype(int)
        df['break_low_20'] = (df['close'] <= df['low_20']).astype(int)

        # Amplitude and volatility
        df['amplitude'] = (df['high'] - df['low']) / df['close']
        df['volatility_20'] = df['return_1'].rolling(20, min_periods=1).std()

        # Price position in 20-day range
        df['position_ratio'] = (df['close'] - df['low_20']) / (df['high_20'] - df['low_20'] + 1e-10)

        # MACD (simplified)
        ema12 = df['close'].ewm(span=12, adjust=False).mean()
        ema26 = df['close'].ewm(span=26, adjust=False).mean()
        df['macd'] = ema12 - ema26
        df['macd_signal'] = df['macd'].ewm(span=9, adjust=False).mean()
        df['macd_diff'] = df['macd'] - df['macd_signal']

        # RSI (Relative Strength Index)
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14, min_periods=1).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14, min_periods=1).mean()
        rs = gain / (loss + 1e-10)
        df['rsi'] = 100 - (100 / (1 + rs))

        # Turnover rate
        if 'amount' in df.columns:
            df['turnover'] = df['amount'] / df['volume'].replace(0, 1) if 'volume' in df.columns else 0

        return df

    @staticmethod
    def calculate_market_strength(market_df: pd.DataFrame) -> dict:
        """
        Calculate market environment strength indicators

        Returns:
            dict with keys: ma20_above, ma60_above, trend_strength, volatility
        """
        if market_df.empty:
            return {'ma20_above': False, 'ma60_above': False, 'trend_strength': 0, 'volatility': 0}

        latest = market_df.iloc[-1]
        ma20 = latest.get('ma20', 0)
        ma60 = latest.get('ma60', 0)
        close = latest.get('close', 0)

        return {
            'ma20_above': close > ma20 if ma20 > 0 else False,
            'ma60_above': close > ma60 if ma60 > 0 else False,
            'trend_strength': (close - ma60) / ma60 * 100 if ma60 > 0 else 0,
            'volatility': latest.get('volatility_20', 0),
        }

    @staticmethod
    def rank_by_return(df: pd.DataFrame, return_col: str = 'return_20') -> pd.DataFrame:
        """Rank assets by return and add rank column"""
        df = df.copy()
        df['rank'] = df[return_col].rank(ascending=False, method='min')
        return df
