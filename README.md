# 量化数据工程框架

> T型架构: Parquet 冷存储 + DuckDB 热服务层

## 🚀 快速命令参考

```bash
# 1️⃣ 首次运行：迁移现有数据
python scripts/migrate_from_quant.py

# 2️⃣ 日常更新：A股数据（离线）
python scripts/update_offline_data.py

# 3️⃣ 日常更新：ETF数据（在线）
python scripts/update_etf_data.py

# 4️⃣ 启动看板
streamlit run dashboard/app.py

# 5️⃣ 测试系统
python scripts/test_system.py
```

---

## 架构设计

```
┌─────────────────────────────────────────────────────────────┐
│                    应用层 (Application)                       │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐      │
│  │  Streamlit  │    │  飞书同步    │    │   策略回测   │      │
│  └──────┬──────┘    └──────┬──────┘    └──────┬──────┘      │
└─────────┼──────────────────┼──────────────────┼─────────────┘
          │                  │                  │
┌─────────┴──────────────────┴──────────────────┴─────────────┐
│                   数据服务层 (DataService)                    │
│              统一 SQL 查询接口，毫秒级响应                      │
└─────────────────────────────┬───────────────────────────────┘
                              │
┌─────────────────────────────┴───────────────────────────────┐
│                  热存储层 (DuckDB)                            │
│     master.duckdb - 直接查询 Parquet，无需加载到内存           │
└─────────────────────────────┬───────────────────────────────┘
                              │ 视图映射
┌─────────────────────────────┴───────────────────────────────┐
│                  冷存储层 (Parquet)                           │
│   data/warehouse/stock_daily/year=2024/*.parquet            │
│   data/warehouse/stock_daily/year=2025/*.parquet            │
└─────────────────────────────────────────────────────────────┘
```

## 目录结构

```
data/
├── config/                 # 配置文件
│   └── settings.py
├── core/                   # 核心模块
│   ├── fetcher.py         # 数据获取防腐层 (AkShare封装)
│   ├── cleaner.py         # 数据清洗
│   └── storage.py         # 存储管理 (Parquet + DuckDB)
├── services/               # 服务层
│   ├── data_service.py    # 数据查询服务 (供 Streamlit 使用)
│   └── feishu_sync.py     # 飞书同步
├── dashboard/              # Streamlit 前端
│   └── app.py
├── scripts/                # 自动化脚本
│   ├── update_offline_data.py  # A股离线数据更新
│   ├── update_etf_data.py      # ETF在线数据更新
│   └── migrate_from_quant.py   # 从旧系统迁移数据
├── data/                   # 数据落地 (自动创建)
│   ├── raw/               # 原始数据
│   ├── warehouse/         # Parquet 仓库
│   └── master.duckdb      # DuckDB 数据库
└── requirements.txt
```

## 快速开始

### 1. 安装依赖

```bash
cd /home/niez01/Documents/projects/dev/data
pip install -r requirements.txt
```

### 2. 从现有数据迁移（首次运行）

```bash
# 从 quant 项目的 pkl 文件迁移到 Parquet
python scripts/migrate_from_quant.py
```

### 3. 数据更新（日常运行）

#### A. 更新 A股数据（离线数据源）

```bash
# 增量更新（默认，只处理最近2个月的新文件）
python scripts/update_offline_data.py

# 全量更新（首次运行或重建数据库）
python scripts/update_offline_data.py --full

# 自定义数据源路径
python scripts/update_offline_data.py --snapshot-dir /path/to/your/data
```

**数据流程说明**：
1. 供应商数据自动推送到 `/home/niez01/Documents/projects/dev/quant/quant/cache/1d/YYYYMM/*.zip`
2. 复权因子存储在 `/home/niez01/Documents/projects/dev/quant/quant/cache/adjust_factor/*.csv`
3. 脚本执行：解压 zip → 解析 CSV → 应用复权因子 → 存入 Parquet → 刷新 DuckDB 视图

#### B. 更新 ETF 数据（在线数据源）

```bash
# 更新默认 ETF 列表 (159920, 513100, 518880, 159682, 510500)
python scripts/update_etf_data.py

# 更新指定 ETF
python scripts/update_etf_data.py --etf-codes 159920 513100 518880

# 指定日期范围
python scripts/update_etf_data.py --start 20240101 --end 20241231
```

### 4. 启动 Streamlit 看板

```bash
streamlit run dashboard/app.py
```

## 核心优势

### 为什么选择 Parquet + DuckDB？

