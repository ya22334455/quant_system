import pandas as pd
from abc import ABC, abstractmethod
from typing import List, Dict, Optional
from datetime import datetime


class BaseStrategy(ABC):
    """Base class for all strategies"""

    def __init__(self, name: str, config: dict = None):
        self.name = name
        self.config = config or {}

    @abstractmethod
    def generate_signals(self, df: pd.DataFrame, market_df: pd.DataFrame = None) -> pd.DataFrame:
        """
        Generate buy/sell signals

        Parameters:
            df: DataFrame with technical factors
            market_df: Market environment data (indices)

        Returns:
            DataFrame with columns: code, signal, reason, score
        """
        pass

    def validate_signal(self, row: pd.Series) -> bool:
        """Override in subclass to add custom validation"""
        return True

    def _create_signal_df(self, codes: List[str], signal_value: str = None, reason: str = None, score: float = 0) -> pd.DataFrame:
        """Helper to create signal dataframe"""
        return pd.DataFrame({
            'code': codes,
            'signal': [signal_value] * len(codes) if signal_value else [None] * len(codes),
            'reason': [reason] * len(codes) if reason else [None] * len(codes),
            'score': [score] * len(codes),
        })

    @staticmethod
    def get_latest_by_code(df: pd.DataFrame, code: str) -> Optional[pd.Series]:
        """Get latest row for a specific code"""
        data = df[df['code'] == code]
        if data.empty:
            return None
        return data.iloc[-1]

    @staticmethod
    def filter_by_price(df: pd.DataFrame, min_price: float = 0, max_price: float = float('inf')) -> pd.DataFrame:
        """Filter by price range"""
        return df[(df['close'] >= min_price) & (df['close'] <= max_price)]

    @staticmethod
    def filter_by_liquidity(df: pd.DataFrame, min_volume: int = 0, min_amount: float = 0) -> pd.DataFrame:
        """Filter by trading volume and amount"""
        result = df.copy()
        if min_volume > 0:
            result = result[result['volume'] >= min_volume]
        if min_amount > 0:
            result = result[result['amount'] >= min_amount]
        return result

    @staticmethod
    def is_above_ma(price: float, ma: float) -> bool:
        """Check if price is above MA"""
        return price > ma if ma > 0 else False

    @staticmethod
    def is_below_ma(price: float, ma: float) -> bool:
        """Check if price is below MA"""
        return price < ma if ma > 0 else False

    @staticmethod
    def is_break_high(close: float, high_20: float) -> bool:
        """Check if price breaks 20-day high"""
        return close >= high_20 if high_20 > 0 else False

    @staticmethod
    def is_break_low(close: float, low_20: float) -> bool:
        """Check if price breaks 20-day low"""
        return close <= low_20 if low_20 > 0 else False
