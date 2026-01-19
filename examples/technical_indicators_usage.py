"""
技术指标使用示例
演示如何在策略中使用 ATR/ADX 指标和止损线
"""
from client import get_client
from core.indicators import (
    calculate_atr,
    calculate_adx,
    calculate_stop_loss_lines,
    calculate_ma
)
import pandas as pd


def example_1_basic_indicators():
    """示例1：基础指标计算"""
    print("=" * 60)
    print("示例1：计算基础技术指标")
    print("=" * 60)
    
    client = get_client()
    df = client.get_price("000001", start="2024-01-01")
    
    # 计算 ATR
    df['atr'] = calculate_atr(df, period=14)
    
    # 计算 ADX
    df['adx'], df['plus_di'], df['minus_di'] = calculate_adx(df, period=14)
    
    # 显示最新值
    latest = df.iloc[-1]
    print(f"\n000001 最新数据 ({latest['trade_date'].strftime('%Y-%m-%d')}):")
    print(f"  收盘价: {latest['close']:.2f}")
    print(f"  ATR(14): {latest['atr']:.2f}")
    print(f"  ADX(14): {latest['adx']:.1f}")
    print(f"  +DI: {latest['plus_di']:.1f}")
    print(f"  -DI: {latest['minus_di']:.1f}")
    
    # 趋势判断
    if latest['adx'] > 40:
        trend_strength = "强趋势"
    elif latest['adx'] > 20:
        trend_strength = "中等趋势"
    else:
        trend_strength = "无趋势/震荡"
    
    direction = "上涨" if latest['plus_di'] > latest['minus_di'] else "下跌"
    
    print(f"\n趋势分析:")
    print(f"  趋势强度: {trend_strength}")
    print(f"  趋势方向: {direction}")


def example_2_stop_loss():
    """示例2：计算止损线"""
    print("\n" + "=" * 60)
    print("示例2：计算动态止损线")
    print("=" * 60)
    
    client = get_client()
    df = client.get_price("603058", start="2025-01-01")
    
    # 计算不同倍数的止损线
    for k in [1.5, 2.0, 2.5, 3.0]:
        upper, lower = calculate_stop_loss_lines(df, atr_multiplier=k, atr_period=14)
        
        df[f'upper_stop_{k}'] = upper
        df[f'lower_stop_{k}'] = lower
    
    # 显示最新止损线
    latest = df.iloc[-1]
    print(f"\n603058 最新收盘价: {latest['close']:.2f}")
    print(f"\n不同倍数的止损线:")
    
    for k in [1.5, 2.0, 2.5, 3.0]:
        lower = latest[f'lower_stop_{k}']
        upper = latest[f'upper_stop_{k}']
        
        long_stop_pct = abs(latest['close'] - lower) / latest['close'] * 100
        short_stop_pct = abs(upper - latest['close']) / latest['close'] * 100
        
        print(f"\n  k = {k}:")
        print(f"    做多止损: {lower:.2f} (距离 {long_stop_pct:.2f}%)")
        print(f"    做空止损: {upper:.2f} (距离 {short_stop_pct:.2f}%)")


def example_3_trend_screening():
    """示例3：筛选强趋势股票"""
    print("\n" + "=" * 60)
    print("示例3：批量筛选强趋势股票")
    print("=" * 60)
    
    client = get_client()
    
    # 获取股票池
    universe = client.get_universe(min_amount=5e7)  # 日成交额 > 5000万
    print(f"\n股票池规模: {len(universe)} 只")
    
    strong_trend_stocks = []
    
    # 批量分析
    for i, symbol in enumerate(universe[:50], 1):  # 只分析前50只作为示例
        if i % 10 == 0:
            print(f"处理进度: {i}/50")
        
        df = client.get_price(symbol)
        
        if df.empty or len(df) < 20:
            continue
        
        # 计算指标
        df['adx'], df['plus_di'], df['minus_di'] = calculate_adx(df, period=14)
        df['atr'] = calculate_atr(df, period=14)
        
        latest = df.iloc[-1]
        
        # 筛选条件：强趋势且上涨
        if latest['adx'] > 40 and latest['plus_di'] > latest['minus_di']:
            # 计算止损线
            upper, lower = calculate_stop_loss_lines(df, atr_multiplier=2.0)
            
            strong_trend_stocks.append({
                'symbol': symbol,
                'close': latest['close'],
                'adx': latest['adx'],
                'atr': latest['atr'],
                'long_stop': lower.iloc[-1],
                'stop_pct': abs(latest['close'] - lower.iloc[-1]) / latest['close'] * 100
            })
    
    # 按 ADX 排序
    strong_trend_stocks.sort(key=lambda x: x['adx'], reverse=True)
    
    print(f"\n发现 {len(strong_trend_stocks)} 只强趋势上涨股票:")
    print("\n代码     收盘价    ADX    ATR    止损位   止损距离")
    print("-" * 60)
    
    for stock in strong_trend_stocks[:10]:  # 显示前10只
        print(f"{stock['symbol']}  {stock['close']:7.2f}  {stock['adx']:5.1f}  "
              f"{stock['atr']:5.2f}  {stock['long_stop']:7.2f}  {stock['stop_pct']:5.2f}%")


