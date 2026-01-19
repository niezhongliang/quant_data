# 安装与使用指南

## 📦 包结构说明

本项目使用扁平化结构，安装后的导入方式如下：

```python
# ✅ 正确的导入方式
from client import get_client, QuantDataClient
from services.data_service import DataService
from core.storage import StorageManager
```

**注意**：包名是 `quant-data`（带中划线），但由于项目结构是扁平化的，所以**不需要** `quant_data.` 前缀。

## 🔧 安装步骤

### 1. 在策略仓库中安装（开发模式）

```bash
cd /home/niez01/Documents/projects/dev/quant
pip install -e /home/niez01/Documents/projects/dev/quant_data
```

**开发模式的优势**：
- ✅ 代码修改立即生效，无需重新安装
- ✅ 数据仓库和策略仓库可以独立开发

### 2. 验证安装

```bash
python -c "from client import get_client; print('安装成功！')"
```

## 📝 使用示例

### 基础用法

```python
from client import get_client

# 获取客户端
client = get_client()

# 获取股票数据
df = client.get_price("000001", start="2024-01-01", end="2024-12-31")
print(df.head())

# 获取最新价格
price = client.get_latest_price("000001")
print(f"最新价: {price}")

# 获取股票池
universe = client.get_universe(min_amount=2e7)
print(f"股票池规模: {len(universe)}")
```

### 上下文管理器（推荐）

```python
from client import QuantDataClient

with QuantDataClient() as client:
    df = client.get_price("000001", start="2024-01-01")
    # 自动管理资源，退出时自动关闭连接
```

### 兼容 Backtrader

```python
import backtrader as bt
from client import get_client

# 获取数据
client = get_client()
df = client.get_price("000001", start="2024-01-01", end="2024-12-31")

# 转换为 backtrader 数据源
data = bt.feeds.PandasData(
    dataname=df,
    datetime=None,  # 使用 index 作为日期
    open='open',
    high='high',
    low='low',
    close='close',
    volume='volume',
    openinterest=-1
)

# 运行回测
cerebro = bt.Cerebro()
cerebro.adddata(data)
cerebro.addstrategy(MyStrategy)
cerebro.run()
```

## 🔍 API 参考

### QuantDataClient 主要方法

| 方法 | 说明 | 示例 |
|------|------|------|
| `get_price(symbol, start, end)` | 获取股票日线数据 | `client.get_price("000001")` |
| `get_latest_price(symbol)` | 获取最新价格 | `client.get_latest_price("000001")` |
| `get_universe(min_amount)` | 获取股票池 | `client.get_universe(min_amount=2e7)` |
| `get_etf_price(symbol, start, end)` | 获取ETF数据 | `client.get_etf_price("159920")` |
| `get_batch_price(symbols, start, end)` | 批量获取 | `client.get_batch_price(["000001", "000002"], ...)` |
| `query(sql)` | SQL查询 | `client.query("SELECT * FROM v_stock_daily")` |

### 返回数据格式

```python
# get_price() 返回 DataFrame，index 为 trade_date (DatetimeIndex)
#
#             open   high    low  close     volume        amount
# trade_date                                                    
# 2024-01-02  10.5  10.8   10.4   10.7  1000000.0  1.070000e+07
# 2024-01-03  10.7  10.9   10.6   10.8  1100000.0  1.188000e+07
```

## 🚨 常见问题

### Q1: 导入时出现 `ModuleNotFoundError: No module named 'quant_data'`

**原因**：由于项目结构是扁平化的，不需要 `quant_data.` 前缀。

**解决**：
```python
# ❌ 错误
from quant_data.client import get_client

# ✅ 正确
from client import get_client
```

### Q2: 如何指定数据库路径？

默认数据库路径为 `<包根目录>/data/master.duckdb`，如需自定义：

```python
import os
os.environ['QUANT_DATA_DIR'] = '/custom/path/to/data'

from client import get_client
client = get_client()
```

### Q3: 如何更新数据？

在数据仓库目录执行：

```bash
cd /home/niez01/Documents/projects/dev/quant_data

# 更新 A股数据
python scripts/update_offline_data.py

# 更新 ETF 数据
python scripts/update_etf_data.py
```

策略代码会自动使用最新数据，无需任何改动！

## 📚 更多资源

- [完整 API 文档](README.md#api-示例)
- [使用示例代码](examples/usage_in_strategy.py)
- [跨仓库调用指南](docs/cross_repo_usage.md)

---

**总结**：安装后直接使用 `from client import get_client` 即可！
