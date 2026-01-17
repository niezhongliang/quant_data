# 跨仓库调用指南

## 🎯 目标

让 `/home/niez01/Documents/projects/dev/quant` 仓库能够方便地调用数据层接口，实现：
- ✅ 数据更新与策略开发解耦
- ✅ 统一的数据查询接口
- ✅ 自动连接 DuckDB（无需关心底层实现）
- ✅ 兼容 backtrader 使用习惯

---

## 📦 方式1：本地开发模式（推荐）

### 1. 安装数据包到策略仓库

```bash
# 在策略仓库中安装数据包（开发模式）
cd /home/niez01/Documents/projects/dev/quant
pip install -e /home/niez01/Documents/projects/dev/data
```

**优点**：
- ✅ 代码修改立即生效
- ✅ 无需重复安装
- ✅ 便于调试

### 2. 在策略代码中使用

```python
# 方式A：导入客户端
from quant_data.client import QuantDataClient

with QuantDataClient() as client:
    # 获取股票数据
    df = client.get_price("000001", start="2024-01-01", end="2024-12-31")
    
    # 获取 ETF 数据
    etf_df = client.get_etf_price("159920", start="2024-01-01")
    
    # 获取股票池
    universe = client.get_universe(min_amount=2e7)
    
    # 获取最新价格
    price = client.get_latest_price("000001")

# 方式B：使用全局单例（更简洁）
from quant_data.client import get_client

client = get_client()
df = client.get_price("000001")
```

### 3. 在你的 find_trend_reversal.py 中使用

```python
# /home/niez01/Documents/projects/dev/quant/quant/scripts/ana/find_trend_reversal.py

from quant_data.client import QuantDataClient
import pandas as pd

def analyze_trend_reversal(symbols: list, lookback: int = 60):
    """
    分析趋势反转信号
    """
    with QuantDataClient() as client:
        results = []
        
        for symbol in symbols:
            # 获取数据（自动从 DuckDB 查询）
            df = client.get_price(
                symbol=symbol,
                start=(pd.Timestamp.now() - pd.Timedelta(days=lookback)).strftime("%Y-%m-%d")
            )
            
            if df.empty:
                continue
            
            # 你的策略逻辑
            signal = detect_reversal(df)
            
            if signal:
                results.append({
                    "symbol": symbol,
                    "signal": signal,
                    "price": df["close"].iloc[-1]
                })
        
        return results

def detect_reversal(df):
    # 你的反转检测逻辑
    pass

# 使用示例
if __name__ == "__main__":
    from quant_data.client import get_client
    
    # 获取股票池
    client = get_client()
    universe = client.get_universe(min_amount=2e7)
    
    # 分析
    signals = analyze_trend_reversal(universe[:100], lookback=60)
    
    print(f"发现 {len(signals)} 个反转信号")
```

---

## 📦 方式2：作为独立服务（适合生产环境）

### 1. 打包并安装

```bash
# 在 data 仓库打包
cd /home/niez01/Documents/projects/dev/data
pip install build
python -m build

# 在策略仓库安装
cd /home/niez01/Documents/projects/dev/quant
pip install /home/niez01/Documents/projects/dev/data/dist/quant_data-0.1.0-py3-none-any.whl
```

### 2. 使用方式同上

---

## 🔄 数据更新流程

### 数据层（data 仓库）

```bash
# 每日自动运行
cd /home/niez01/Documents/projects/dev/data

# 更新 A股数据
python scripts/update_offline_data.py --notify

# 更新 ETF 数据
python scripts/update_etf_data.py --notify
```

### 策略层（quant 仓库）

```python
# 策略代码无需改动，自动使用最新数据
from quant_data.client import get_client

client = get_client()
df = client.get_price("000001")  # 自动查询最新数据
```

---

## 🎨 API 完整示例

```python
from quant_data.client import QuantDataClient
import pandas as pd

# 创建客户端
client = QuantDataClient()

# 1. 获取单只股票数据
df = client.get_price("000001", start="2024-01-01", end="2024-12-31")
print(df.head())
#            open   high    low  close    volume       amount
# 2024-01-02  10.5  10.8  10.3   10.7  12345678  132000000.0

# 2. 获取最新价格
price = client.get_latest_price("000001")
print(f"最新价: {price}")

# 3. 批量获取
symbols = ["000001", "000002", "600000"]
batch_df = client.get_batch_price(symbols, "2024-01-01", "2024-12-31")

# 4. 获取 ETF
etf_df = client.get_etf_price("159920", start="2024-01-01")

# 5. 获取股票池
universe = client.get_universe(min_amount=2e7)
print(f"流动性股票池: {len(universe)} 只")

# 6. 获取所有股票
all_symbols = client.get_all_symbols()

# 7. 查询日期范围
min_date, max_date = client.get_date_range()
print(f"数据范围: {min_date} ~ {max_date}")

# 8. 高级：直接 SQL 查询
sql = """
SELECT symbol, AVG(close) as avg_price
FROM v_stock_daily
WHERE trade_date >= '2024-01-01'
GROUP BY symbol
ORDER BY avg_price DESC
LIMIT 10
"""
result = client.query(sql)

# 关闭连接
client.close()
```

---

## 🔧 配置说明

客户端会自动读取 `data` 仓库的配置：
- DuckDB 路径：`/home/niez01/Documents/projects/dev/data/data/master.duckdb`
- Parquet 仓库：`/home/niez01/Documents/projects/dev/data/data/warehouse/`

无需在策略仓库中额外配置！

---

## ✅ 优势总结

| 维度 | 之前 | 现在 |
|------|------|------|
| 数据获取 | 读取 pkl 文件，需解析 | 统一 API，一行代码 |
| 数据更新 | 手动同步文件 | 自动后台更新，策略无感知 |
| 性能 | 加载全量数据到内存 | DuckDB 毫秒级查询 |
| 维护 | 每个仓库都要处理数据 | 数据层集中管理 |
| 扩展 | 难以添加新数据源 | 在 data 层统一扩展 |

---

## 🚀 下一步

1. **安装数据包到策略仓库**
   ```bash
   cd /home/niez01/Documents/projects/dev/quant
   pip install -e /home/niez01/Documents/projects/dev/data
   ```

2. **修改 find_trend_reversal.py**
   - 替换原有的数据读取逻辑
   - 使用 `QuantDataClient` 获取数据

3. **测试运行**
   ```bash
   python quant/scripts/ana/find_trend_reversal.py
   ```

需要我帮你修改 `find_trend_reversal.py` 的具体代码吗？