def example_4_volatility_analysis():
    """示例4：波动率分析"""
    print("\n" + "=" * 60)
    print("示例4：波动率分析与动态止损")
    print("=" * 60)
    
    client = get_client()
    df = client.get_price("000001", start="2024-01-01")
    
    # 计算 ATR
    df['atr'] = calculate_atr(df, period=14)
    
    # 计算平均 ATR
    avg_atr = df['atr'].mean()
    latest_atr = df['atr'].iloc[-1]
    
    print(f"\n000001 波动率分析:")
    print(f"  平均 ATR: {avg_atr:.2f}")
    print(f"  最新 ATR: {latest_atr:.2f}")
    
    # 波动率状态
    volatility_ratio = latest_atr / avg_atr
    
    if volatility_ratio > 1.5:
        volatility_state = "极高波动"
        recommended_k = 3.0
    elif volatility_ratio > 1.2:
        volatility_state = "高波动"
        recommended_k = 2.5
    elif volatility_ratio < 0.8:
        volatility_state = "低波动"
        recommended_k = 1.5
    else:
        volatility_state = "正常波动"
        recommended_k = 2.0
    
    print(f"  波动率比率: {volatility_ratio:.2f}")
    print(f"  波动率状态: {volatility_state}")
    print(f"  建议止损倍数: k = {recommended_k}")
    
    # 使用建议倍数计算止损
    upper, lower = calculate_stop_loss_lines(df, atr_multiplier=recommended_k)
    
    latest_close = df['close'].iloc[-1]
    print(f"\n建议止损设置 (k={recommended_k}):")
    print(f"  当前价格: {latest_close:.2f}")
    print(f"  做多止损: {lower.iloc[-1]:.2f}")
    print(f"  做空止损: {upper.iloc[-1]:.2f}")


def example_5_backtest_with_atr_stop():
    """示例5：使用 ATR 止损的简单回测"""
    print("\n" + "=" * 60)
    print("示例5：ATR 动态止损回测示例")
    print("=" * 60)
    
    client = get_client()
    df = client.get_price("000001", start="2024-01-01")
    
    # 计算指标
    df['adx'], df['plus_di'], df['minus_di'] = calculate_adx(df, period=14)
    df['ma20'] = calculate_ma(df['close'], period=20)
    
    # 计算止损线 (k=2.0)
    upper, lower = calculate_stop_loss_lines(df, atr_multiplier=2.0)
    df['stop_loss'] = lower
    
    # 简单策略：价格突破MA20做多，ATR止损
    position = 0  # 0=空仓, 1=持仓
    entry_price = 0
    stop_price = 0
    trades = []
    
    for i in range(20, len(df)):
        current = df.iloc[i]
        prev = df.iloc[i-1]
        
        # 入场信号：收盘价突破MA20，且ADX>20
        if position == 0:
            if current['close'] > current['ma20'] and current['adx'] > 20:
                position = 1
                entry_price = current['close']
                stop_price = current['stop_loss']
                print(f"\n开多: {current['trade_date'].strftime('%Y-%m-%d')}")
                print(f"  入场价: {entry_price:.2f}")
                print(f"  止损价: {stop_price:.2f}")
        
        # 出场信号：跌破止损线
        elif position == 1:
            if current['low'] <= stop_price:
                position = 0
                exit_price = stop_price
                pnl = (exit_price - entry_price) / entry_price * 100
                
                trades.append({
                    'entry_date': df.iloc[i-1]['trade_date'],
                    'entry_price': entry_price,
                    'exit_date': current['trade_date'],
                    'exit_price': exit_price,
                    'pnl_pct': pnl
                })
                
                print(f"\n止损出场: {current['trade_date'].strftime('%Y-%m-%d')}")
                print(f"  出场价: {exit_price:.2f}")
                print(f"  盈亏: {pnl:+.2f}%")
            else:
                # 更新移动止损（可选）
                stop_price = max(stop_price, current['stop_loss'])
    
    # 统计
    if trades:
        print("\n" + "=" * 60)
        print("回测统计:")
        print(f"  交易次数: {len(trades)}")
        
        win_trades = [t for t in trades if t['pnl_pct'] > 0]
        print(f"  盈利次数: {len(win_trades)}")
        print(f"  胜率: {len(win_trades)/len(trades)*100:.1f}%")
        
        avg_pnl = sum(t['pnl_pct'] for t in trades) / len(trades)
        print(f"  平均盈亏: {avg_pnl:+.2f}%")


def main():
    """运行所有示例"""
    print("\n" + "=" * 60)
    print("技术指标使用示例")
    print("=" * 60)
    
    # 运行各个示例
    example_1_basic_indicators()
    example_2_stop_loss()
    example_3_trend_screening()
    example_4_volatility_analysis()
    example_5_backtest_with_atr_stop()
    
    print("\n" + "=" * 60)
    print("所有示例运行完毕!")
    print("=" * 60)


if __name__ == "__main__":
    main()