| 对比维度 | 纯 Parquet | Parquet + DuckDB |
|---------|-----------|------------------|
| 随机查询 | 需加载整个文件 | **毫秒级 SQL 查询** |
| 内存占用 | 高 (加载全量) | **低 (按需扫描)** |
| 并发支持 | 差 | **好 (多连接)** |
| 数据一致性 | 需自己维护 | **自动保证** |

### DuckDB 的魔法

```python
# DuckDB 可以直接查询 Parquet 文件，无需加载到内存
conn.execute("""
    SELECT * FROM read_parquet('data/warehouse/stock_daily/**/*.parquet')
    WHERE symbol = '000001' AND trade_date > '2024-01-01'
""")
# 响应时间: ~10ms (即使数据有数百GB)
```

## API 示例

### Python 代码调用

```python
from services.data_service import DataService

ds = DataService()

# 获取单只股票数据 (毫秒级响应)
df = ds.get_stock_daily("000001", start_date="2024-01-01")

# 获取最新价格
price = ds.get_latest_price("000001")
# {'trade_date': '2025-01-15', 'close': 10.5, ...}

# 获取涨幅榜
gainers = ds.get_top_gainers(limit=10)

# 自定义 SQL 查询
result = ds.storage.query("""
    SELECT symbol, AVG(close) as avg_price
    FROM v_stock_daily
    WHERE trade_date >= '2024-01-01'
    GROUP BY symbol
    ORDER BY avg_price DESC
    LIMIT 10
""")
```

### 飞书推送

```python
from services.feishu_sync import FeishuClient

client = FeishuClient()

# 发送文本消息
client.send_text("今日策略执行完成")

# 发送策略信号卡片
signals = [
    {"symbol": "000001", "signal": "BUY", "price": 10.5, "reason": "突破MA20"}
]
client.send_stock_signals(signals)
```

## 数据更新策略

### 数据源划分

| 数据类型 | 数据源 | 更新方式 | 对应脚本 |
|---------|--------|---------|---------|
| **A股日线** | 离线供应商<br>(zip/csv) | 凌晨1点自动下载<br>早上手动处理 | `update_offline_data.py` |
| **ETF/指数** | AkShare 在线 | 实时获取 | `update_etf_data.py` |
| **15m/1m高频** | 离线供应商<br>(待接入) | 同日线逻辑 | 待开发 |

### 离线数据处理流程

```
供应商推送 (凌晨1点)
    ↓
/quant/cache/1d/YYYYMM/*.zip (加密压缩包)
    ↓
update_offline_data.py 解压 → 解析 CSV
    ↓
应用复权因子 (/quant/cache/adjust_factor/*.csv)
    ↓
清洗 & 标准化
    ↓
Parquet 存储 (按年分区)
    ↓
DuckDB 视图刷新
```

### 自动化配置

#### Linux Crontab

```bash
# A股数据：每日早上 7:00 自动处理离线数据
0 7 * * 1-5 cd /home/niez01/Documents/projects/dev/data && python scripts/update_offline_data.py >> logs/offline.log 2>&1

# ETF 数据：每个交易日 15:30 自动更新
30 15 * * 1-5 cd /home/niez01/Documents/projects/dev/data && python scripts/update_etf_data.py >> logs/etf.log 2>&1
```

#### 环境变量（飞书配置）

```bash
export FEISHU_APP_ID="your_app_id"
export FEISHU_APP_SECRET="your_app_secret"
export FEISHU_WEBHOOK_URL="https://open.feishu.cn/open-apis/bot/v2/hook/xxx"
```

## 关键设计决策

1. **防腐层 (Anti-Corruption Layer)**: `core/fetcher.py` 封装了 AkShare，如果接口变更只需修改此文件，策略代码无需改动。

2. **读写分离**: Parquet 负责存储 (写)，DuckDB 负责查询 (读)，互不干扰。

3. **离线优先**: A股主数据使用供应商离线文件（稳定可靠），ETF等使用在线 API（灵活补充）。

4. **飞书定位**: 将飞书作为 **Dashboard 和 Alert System**，不作为核心存储。只推送信号和摘要，不推送全量数据。

5. **渐进式迁移**: 可以先用 `migrate_from_quant.py` 迁移现有数据，新旧系统可以并行运行。

## 常见问题

**Q: 为什么 A股不用 AkShare 直接获取？**  
A: 供应商离线数据更稳定可靠，已包含完整的复权信息。AkShare 接口经常变动，且频繁请求可能被限制。

**Q: 15m/1m 高频数据如何接入？**  
A: 参考 `update_offline_data.py`，修改快照目录路径和表名即可。未来会统一为 `update_offline_data.py --freq 15m`。

**Q: 如何查看数据是否更新成功？**  
A: 启动 Streamlit 看板 (`streamlit run dashboard/app.py`)，查看"数据管理"页面的统计信息。
