# 使用手册

> 完整的 quant_data 使用指南

## 目录

1. [快速开始](#快速开始)
2. [数据查询](#数据查询)
3. [数据更新](#数据更新)
4. [Dashboard](#dashboard)
5. [技术指标](#技术指标)
6. [备份管理](#备份管理)

---

## 快速开始

### 安装

```bash
cd /home/niez01/Documents/projects/dev/quant_data
pip install -e .
```

### 基础查询

```python
from client import get_client

# 获取客户端
client = get_client()

# 查询股票日线数据（前复权）
df = client.get_price("600839", "20260101", "20260118")
print(df.head())

# 获取最新价格
price = client.get_latest_price("600839")
print(f"最新价格: {price}")
```

## 数据查询

### 1. 股票数据

```python
from client import get_client

client = get_client()

# 单只股票
df = client.get_price(
    symbol="600839",
    start="20260101",
    end="20260118"
)

# 批量查询
symbols = ["600839", "600036", "600519"]
dfs = {sym: client.get_price(sym, "20260101", "20260118") for sym in symbols}
```

### 2. ETF 数据

```python
# 查询 ETF
df_etf = client.get_etf_price("159920", "20260101", "20260118")
```

### 3. 股票池

```python
# 获取流动性股票池（日成交额 > 2000万）
universe = client.get_universe(min_amount=2e7)
print(f"符合条件: {len(universe)} 只")
```

### 4. SQL 查询（高级）

```python
# 自定义 SQL 查询
sql = """
SELECT 
    symbol, trade_date, close, volume
FROM v_stock_daily
WHERE trade_date >= '2026-01-01'
  AND volume > 1000000
ORDER BY volume DESC
LIMIT 100
"""

df = client.query(sql)
```

### 5. 数据格式

返回的 DataFrame 格式：

```
Index: DatetimeIndex (trade_date)
Columns: 
  - open: float (开盘价)
  - high: float (最高价)
  - low: float (最低价)
  - close: float (收盘价，前复权)
  - volume: float (成交量)
  - amount: float (成交额)
```

**特点**：
- ✅ 数据已前复权
- ✅ 索引为 DatetimeIndex
- ✅ 兼容 Backtrader/Pandas

## 数据更新

### 日常更新（增量）

```bash
cd /home/niez01/Documents/projects/dev/quant_data

# 激活环境
conda activate backtrader
export PYTHONPATH="/home/niez01/Documents/projects/dev/quant/quant"

# 更新股票数据（增量，只处理最近1-2个月）
python scripts/update_offline_data.py

# 更新 ETF 数据
python scripts/update_etf_data.py
```

**特点**：
- 自动解压新文件
- 自动应用复权因子
- 自动去重
- 自动同步只读副本
- 发送飞书通知（可选）

### 全量更新

```bash
# 全量扫描和更新（首次或修复数据时）
python scripts/update_offline_data.py --full
```

### 定时任务

```bash
# 编辑 crontab
crontab -e

# 每天收盘后更新（周一到周五）
0 18 * * 1-5 cd /home/niez01/Documents/projects/dev/quant_data && /home/niez01/anaconda3/envs/backtrader/bin/python scripts/update_offline_data.py >> logs/update.log 2>&1
```

## Dashboard

### 启动 Dashboard

```bash
cd /home/niez01/Documents/projects/dev/quant_data
conda activate backtrader
export PYTHONPATH="/home/niez01/Documents/projects/dev/quant/quant"

streamlit run dashboard/app.py
```

访问：http://localhost:8501

### 功能

1. **K线图查询**
   - 股票/ETF 日线数据
   - 可视化 K 线图
   - 动态止损线（基于 ATR）

2. **技术指标**
   - ATR（平均真实波幅）
   - ADX（平均趋向指数）
   - +DI / -DI
   - 可调参数（周期、止损倍数）

3. **数据统计**
   - 数据范围
   - 股票数量
   - 数据完整性

### 并发查询

✅ Dashboard 和其他程序可同时运行，无锁冲突

**原理**：客户端使用只读副本 `master_readonly.duckdb`，与主库隔离

## 技术指标

### ATR 和 ADX

```python
from core.indicators import calculate_atr, calculate_adx, calculate_stop_loss_lines

# 假设 df 是查询到的数据
df = client.get_price("600839", "20260101", "20260118")

# 计算 ATR（周期14）
df['atr'] = calculate_atr(df, period=14)

# 计算 ADX 和 DI
df['adx'], df['plus_di'], df['minus_di'] = calculate_adx(df, period=14)

# 计算止损线（k=2 表示 2倍ATR）
df['upper_stop'], df['lower_stop'] = calculate_stop_loss_lines(df, atr_period=14, k=2)

print(df[['close', 'atr', 'adx', 'upper_stop', 'lower_stop']].tail())
```

### 使用场景

- **ATR**：衡量市场波动率，用于设置止损位
- **ADX**：判断趋势强度（> 25 为强趋势）
- **+DI/-DI**：判断趋势方向

详细说明：[technical_indicators_guide.md](technical_indicators_guide.md)

## 备份管理

### 创建只读副本

```bash
# 创建只读副本（供并发查询使用）
python scripts/backup_database.py --action replica
```

### 完整备份

```bash
# 备份数据库（保留7天）
python scripts/backup_database.py --action backup --keep-days 7

# 自定义备份目录
python scripts/backup_database.py --action backup --backup-dir /path/to/backups
```

### 验证数据库

```bash
# 验证主库和副本
python scripts/backup_database.py --action verify
```

### 定期备份

```bash
# 每周日凌晨3点备份
0 3 * * 0 cd /home/niez01/Documents/projects/dev/quant_data && /home/niez01/anaconda3/envs/backtrader/bin/python scripts/backup_database.py --action backup --keep-days 30 >> logs/backup.log 2>&1
```

## 高级用法

### Context Manager

```python
from client import QuantDataClient

# 使用 with 语句自动管理连接
with QuantDataClient() as client:
    df = client.get_price("600839", "20260101", "20260118")
    print(df.head())
# 连接自动关闭
```

### Backtrader 集成

```python
import backtrader as bt
from client import get_client

class MyStrategy(bt.Strategy):
    def __init__(self):
        self.sma = bt.indicators.SimpleMovingAverage(self.data.close, period=20)
    
    def next(self):
        if self.data.close[0] > self.sma[0]:
            self.buy()

# 获取数据
client = get_client()
df = client.get_price("600839", "20250101", "20260118")

# 转换为 Backtrader 格式
data = bt.feeds.PandasData(dataname=df)

# 运行回测
cerebro = bt.Cerebro()
cerebro.adddata(data)
cerebro.addstrategy(MyStrategy)
cerebro.run()
```

## 数据目录结构

```
data/
├── master.duckdb              # 主数据库（写入）
├── master_readonly.duckdb     # 只读副本（查询）
├── backups/                   # 备份目录
│   └── master_20260118_*.duckdb
└── warehouse/                 # Parquet 数据仓库
    ├── stock_daily/           # 股票日线
    │   ├── year=2024/
    │   ├── year=2025/
    │   └── year=2026/
    └── etf_daily/             # ETF 日线
```

## 常见用例

### 1. 获取最近N天数据

```python
from datetime import datetime, timedelta

client = get_client()

end_date = datetime.now().strftime("%Y%m%d")
start_date = (datetime.now() - timedelta(days=30)).strftime("%Y%m%d")

df = client.get_price("600839", start_date, end_date)
```

### 2. 计算收益率

```python
df = client.get_price("600839", "20260101", "20260118")
df['returns'] = df['close'].pct_change()
df['cum_returns'] = (1 + df['returns']).cumprod() - 1

print(f"累计收益率: {df['cum_returns'].iloc[-1]:.2%}")
```

### 3. 多因子数据准备

```python
symbols = ["600839", "600036", "600519"]
start, end = "20260101", "20260118"

# 批量获取
data = {}
for symbol in symbols:
    df = client.get_price(symbol, start, end)
    if not df.empty:
        # 计算因子
        df['ma5'] = df['close'].rolling(5).mean()
        df['ma20'] = df['close'].rolling(20).mean()
        df['volume_ma'] = df['volume'].rolling(5).mean()
        data[symbol] = df

# 合并为面板数据
import pandas as pd
panel = pd.concat(data, names=['symbol', 'date'])
```

## 性能说明

| 操作 | 响应时间 |
|------|----------|
| 单只股票查询 | < 50ms |
| 批量查询（10只） | < 200ms |
| SQL 复杂查询 | < 500ms |
| 数据更新（增量） | 1-2分钟 |
| 数据更新（全量） | 5-10分钟 |

## 注意事项

1. **数据复权**
   - 所有价格数据已前复权
   - 适合做技术分析和回测
   - 不要混用前复权和后复权数据

2. **并发查询**
   - 客户端自动使用只读副本
   - 支持多进程/多线程并发
   - Dashboard 和策略可同时运行

3. **数据完整性**
   - 每次更新自动去重
   - 保留最新数据（keep="last"）
   - 验证数据质量（价格跳跃、缺失值）

4. **内存管理**
   - 大批量查询建议分批
   - 使用 SQL 过滤减少数据量
   - 及时关闭连接（使用 with 语句）

## 相关文档

- [跨仓库使用](cross_repo_usage.md) - 在其他项目中调用
- [技术指标指南](technical_indicators_guide.md) - ATR/ADX详解
- [运维手册](OPERATIONS.md) - 日常维护
- [故障排查](TROUBLESHOOTING.md) - 常见问题

---

**需要帮助？**
- 查看 [常见问题](TROUBLESHOOTING.md)
- 查看 [历史文档](archive/) 了解已解决的问题
