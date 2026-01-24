# Quant Data - 量化数据管理系统

> 轻量级、高性能的量化数据管理方案，基于 Parquet + DuckDB

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## 特性

- ⚡ **高性能**：Parquet 列式存储 + DuckDB 零拷贝查询，毫秒级响应
- 🔄 **自动化**：一键数据更新，自动复权、去重、同步
- 🔒 **并发友好**：只读副本机制，支持多进程/多线程并发查询
- 📊 **技术指标**：内置 ATR/ADX 等常用指标
- 🎨 **可视化**：Streamlit 实时看板
- 🔌 **易集成**：简洁 API，兼容 Backtrader

## 快速开始

### 安装

```bash
cd /home/niez01/Documents/projects/dev/quant_data
pip install -e .
```

### 基础使用

```python
from client import get_client

# 获取客户端
client = get_client()

# 查询股票数据（前复权）
df = client.get_price("600839", "20260101", "20260118")
print(df.head())

# 获取最新价格
price = client.get_latest_price("600839")
print(f"最新价格: {price}")
```

### 数据更新

```bash
# 日常增量更新
conda activate backtrader
export PYTHONPATH="/home/niez01/Documents/projects/dev/quant/quant"
python scripts/update_offline_data.py
```

### 启动 Dashboard

```bash
streamlit run dashboard/app.py
```

访问：http://localhost:8501

**功能页面**：
- 🏠 首页 - 市场概览、涨跌幅榜
- 📊 个股查询 - K线图、技术指标
- 💎 ETF查询 - ETF数据分析
- 🔥 行情排行 - 涨跌幅/成交额排行
- 🎯 板块排名 - **行业/概念/地域板块排名 + 强趋势股**
- ⚙️ 数据管理 - 数据统计、SQL查询

## 架构

```
数据流：
  原始数据(CSV) → 清洗复权 → Parquet存储 → DuckDB服务层 → 客户端查询

并发机制：
  主库(master.duckdb) ──同步──▶ 只读副本(master_readonly.duckdb)
       ▲                              ▲
       │ 写入                          │ 读取（无锁冲突）
       │                              │
  数据更新脚本                    客户端/Dashboard
```

## 核心功能

### 1. 数据查询

| 功能 | 方法 | 说明 |
|------|------|------|
| 股票日线 | `get_price(symbol, start, end)` | 前复权数据 |
| ETF 数据 | `get_etf_price(symbol, start, end)` | ETF 日线 |
| 最新价格 | `get_latest_price(symbol)` | 最新收盘价 |
| 股票池 | `get_universe(min_amount)` | 流动性筛选 |
| 板块信息 | `get_symbol_info(symbol)` | 行业/概念/地域 |
| 板块成分股 | `get_symbols_by_industry(name)` | 指定板块的股票 |
| 板块排名 | `get_industry_ranking(days)` | 强势板块+ADX强趋势股 |
| SQL 查询 | `query(sql)` | 自定义查询 |

### 2. 数据更新

| 脚本 | 功能 | 频率 |
|------|------|------|
| `update_offline_data.py` | 股票数据更新 | 每日 |
| `update_etf_data.py` | ETF 数据更新 | 每日 |
| `update_symbol_info.py` | 板块信息更新 | 每周 |
| `generate_sector_report.py` | 板块排名报告 | 每日 |
| `backup_database.py` | 备份管理 | 每周 |

### 3. 技术指标

```python
from core.indicators import calculate_atr, calculate_adx, calculate_stop_loss_lines

# 计算 ATR（波动率）
df['atr'] = calculate_atr(df, period=14)

# 计算 ADX（趋势强度）
df['adx'], df['plus_di'], df['minus_di'] = calculate_adx(df, period=14)

# 计算止损线
df['upper_stop'], df['lower_stop'] = calculate_stop_loss_lines(df, atr_period=14, k=2)
```

## 跨仓库使用

在其他策略仓库中调用：

```python
# 在你的策略仓库中
from client import get_client

client = get_client()
df = client.get_price("600839", "20260101", "20260118")

# ✓ 即使 Streamlit 正在运行也不会有锁冲突
# ✓ 支持多进程/多线程并发
```

