import pandas as pd
import numpy as np
from typing import Dict, Tuple


class PerformanceMetrics:
    """Calculate performance metrics for backtest results"""

    @staticmethod
    def calculate_all_metrics(daily_values: pd.DataFrame, config: dict = None) -> Dict:
        """
        Calculate all performance metrics

        Parameters:
            daily_values: DataFrame with columns [date, portfolio_value]
            config: Configuration dict

        Returns:
            Dictionary with all metrics
        """
        config = config or {}
        trading_days_per_year = config.get('trading_days_per_year', 252)

        if daily_values.empty or len(daily_values) < 2:
            return {}

        # Calculate basic returns
        daily_values = daily_values.copy()
        daily_values['return'] = daily_values['portfolio_value'].pct_change()
        daily_values['cumulative_return'] = (1 + daily_values['return']).cumprod() - 1

        initial_value = daily_values['portfolio_value'].iloc[0]
        final_value = daily_values['portfolio_value'].iloc[-1]
        total_return = (final_value - initial_value) / initial_value

        days = len(daily_values)
        years = days / trading_days_per_year

        metrics = {
            # Basic metrics
            'total_return': total_return,
            'annualized_return': (1 + total_return) ** (1 / years) - 1 if years > 0 else 0,
            'days': days,
            'years': years,

            # Volatility
            'daily_volatility': daily_values['return'].std(),
            'annualized_volatility': daily_values['return'].std() * np.sqrt(trading_days_per_year),

            # Max drawdown
            'max_drawdown': PerformanceMetrics.calculate_max_drawdown(daily_values['portfolio_value']),

            # Sharpe ratio (assuming 0% risk-free rate)
            'sharpe_ratio': PerformanceMetrics.calculate_sharpe_ratio(
                daily_values['return'],
                trading_days_per_year,
                risk_free_rate=0.0
            ),

            # Sortino ratio
            'sortino_ratio': PerformanceMetrics.calculate_sortino_ratio(
                daily_values['return'],
                trading_days_per_year,
                target_return=0.0
            ),

            # Calmar ratio
            'calmar_ratio': PerformanceMetrics.calculate_calmar_ratio(
                total_return,
                years,
                PerformanceMetrics.calculate_max_drawdown(daily_values['portfolio_value'])
            ),

            # Win rate and profit factor
            'win_days': (daily_values['return'] > 0).sum(),
            'lose_days': (daily_values['return'] < 0).sum(),
            'win_rate': (daily_values['return'] > 0).sum() / len(daily_values),

            # Recovery factor
            'total_profit': final_value - initial_value,
        }

        return metrics

    @staticmethod
    def calculate_max_drawdown(values: pd.Series) -> float:
        """Calculate maximum drawdown"""
        cummax = values.expanding().max()
        drawdown = (values - cummax) / cummax
        return drawdown.min()

    @staticmethod
    def calculate_sharpe_ratio(returns: pd.Series, trading_days_per_year: int = 252, risk_free_rate: float = 0.0) -> float:
        """Calculate Sharpe ratio"""
        excess_returns = returns - (risk_free_rate / trading_days_per_year)
        daily_sharpe = excess_returns.mean() / excess_returns.std() if excess_returns.std() > 0 else 0
        return daily_sharpe * np.sqrt(trading_days_per_year)

    @staticmethod
    def calculate_sortino_ratio(returns: pd.Series, trading_days_per_year: int = 252, target_return: float = 0.0) -> float:
        """Calculate Sortino ratio (penalizes downside volatility only)"""
        excess_returns = returns - (target_return / trading_days_per_year)

        # Downside deviation
        downside_returns = excess_returns[excess_returns < 0]
        downside_std = downside_returns.std() if len(downside_returns) > 0 else 0

        if downside_std > 0:
            daily_sortino = excess_returns.mean() / downside_std
            return daily_sortino * np.sqrt(trading_days_per_year)
        else:
            return 0

    @staticmethod
    def calculate_calmar_ratio(total_return: float, years: float, max_drawdown: float) -> float:
        """Calculate Calmar ratio (annualized return / max drawdown)"""
        if max_drawdown >= 0 or years == 0:
            return 0

        annual_return = (1 + total_return) ** (1 / years) - 1 if total_return > -1 else -1
        return annual_return / abs(max_drawdown)

    @staticmethod
    def calculate_recovery_factor(total_profit: float, max_drawdown_amount: float) -> float:
        """Calculate recovery factor (total profit / max drawdown)"""
        if max_drawdown_amount == 0:
            return 0
        return total_profit / abs(max_drawdown_amount)

    @staticmethod
    def format_metrics(metrics: Dict) -> str:
        """Format metrics for display"""
        lines = []
        lines.append("=" * 70)
        lines.append("BACKTEST PERFORMANCE METRICS")
        lines.append("=" * 70)

        lines.append("\n[Return Metrics]")
        lines.append(f"  Total Return:          {metrics.get('total_return', 0)*100:>10.2f}%")
        lines.append(f"  Annualized Return:     {metrics.get('annualized_return', 0)*100:>10.2f}%")

        lines.append("\n[Risk Metrics]")
        lines.append(f"  Daily Volatility:      {metrics.get('daily_volatility', 0)*100:>10.2f}%")
        lines.append(f"  Annualized Volatility: {metrics.get('annualized_volatility', 0)*100:>10.2f}%")
        lines.append(f"  Max Drawdown:          {metrics.get('max_drawdown', 0)*100:>10.2f}%")

        lines.append("\n[Risk-Adjusted Metrics]")
        lines.append(f"  Sharpe Ratio:          {metrics.get('sharpe_ratio', 0):>10.2f}")
        lines.append(f"  Sortino Ratio:         {metrics.get('sortino_ratio', 0):>10.2f}")
        lines.append(f"  Calmar Ratio:          {metrics.get('calmar_ratio', 0):>10.2f}")

        lines.append("\n[Win Rate]")
        lines.append(f"  Win Days:              {metrics.get('win_days', 0):>10.0f}")
        lines.append(f"  Lose Days:             {metrics.get('lose_days', 0):>10.0f}")
        lines.append(f"  Win Rate:              {metrics.get('win_rate', 0)*100:>10.2f}%")

        lines.append("\n[Period]")
        lines.append(f"  Trading Days:          {metrics.get('days', 0):>10.0f}")
        lines.append(f"  Years:                 {metrics.get('years', 0):>10.2f}")

        lines.append("=" * 70)

        return "\n".join(lines)
