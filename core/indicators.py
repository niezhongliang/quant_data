"""
技术指标计算模块
提供常用的技术分析指标计算
"""
import pandas as pd
import numpy as np
from typing import Tuple, Optional


def calculate_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """
    计算 ATR (Average True Range - 平均真实波幅)
    
    Args:
        df: DataFrame，需包含 high, low, close 列
        period: ATR 周期，默认14
        
    Returns:
        ATR Series
    """
    if df.empty or len(df) < 2:
        return pd.Series([np.nan] * len(df), index=df.index)
    
    df = df.copy()
    
    # 计算 True Range
    df['h-l'] = df['high'] - df['low']
    df['h-pc'] = abs(df['high'] - df['close'].shift(1))
    df['l-pc'] = abs(df['low'] - df['close'].shift(1))
    
    df['tr'] = df[['h-l', 'h-pc', 'l-pc']].max(axis=1)
    
    # 计算 ATR (使用 EMA 平滑)
    atr = df['tr'].ewm(span=period, adjust=False).mean()
    
    return atr


def calculate_adx(df: pd.DataFrame, period: int = 14) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """
    计算 ADX (Average Directional Index - 平均趋向指标)
    
    Args:
        df: DataFrame，需包含 high, low, close 列
        period: ADX 周期，默认14
        
    Returns:
        (ADX, +DI, -DI) 三个 Series
    """
    if df.empty or len(df) < period + 1:
        nan_series = pd.Series([np.nan] * len(df), index=df.index)
        return nan_series, nan_series, nan_series
    
    df = df.copy()
    
    # 计算 +DM 和 -DM
    df['high_diff'] = df['high'] - df['high'].shift(1)
    df['low_diff'] = df['low'].shift(1) - df['low']
    
    df['plus_dm'] = np.where(
        (df['high_diff'] > df['low_diff']) & (df['high_diff'] > 0),
        df['high_diff'],
        0
    )
    
    df['minus_dm'] = np.where(
        (df['low_diff'] > df['high_diff']) & (df['low_diff'] > 0),
        df['low_diff'],
        0
    )
    
    # 计算 ATR
    atr = calculate_atr(df, period)
    
    # 平滑 DM
    plus_dm_smooth = df['plus_dm'].ewm(span=period, adjust=False).mean()
    minus_dm_smooth = df['minus_dm'].ewm(span=period, adjust=False).mean()
    
    # 计算 +DI 和 -DI
    plus_di = 100 * plus_dm_smooth / atr
    minus_di = 100 * minus_dm_smooth / atr
    
    # 计算 DX
    dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di)
    
    # 计算 ADX
    adx = dx.ewm(span=period, adjust=False).mean()
    
    return adx, plus_di, minus_di


def calculate_ma(series: pd.Series, period: int = 20) -> pd.Series:
    """
    计算简单移动平均线
    
    Args:
        series: 数据序列
        period: 周期
        
    Returns:
        MA Series
    """
    return series.rolling(window=period).mean()


def calculate_ema(series: pd.Series, period: int = 12) -> pd.Series:
    """
    计算指数移动平均线
    
    Args:
        series: 数据序列
        period: 周期
        
    Returns:
        EMA Series
    """
    return series.ewm(span=period, adjust=False).mean()


def calculate_bollinger_bands(
    series: pd.Series, 
    period: int = 20, 
    std_multiplier: float = 2.0
) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """
    计算布林带
    
    Args:
        series: 数据序列（通常是收盘价）
        period: 周期，默认20
        std_multiplier: 标准差倍数，默认2.0
        
    Returns:
        (上轨, 中轨, 下轨)
    """
    middle = series.rolling(window=period).mean()
    std = series.rolling(window=period).std()
    
    upper = middle + (std * std_multiplier)
    lower = middle - (std * std_multiplier)
    
    return upper, middle, lower


