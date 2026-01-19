"""
示例：在策略仓库中使用 quant-data 客户端
演示如何从其他仓库调用数据层

⚠️ 前提：需要先在策略仓库安装此包
cd /home/niez01/Documents/projects/dev/quant
pip install -e /home/niez01/Documents/projects/dev/quant_data
"""

# ==================== 示例1：基础用法 ====================

from client import QuantDataClient

# 方式A：使用 with 语句（推荐，自动关闭连接）
with QuantDataClient() as client:
    # 获取单只股票数据
    df = client.get_price("000001", start="2024-01-01", end="2024-12-31")
    print(f"获取到 {len(df)} 条数据")
    print(df.head())
    
    # 获取最新价格
    latest_price = client.get_latest_price("000001")
    print(f"最新价: {latest_price}")


# ==================== 示例2：批量处理 ====================

from client import get_client
import pandas as pd

# 使用全局单例（更简洁）
client = get_client()

# 获取股票池
universe = client.get_universe(min_amount=2e7)  # 日成交额 > 2000万
print(f"股票池: {len(universe)} 只")

# 批量获取数据
results = []
for symbol in universe[:10]:  # 示例：只处理前10只
    df = client.get_price(symbol, start="2024-01-01")
    if not df.empty:
        results.append({
            "symbol": symbol,
            "latest_price": df["close"].iloc[-1],
            "avg_price": df["close"].mean()
        })

result_df = pd.DataFrame(results)
print(result_df)


# ==================== 示例3：策略分析 ====================

def analyze_ma_cross(symbol: str, short_period: int = 5, long_period: int = 20):
    """
    MA 交叉策略示例
    """
    client = get_client()
    
    # 获取数据（自动从 DuckDB 查询，毫秒级）
    df = client.get_price(
        symbol=symbol,
        start=(pd.Timestamp.now() - pd.Timedelta(days=60)).strftime("%Y-%m-%d")
    )
    
    if df.empty:
        return None
    
    # 计算均线
    df["ma_short"] = df["close"].rolling(short_period).mean()
    df["ma_long"] = df["close"].rolling(long_period).mean()
    
    # 判断信号
    if df["ma_short"].iloc[-1] > df["ma_long"].iloc[-1]:
        return "BUY"
    else:
        return "SELL"

# 批量分析
signals = []
for symbol in universe[:50]:
    signal = analyze_ma_cross(symbol)
    if signal == "BUY":
        signals.append(symbol)

print(f"买入信号: {signals}")


# ==================== 示例4：兼容 backtrader ====================

import backtrader as bt

class MyStrategy(bt.Strategy):
    def __init__(self):
        self.sma = bt.indicators.SimpleMovingAverage(self.data.close, period=20)
    
    def next(self):
        if self.data.close[0] > self.sma[0]:
            self.buy()


# 获取数据并转换为 backtrader 格式
from client import get_client

client = get_client()
df = client.get_price("000001", start="2024-01-01", end="2024-12-31")

# 转换为 backtrader 数据源
data = bt.feeds.PandasData(dataname=df)

# 运行回测
cerebro = bt.Cerebro()
cerebro.adddata(data)
cerebro.addstrategy(MyStrategy)
cerebro.run()


# ==================== 示例5：高级 SQL 查询 ====================

# 自定义查询
sql = """
SELECT 
    symbol,
    AVG(close) as avg_price,
    MAX(close) as max_price,
    MIN(close) as min_price,
    SUM(amount) / 1e8 as total_amount_yi
FROM v_stock_daily
WHERE trade_date >= '2024-01-01'
GROUP BY symbol
HAVING total_amount_yi > 100
ORDER BY total_amount_yi DESC
LIMIT 20
"""

result = client.query(sql)
print("大市值股票:")
print(result)


# ==================== 示例6：获取 ETF 数据 ====================

# 获取 ETF 数据
etf_df = client.get_etf_price("159920", start="2024-01-01")
print(f"恒生ETF 数据: {len(etf_df)} 条")

# 批量获取多个 ETF
etf_list = ["159920", "513100", "518880"]
etf_data = {}
for etf in etf_list:
    etf_data[etf] = client.get_etf_price(etf, start="2024-01-01")

# 分析 ETF 相关性
import numpy as np
returns = pd.DataFrame({
    code: data["close"].pct_change()
    for code, data in etf_data.items()
}).dropna()

correlation = returns.corr()
print("ETF 相关性矩阵:")
print(correlation)


# ==================== 使用总结 ====================
"""
优势：
1. 一行代码获取数据，无需关心底层实现
2. 自动连接 DuckDB，毫秒级查询
3. 数据更新在后台完成，策略代码无感知
4. 兼容 backtrader、pandas 等常用工具
5. 支持 SQL 高级查询

安装方法：
cd /home/niez01/Documents/projects/dev/quant
pip install -e /home/niez01/Documents/projects/dev/quant_data

然后在策略代码中：
from client import get_client
client = get_client()
df = client.get_price("000001")
"""
