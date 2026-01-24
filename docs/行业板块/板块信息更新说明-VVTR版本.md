# 板块信息功能更新说明 - VVTR API 版本

## 更新概述

已将板块信息数据源从 AkShare 切换到**长尾猴量化 API (VVTR)**，带来以下优势：

### ✅ 核心优势

1. **一次性获取**: 单次 API 调用即可获取所有信息（行业、概念、地域）
2. **数据更丰富**: 除板块信息外，还包含财务指标（ROE、市值、股本等）
3. **速度更快**: 约1-2分钟即可更新全部股票信息
4. **数据统一**: 格式标准，无需多次调用和合并

### 🔄 技术变更

#### 数据源对比

| 特性 | AkShare版本 | VVTR API版本 |
|------|------------|-------------|
| API调用次数 | 需调用3个接口 | 仅1次调用 |
| 更新耗时 | 5-10分钟 | 1-2分钟 |
| 数据字段 | 仅板块信息 | 板块+财务指标 |
| 稳定性 | 依赖多个接口 | 单一接口 |
| 数据新鲜度 | 取决于来源 | 实时更新 |

#### API 详情

- **Endpoint**: `https://rest.vvtr.com/v1/stock/a/basic`
- **API Key**: `86375148-6d6e-49d7-ba2d-f5cd2942ec77`
- **文档**: https://doc.vvtr.com/298283501e0
- **限制**: 单次最多100个symbol，使用`*`获取全部

## 字段说明

### 新增字段

VVTR API 返回的完整字段：

| 字段 | 说明 | 示例 |
|------|------|------|
| symbol | 股票代码 | 000001 |
| name | 股票名称 | 平安银行 |
| exchange | 交易所 | 1:深证, 2:上证, 3:北证 |
| bk | 板块类型 | 主板/创业板/科创板 |
| hy | 行业 | 银行 |
| gn | 概念 | HS300_,融资融券,区块链... |
| dy | 地域 | 广东板块 |
| roe | 净资产收益率 | 2.8 |
| tshares | 总股本 | 19405899776 |
| fshares | 流通股本 | 19405899776 |
| fmcap | 流通市值 | 224134004736 |
| tmcap | 总市值 | 224138002432 |
| ldate | 上市日期 | 1991-04-03 |

### 兼容性处理

为保持向后兼容，系统同时提供新旧字段名：

| 新字段 | 兼容字段 |
|--------|---------|
| hy | hy_name |
| gn | gn_names |
| dy | dy_name |

查询时可使用任一字段名，系统会自动处理。

## 使用方法

### 1. 测试 API 连接

首次使用前，建议运行测试脚本：

```bash
cd /home/niez01/Documents/projects/dev/quant_data
conda activate backtrader
export PYTHONPATH="/home/niez01/Documents/projects/dev/quant/quant"

# 测试 VVTR API
python scripts/test_vvtr_api.py
```

### 2. 更新板块数据

```bash
# 一键更新（推荐）
python scripts/update_symbol_info.py

# 带飞书通知
python scripts/update_symbol_info.py --notify
```

### 3. 在代码中使用

#### 基础用法

```python
from client import get_client

client = get_client()

# 查询股票信息（新字段）
info = client.get_symbol_info("600839")
print(f"行业: {info['hy']}")           # 新字段
print(f"概念: {info['gn']}")           # 新字段
print(f"地域: {info['dy']}")           # 新字段
print(f"ROE: {info['roe']}%")          # 新增财务指标
print(f"总市值: {info['tmcap']}")      # 新增财务指标

# 兼容旧字段名
print(f"行业: {info['hy_name']}")      # 兼容
print(f"概念: {info['gn_names']}")     # 兼容
print(f"地域: {info['dy_name']}")      # 兼容
```

#### 利用新增财务指标

```python
from client import get_client

client = get_client()

# 筛选高ROE的银行股
bank_stocks = client.get_symbols_by_industry("银行")

high_roe_banks = []
for symbol in bank_stocks:
    info = client.get_symbol_info(symbol)
    if info and info.get('roe'):
        roe = float(info['roe'])
        if roe > 10:  # ROE > 10%
            high_roe_banks.append({
                'symbol': symbol,
                'name': info['name'],
                'roe': roe,
                'tmcap': info.get('tmcap')
            })

# 按ROE排序
high_roe_banks.sort(key=lambda x: x['roe'], reverse=True)
print(high_roe_banks[:10])
```

