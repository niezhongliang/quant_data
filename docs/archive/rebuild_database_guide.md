# 数据库重建指南

## 🎯 为什么要重建

**问题**：600839 出现价格从162跳到10的异常，ATR计算错误

**根本原因**：数据混合问题（复权前后数据混在一起）

**解决方案**：从头重建数据库，严格检查数据质量

---

## 🔧 重建步骤

### Step 1: 备份现有数据库（自动）

重建脚本会自动备份：
- `data/warehouse/` → `data/warehouse_backup_YYYYMMDD_HHMMSS/`
- `data/master.duckdb` → `data/master_backup_YYYYMMDD_HHMMSS.duckdb`

### Step 2: 执行重建（严格模式）

```bash
cd /home/niez01/Documents/projects/dev/quant_data

# 严格模式：发现问题立即报错
python scripts/rebuild_database.py
```

**严格模式行为**：
- ✓ 检测到价格跳跃（>30%） → **报错并停止**
- ✓ 检测到重复数据 → **报错并停止**
- ✓ 检测到缺失值 → **报错并停止**
- ✓ 检测到价格逻辑错误 → **报错并停止**

### Step 3: 查看检查结果

如果严格模式报错，会显示具体问题：

```
【价格跳跃】600839 @ 2026-01-14: 162.19 -> 10.19 (变化 93.7%)
严格模式：发现数据质量问题，停止重建
```

---

## 📊 数据质量检查项

### 1. 价格跳跃检查

```python
# 检查单日涨跌幅是否超过30%
price_change_pct = df['close'].pct_change().abs()
if price_change_pct.max() > 0.30:
    raise DataQualityError("价格异常跳跃")
```

**触发条件**：
- 单日涨跌幅 > 30%（一般情况下不可能）
- 说明可能是数据混合问题

### 2. 重复数据检查

```python
# 检查 (trade_date, symbol) 是否重复
duplicates = df.duplicated(subset=['trade_date', 'symbol'])
if duplicates.any():
    raise DataQualityError("存在重复数据")
```

### 3. 缺失值检查

```python
# 检查关键字段是否有空值
key_columns = ['open', 'high', 'low', 'close', 'volume']
for col in key_columns:
    if df[col].isna().any():
        raise DataQualityError(f"{col} 列有空值")
```

### 4. 价格逻辑检查

```python
# 检查价格关系是否合理
if (df['high'] < df['low']).any():
    raise DataQualityError("high < low")

if ((df['close'] > df['high']) | (df['close'] < df['low'])).any():
    raise DataQualityError("close 超出 [low, high]")
```

---

## ⚠️ 预期结果

### 情况1：数据质量良好

```
=========================================================
重建完成
=========================================================
总股票数: 5000
通过检查: 5000
未通过: 0

✓ 数据库重建成功!
```

### 情况2：发现数据质量问题（预期）

```
[ERROR] 【价格跳跃】600839 @ 2026-01-14: 162.19 -> 10.19 (变化 93.7%)
[ERROR] 【价格跳跃】603058 @ 2026-01-10: 150.23 -> 9.85 (变化 93.4%)
...

=========================================================
严格模式：发现数据质量问题，停止重建
=========================================================

✗ 数据库重建失败，请修复数据质量问题后重试
```

---

## 🔍 问题诊断

如果重建失败，说明源数据有问题：

### 检查1：确认数据源

```bash
# 查看原始数据文件
ls -lh /home/niez01/Documents/projects/dev/quant/quant/cache/1d/202601/

# 查看复权因子
ls -lh /home/niez01/Documents/projects/dev/quant/quant/cache/adjust_factor/
```

### 检查2：手动验证问题股票

```bash
cd /home/niez01/Documents/projects/dev/quant_data

python -c "
import pandas as pd
from pathlib import Path

# 读取备份数据
backup_dir = sorted(Path('data').glob('warehouse_backup_*'))[-1]
df = pd.read_parquet(backup_dir / 'stock_daily/year=2026/data.parquet')

# 检查600839
df_600839 = df[df['symbol'] == '600839'].sort_values('trade_date')
print(df_600839[['trade_date', 'close']].to_string())

# 检查价格跳跃
price_jump = df_600839['close'].pct_change().abs().max()
print(f'\n最大价格跳跃: {price_jump:.1%}')
"
```

### 检查3：查看update脚本的复权逻辑

```bash
# 查看update_offline_data.py的复权处理
grep -A 20 "apply_adjust_factors" scripts/update_offline_data.py
```

---

## 🔧 修复方案

### 方案1：使用非严格模式（不推荐）

```bash
# 非严格模式：仅警告，不停止
python scripts/rebuild_database.py --no-strict
```

**后果**：
- 有问题的数据会被跳过
- 但问题没有真正解决

### 方案2：修复数据源（推荐）

1. **确认问题来源**：
   - 是原始CSV数据混合？
   - 是复权因子错误？
   - 是update脚本有bug？

2. **修复源数据**：
   ```bash
   # 重新获取正确的数据
   # 或修复update_offline_data.py的复权逻辑
   ```

3. **重新运行更新**：
   ```bash
   python scripts/update_offline_data.py --full
   ```

4. **再次重建**：
   ```bash
   python scripts/rebuild_database.py
   ```

---

## 📝 命令参考

```bash
# 完整重建（严格模式，自动备份）
python scripts/rebuild_database.py

# 非严格模式（仅警告）
python scripts/rebuild_database.py --no-strict

# 不备份旧数据
python scripts/rebuild_database.py --no-backup

# 指定数据源
python scripts/rebuild_database.py \
    --snapshot-dir /path/to/snapshots \
    --factor-dir /path/to/factors
```

---

## 🎯 下一步

重建完成后：

### 1. 验证数据质量

```bash
# 测试查询
python -c "
from client import get_client

client = get_client()
df = client.get_price('600839', start='2026-01-01', end='2026-01-18')

print(df[['trade_date', 'close']].tail(10))

# 检查价格跳跃
price_jump = df['close'].pct_change().abs().max()
print(f'\n价格跳跃: {price_jump:.1%}')

if price_jump > 0.30:
    print('✗ 仍然存在价格跳跃问题')
else:
    print('✓ 数据质量正常')
"
```

### 2. 测试技术指标

```bash
# 启动Dashboard
streamlit run dashboard/app.py

# 查询600839，查看ATR是否正常
```

### 3. 如果问题仍存在

说明数据源本身有问题，需要：
1. 检查CSV原始文件
2. 检查复权因子文件
3. 检查update_offline_data.py的复权逻辑

---

## ⚡ 快速诊断

```bash
cd /home/niez01/Documents/projects/dev/quant_data

# 一键检查所有2026年数据的质量
python -c "
import pandas as pd
from pathlib import Path

backup_dir = sorted(Path('data').glob('warehouse_backup_*'))[-1]
df = pd.read_parquet(backup_dir / 'stock_daily/year=2026/data.parquet')

# 按股票统计价格跳跃
results = []
for symbol in df['symbol'].unique():
    df_symbol = df[df['symbol'] == symbol].sort_values('trade_date')
    max_jump = df_symbol['close'].pct_change().abs().max()
    if max_jump > 0.30:
        results.append({'symbol': symbol, 'max_jump': max_jump})

if results:
    results_df = pd.DataFrame(results).sort_values('max_jump', ascending=False)
    print(f'发现 {len(results)} 只股票存在异常价格跳跃:')
    print(results_df.head(20).to_string())
else:
    print('✓ 所有股票数据质量正常')
"
```

---

**重要提示**：严格模式会让问题暴露出来，这是好事！只有发现问题才能真正解决问题。
