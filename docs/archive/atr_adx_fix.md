# ATR/ADX 计算问题修复说明

## 🔍 问题描述

用户报告：600839在1月16日的收盘价为10.20，但ATR显示为20多，明显错误。

## 🐛 根本原因

数据中存在**价格跳跃**（price jump），不是真实的市场波动，而是数据问题：

```
日期         收盘价       说明
2026-01-13   162.19     ← 前复权数据
2026-01-14    10.19     ← 未复权或不同复权因子的数据
                        ↑ 跳跃93.7%（异常）
```

**原因分析**：
1. 1月13日之前：使用了前复权数据（价格被调整）
2. 1月14日之后：使用了未复权数据或不同复权因子
3. 导致ATR把93.7%的跳跃当作正常波动计算

## ✅ 解决方案

### 1. 临时修复（已完成）

修改 `core/indicators.py` 中的 `calculate_atr()` 和 `calculate_adx()`：

```python
# 检测价格异常跳跃（超过50%）
price_change_pct = df['close'].pct_change().abs()
has_jump = (price_change_pct > 0.5).any()

if has_jump:
    # 只使用最后一次跳跃之后的数据
    jump_idx = price_change_pct[price_change_pct > 0.5].index
    last_jump_idx = jump_idx[-1]
    df = df.iloc[df_position:].copy()
```

**效果**：
- 修复前：ATR = 20.27（错误）
- 修复后：ATR = 0.64（正确，占价格6.27%）

### 2. 根本解决（推荐）

需要清理数据中的重复/混合问题：

```bash
cd /home/niez01/Documents/projects/dev/quant_data

# 步骤1：修复Schema类型不一致
python scripts/bugfix/fix_schema.py

# 步骤2：修复重复数据（保留最新的前复权数据）
python scripts/bugfix/fix_duplicate_data.py

# 步骤3：刷新DuckDB视图
python -c "from core.storage import StorageManager; from config import *; StorageManager(WAREHOUSE_DIR, DUCKDB_PATH).create_all_views()"
```

## ⚠️ 注意事项

### 1. ADX 显示 NaN 的原因

当检测到价格跳跃后，只使用跳跃后的数据：
- 如果跳跃后数据不足14天 → ADX无法计算 → 显示NaN
- 解决：等待更多数据累积，或使用更短的周期

### 2. 合理的 ATR 范围

一般来说，ATR占价格的比例：
- **正常股票**：1%-5%
- **高波动股票**：5%-10%
- **超过10%**：异常，需检查数据

### 3. 数据质量检查

建议在Dashboard中添加数据质量警告：

```python
# 检查价格跳跃
price_jump_pct = df['close'].pct_change().abs().max()
if price_jump_pct > 0.5:
    st.warning(f"⚠️ 检测到异常价格跳跃 ({price_jump_pct:.1%})，"
               f"可能是数据质量问题。ATR/ADX 仅使用最近的连续数据计算。")
```

## 📊 测试验证

### 600839 修复效果

**修复前**：
```
1月16日:
  收盘价: 10.20
  ATR: 20.27
  ATR占比: 198% ❌ 异常
```

**修复后**：
```
1月16日:
  收盘价: 10.20
  ATR: 0.64
  ATR占比: 6.27% ✓ 正常
```

### 其他股票验证

建议测试以下股票：
```bash
python -c "
from client import get_client
from core.indicators import calculate_atr

client = get_client()
test_symbols = ['000001', '600000', '000858', '603058']

for symbol in test_symbols:
    df = client.get_price(symbol, start='2026-01-01')
    if not df.empty:
        df['atr'] = calculate_atr(df, period=14)
        latest = df.iloc[-1]
        atr_pct = latest['atr'] / latest['close'] * 100
        print(f'{symbol}: ATR={latest[\"atr\"]:.2f}, 占比={atr_pct:.2f}%')
"
```

## 🔄 后续优化建议

### 1. 数据清洗增强

在 `update_offline_data.py` 中添加数据质量检查：
```python
# 检测价格跳跃
price_jumps = df.groupby('symbol').apply(
    lambda x: x['close'].pct_change().abs().max()
)
abnormal_symbols = price_jumps[price_jumps > 0.3].index.tolist()

if abnormal_symbols:
    logger.warning(f"检测到 {len(abnormal_symbols)} 只股票存在价格跳跃")
```

### 2. Dashboard 警告

在K线图上标注异常跳跃点：
```python
# 标注价格跳跃
jump_points = df[df['close'].pct_change().abs() > 0.3]
if not jump_points.empty:
    fig.add_vline(
        x=jump_points.iloc[0]['trade_date'],
        line_dash="dash",
        line_color="orange",
        annotation_text="数据跳跃",
        annotation_position="top"
    )
```

### 3. 动态周期调整

根据数据量自动调整指标周期：
```python
def get_optimal_period(data_length: int, default_period: int = 14) -> int:
    """根据数据量返回最优周期"""
    if data_length < default_period * 2:
        return max(5, data_length // 2)
    return default_period
```

## 📝 总结

✅ **问题已修复**：ATR/ADX 计算现在会自动跳过异常价格跳跃

⚠️ **临时方案**：当前修复是在指标计算层面

🔧 **建议操作**：运行数据清理脚本从源头解决问题

📚 **文档已更新**：
- `core/indicators.py` - 添加异常值处理
- 本文档 - 问题说明和解决方案

---

**最后更新**: 2026-01-18