## 目录结构

```
quant_data/
├── client.py                   # 客户端接口
├── config/                     # 配置
├── core/                       # 核心模块
│   ├── storage.py             # 存储管理（Parquet + DuckDB）
│   ├── cleaner.py             # 数据清洗
│   ├── indicators.py          # 技术指标
│   └── fetcher.py             # 数据获取
├── services/                   # 服务层
│   ├── data_service.py        # 数据服务
│   └── feishu_sync.py         # 飞书通知
├── scripts/                    # 脚本
│   ├── update_offline_data.py # 数据更新
│   ├── update_etf_data.py     # ETF 更新
│   ├── backup_database.py     # 备份管理
│   ├── maintenance/           # 维护脚本
│   └── archive/               # 历史脚本
├── dashboard/                  # Streamlit 看板
│   └── app.py
├── docs/                       # 文档
│   ├── USAGE.md              # 使用手册 ⭐
│   ├── OPERATIONS.md         # 运维手册
│   ├── TROUBLESHOOTING.md    # 故障排查
│   └── archive/              # 历史文档
├── tests/                      # 测试
│   └── test_concurrency.py   # 并发测试
├── examples/                   # 示例
└── data/                       # 数据目录
    ├── master.duckdb          # 主库
    ├── master_readonly.duckdb # 只读副本
    └── warehouse/             # Parquet 仓库
```

## 性能指标

| 操作 | 响应时间 | 说明 |
|------|----------|------|
| 单只股票查询 | < 50ms | 一年数据 |
| 批量查询（10只） | < 200ms | |
| 数据更新（增量） | 1-2分钟 | 最近1-2个月 |
| 数据更新（全量） | 5-10分钟 | 全部历史数据 |
| 并发查询 | 5线程 0.05s | 多线程无阻塞 |

## 数据特点

- ✅ **前复权**：所有价格数据已前复权，适合技术分析
- ✅ **自动去重**：按 `(trade_date, symbol)` 去重，保留最新
- ✅ **质量检查**：价格跳跃、缺失值、逻辑一致性验证
- ✅ **增量更新**：只处理有新数据的标的，速度快
- ✅ **分区存储**：按年份分区，查询效率高

## 文档