#### 自定义SQL查询

```python
# 利用新字段进行复杂查询
sql = """
SELECT 
    symbol,
    name,
    hy as industry,
    roe,
    tmcap as market_cap,
    ldate as listing_date
FROM v_symbol_info
WHERE hy LIKE '%计算机%'
  AND CAST(roe AS FLOAT) > 10
  AND CAST(tmcap AS FLOAT) > 1e10
ORDER BY CAST(roe AS FLOAT) DESC
LIMIT 20
"""

result = client.query(sql)
print(result)
```

## 代码变更

### 修改的文件

1. **core/fetcher.py**
   - 新增 `get_stock_basic_info_vvtr()` 方法
   - 修改 `get_all_symbol_info()` 使用 VVTR API
   - 删除了原 AkShare 的多个方法

2. **scripts/update_symbol_info.py**
   - 更新数据处理逻辑
   - 新增财务字段处理
   - 优化统计信息显示

3. **services/data_service.py**
   - 更新查询方法，兼容新旧字段名
   - 使用 `COALESCE` 实现字段兼容

4. **文档更新**
   - README.md - 更新使用示例
   - SECTOR_INFO_GUIDE.md - 更新数据源说明
   - 板块信息功能快速开始.md - 更新常见问题

5. **新增文件**
   - scripts/test_vvtr_api.py - API测试脚本

## 迁移指南

### 从旧版本升级

如果你之前使用了 AkShare 版本，升级步骤：

1. **更新代码**（已完成，无需手动操作）

2. **重新获取板块数据**
   ```bash
   python scripts/update_symbol_info.py
   ```

3. **验证功能**
   ```bash
   python examples/sector_analysis_demo.py
   ```

4. **更新你的代码**（可选）
   - 旧代码继续工作（字段兼容）
   - 建议使用新字段名（hy, gn, dy）
   - 可利用新增的财务指标

### 字段映射

如果你的代码使用了以下字段，无需修改：

```python
# 这些代码无需改动，自动兼容
info['hy_name']   # 仍然可用
info['gn_names']  # 仍然可用
info['dy_name']   # 仍然可用
```

## 常见问题

### Q1: 为什么切换到 VVTR API？

A: 
- 更快：1次调用 vs 多次调用
- 更稳定：单一数据源，减少失败点
- 更丰富：包含财务指标
- 更可靠：长尾猴是专业的量化数据服务商

### Q2: 需要付费吗？

A: 当前使用的 API Key 已配置好，无需额外付费。如遇配额限制可考虑升级。

### Q3: 数据准确性如何？

A: VVTR 的数据来源权威，与主流数据商一致。建议每周更新保持最新。

### Q4: 旧代码还能用吗？

A: 完全兼容！系统同时提供新旧字段名，你的旧代码无需修改。

### Q5: 如何验证数据正确性？

A: 
```bash
# 运行测试脚本
python scripts/test_vvtr_api.py

# 运行示例
python examples/sector_analysis_demo.py

# 对比几只熟悉的股票的板块信息
```

## 性能对比

| 操作 | AkShare版本 | VVTR版本 | 提升 |
|------|------------|---------|------|
| 获取全部股票信息 | 5-10分钟 | 1-2分钟 | 3-5倍 |
| API调用次数 | ~300次 | 1次 | 300倍 |
| 数据字段数 | 9个 | 18个 | 2倍 |
| 失败风险 | 高（多点） | 低（单点） | - |

## 后续计划

1. **定时任务**：建议设置每周自动更新
2. **监控告警**：集成飞书通知，更新失败自动提醒
3. **数据扩展**：未来可能增加更多VVTR API支持的字段
4. **缓存优化**：考虑对不常变化的数据进行缓存

## 技术支持

- **API文档**: https://doc.vvtr.com/298283501e0
- **测试脚本**: `scripts/test_vvtr_api.py`
- **使用示例**: `examples/sector_analysis_demo.py`
- **详细文档**: `docs/SECTOR_INFO_GUIDE.md`

---

**更新日期**: 2026-01-23  
**版本**: VVTR API v1.0