def calculate_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """
    计算 RSI (Relative Strength Index - 相对强弱指标)
    
    Args:
        series: 数据序列（通常是收盘价）
        period: 周期，默认14
        
    Returns:
        RSI Series
    """
    delta = series.diff()
    
    gain = delta.where(delta > 0, 0)
    loss = -delta.where(delta < 0, 0)
    
    avg_gain = gain.ewm(span=period, adjust=False).mean()
    avg_loss = loss.ewm(span=period, adjust=False).mean()
    
    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    
    return rsi


def calculate_macd(
    series: pd.Series,
    fast_period: int = 12,
    slow_period: int = 26,
    signal_period: int = 9
) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """
    计算 MACD (Moving Average Convergence Divergence)
    
    Args:
        series: 数据序列（通常是收盘价）
        fast_period: 快线周期，默认12
        slow_period: 慢线周期，默认26
        signal_period: 信号线周期，默认9
        
    Returns:
        (MACD, Signal, Histogram)
    """
    ema_fast = series.ewm(span=fast_period, adjust=False).mean()
    ema_slow = series.ewm(span=slow_period, adjust=False).mean()
    
    macd = ema_fast - ema_slow
    signal = macd.ewm(span=signal_period, adjust=False).mean()
    histogram = macd - signal
    
    return macd, signal, histogram


def calculate_stop_loss_lines(
    df: pd.DataFrame,
    atr_multiplier: float = 2.0,
    atr_period: int = 14,
    entry_price: float = None
) -> Tuple[pd.Series, pd.Series]:
    """
    计算基于 ATR 的止损线
    
    Args:
        df: DataFrame，需包含 high, low, close 列
        atr_multiplier: ATR 倍数，默认2.0
        atr_period: ATR 周期，默认14
        entry_price: 买入价格，如果提供则基于买入价计算固定止损线，否则基于收盘价动态计算
        
    Returns:
        (上止损线, 下止损线)
    """
    atr = calculate_atr(df, atr_period)
    
    if entry_price is not None:
        # 基于买入价的固定止损线
        upper_stop = pd.Series([entry_price + (atr_multiplier * atr.iloc[-1])] * len(df), index=df.index)
        lower_stop = pd.Series([entry_price - (atr_multiplier * atr.iloc[-1])] * len(df), index=df.index)
    else:
        # 基于收盘价的动态止损线
        upper_stop = df['close'] + (atr_multiplier * atr)
        lower_stop = df['close'] - (atr_multiplier * atr)
    
    return upper_stop, lower_stop


def calculate_atr_with_history(
    df_full: pd.DataFrame,
    df_display: pd.DataFrame,
    period: int = 14
) -> pd.Series:
    """
    使用完整历史数据计算ATR，但只返回显示区间的结果
    
    Args:
        df_full: 完整的历史数据（用于准确计算ATR）
        df_display: 要显示的数据区间
        period: ATR周期
        
    Returns:
        显示区间的ATR Series
    """
    # 使用完整数据计算ATR
    atr_full = calculate_atr(df_full, period)
    
    # 只返回显示区间的ATR
    if 'trade_date' in df_display.columns:
        return atr_full[atr_full.index.isin(df_display['trade_date'])]
    else:
        return atr_full.loc[df_display.index]


def calculate_adx_with_history(
    df_full: pd.DataFrame,
    df_display: pd.DataFrame,
    period: int = 14
) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """
    使用完整历史数据计算ADX，但只返回显示区间的结果
    
    Args:
        df_full: 完整的历史数据（用于准确计算ADX）
        df_display: 要显示的数据区间
        period: ADX周期
        
    Returns:
        显示区间的(ADX, +DI, -DI)
    """
    # 使用完整数据计算ADX
    adx_full, plus_di_full, minus_di_full = calculate_adx(df_full, period)
    
    # 只返回显示区间的结果
    if 'trade_date' in df_display.columns:
        mask = adx_full.index.isin(df_display['trade_date'])
        return adx_full[mask], plus_di_full[mask], minus_di_full[mask]
    else:
        return (
            adx_full.loc[df_display.index],
            plus_di_full.loc[df_display.index],
            minus_di_full.loc[df_display.index]
        )