| 文档 | 说明 |
|------|------|
| [USAGE.md](docs/USAGE.md) | **完整使用手册（必读）** |
| [INSTALL.md](docs/INSTALL.md) | 安装指南 |
| [OPERATIONS.md](docs/OPERATIONS.md) | 日常运维 |
| [TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | 故障排查 |
| [cross_repo_usage.md](docs/cross_repo_usage.md) | 跨仓库调用 |
| [technical_indicators_guide.md](docs/technical_indicators_guide.md) | 技术指标详解 |
| [docs/archive/](docs/archive/) | 历史问题文档 |

## 定时任务

```bash
crontab -e
```

```cron
# 每天收盘后更新（周一到周五）
0 18 * * 1-5 cd /home/niez01/Documents/projects/dev/quant_data && python scripts/update_offline_data.py >> logs/update.log 2>&1

# 每周日备份
0 3 * * 0 cd /home/niez01/Documents/projects/dev/quant_data && python scripts/backup_database.py --action backup --keep-days 30 >> logs/backup.log 2>&1
```

## 常见问题

### Q1: Streamlit 运行时其他程序报锁错误？

**A**: 已解决。客户端自动使用只读副本 `master_readonly.duckdb`，完全无锁冲突。

验证：
```bash
python tests/test_concurrency.py --test all
```

### Q2: 数据更新后查询不到最新数据？

**A**: 只读副本可能未同步。数据更新脚本会自动同步，如需手动：
```bash
python scripts/backup_database.py --action replica
```

### Q3: 查询速度变慢？

**A**: 数据库需要优化：
```bash
python -c "
from core.storage import StorageManager
from config import WAREHOUSE_DIR, DUCKDB_PATH
storage = StorageManager(WAREHOUSE_DIR, DUCKDB_PATH)
storage.execute('VACUUM')
storage.execute('ANALYZE')
"
```

更多问题见：[TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)

## 示例

### Backtrader 集成

```python
import backtrader as bt
from client import get_client

class MyStrategy(bt.Strategy):
    def __init__(self):
        self.sma = bt.indicators.SMA(self.data.close, period=20)
    
    def next(self):
        if self.data.close[0] > self.sma[0]:
            self.buy()

# 获取数据
client = get_client()
df = client.get_price("600839", "20250101", "20260118")

# 运行回测
data = bt.feeds.PandasData(dataname=df)
cerebro = bt.Cerebro()
cerebro.adddata(data)
cerebro.addstrategy(MyStrategy)
cerebro.run()
```

### 板块分析

```python
from client import get_client

client = get_client()

# 查询股票的板块信息（包含财务指标）
info = client.get_symbol_info("600839")
print(f"行业: {info['hy']}")
print(f"概念: {info['gn']}")
print(f"地域: {info['dy']}")
print(f"ROE: {info.get('roe')}%")
print(f"总市值: {info.get('tmcap')}")

# 获取指定板块的成分股
bank_stocks = client.get_symbols_by_industry("银行")
ai_stocks = client.get_symbols_by_concept("人工智能")
zhejiang_stocks = client.get_symbols_by_region("浙江")

# 查看所有板块
industries = client.get_all_industries()  # 行业板块
concepts = client.get_all_concepts()      # 概念板块
regions = client.get_all_regions()        # 地域板块

# 板块排名（最近5日）
industry_ranking = client.get_industry_ranking(days=5)
concept_ranking = client.get_concept_ranking(days=5)
region_ranking = client.get_region_ranking(days=5)

# 获取强势板块的ADX强趋势股
top_sector = industry_ranking.iloc[0]
print(f"最强行业: {top_sector['hy_name']}, 收益: {top_sector['avg_return']}%")
print(f"强趋势股: {top_sector['strong_stocks']}")
```

### 多因子选股

```python
from client import get_client

client = get_client()

# 获取股票池
universe = client.get_universe(min_amount=5e7)  # 日均成交额 > 5000万

# 批量计算因子
factors = {}
for symbol in universe[:100]:  # 前100只
    df = client.get_price(symbol, "20260101", "20260118")
    if not df.empty:
        # 计算因子
        factors[symbol] = {
            'momentum': (df['close'].iloc[-1] / df['close'].iloc[0] - 1),
            'volatility': df['close'].pct_change().std(),
            'volume_avg': df['volume'].mean()
        }

# 选股
import pandas as pd
factor_df = pd.DataFrame(factors).T
top_stocks = factor_df.nlargest(20, 'momentum')
print(top_stocks)
```

## 技术栈

- **存储**：Parquet（Apache Arrow）
- **查询**：DuckDB（OLAP）
- **数据处理**：Pandas
- **可视化**：Streamlit + Plotly
- **通知**：飞书 API

## 运行环境

- Python 3.8+
- Linux / macOS
- 推荐内存：8GB+
- 推荐磁盘：10GB+

## 开发

```bash
# 安装开发依赖
pip install -r requirements.txt

# 运行测试
python tests/test_concurrency.py --test all

# 代码检查
flake8 core/ services/
```

## 更新日志

- **v1.0** - 初始版本，基础功能
- **v1.1** - 修复数据质量问题（复权、去重）
- **v1.2** - 优化性能（智能并发、增量更新）
- **v1.3** - 解决并发锁冲突（只读副本）
- **v1.4** - 添加技术指标（ATR/ADX）
- **v1.5** - 文档重构，简化维护

## 许可证

MIT License

## 贡献

欢迎提 Issue 和 PR

---

**快速导航**：
- 📖 [完整使用手册](docs/USAGE.md)
- 🔧 [运维指南](docs/OPERATIONS.md)
- 🐛 [故障排查](docs/TROUBLESHOOTING.md)
- 📁 [示例代码](examples/)
