# 数据质量问题修复方案

## 📋 问题描述

用户发现 600839 在 2026-01-16 的 ATR 值异常：
- 收盘价：10.20
- ATR：20.27（占价格 198%）
- 原因：数据从 162.19 跳到 10.19（跳跃 93.7%）

**核心问题**：数据混合（复权前后数据混在一起）

## ❌ 错误的解决方案（已回退）

我一开始的做法是在 `core/indicators.py` 中过滤掉异常跳跃：
```python
# 错误做法：掩盖问题而不是解决问题
if price_jump > 0.5:
    # 只使用跳跃后的数据
    df = df.iloc[jump_position:]
```

**为什么错误**：
- ✗ 掩盖数据质量问题
- ✗ 用户看不到真实的问题
- ✗ 问题继续存在，只是被隐藏了

## ✅ 正确的解决方案（当前）

### 理念：让系统报错，暴露问题

```python
# 严格模式：发现数据质量问题立即报错
if price_jump > 0.30:
    raise DataQualityError(f"价格跳跃 {price_jump:.1%}")
```

**为什么正确**：
- ✓ 强制用户面对真实的数据质量问题
- ✓ 从根本上解决问题，而不是掩盖
- ✓ 确保数据库中的数据是干净的

---

## 🔧 使用流程

### Step 1: 快速诊断

```bash
cd /home/niez01/Documents/projects/dev/quant_data

# 诊断当前数据质量
python scripts/diagnose_data_quality.py
```

**输出示例**：
```
==================================================================
数据质量快速诊断
==================================================================

检查 2026 年数据...
  记录数: 100,000
  股票数: 5,000

==================================================================
诊断报告
==================================================================

1. 价格跳跃检查 (>30%):
  ✗ 发现 15 只股票存在价格跳跃
  
  最严重的10只:
    600839 @ 2026-01-14: 跳跃 93.7%
    603058 @ 2026-01-10: 跳跃 92.4%
    ...

✗ 发现 23 个数据质量问题

建议操作:
  1. 运行数据库重建脚本（严格模式）:
     python scripts/rebuild_database.py
```

### Step 2: 重建数据库

```bash
# 严格模式：发现问题立即报错
python scripts/rebuild_database.py
```

**预期结果**：

#### 情况A：数据源有问题（最可能）

```
[ERROR] 【价格跳跃】600839 @ 2026-01-14: 162.19 -> 10.19 (变化 93.7%)
=========================================================
严格模式：发现数据质量问题，停止重建
=========================================================

✗ 数据库重建失败，请修复数据质量问题后重试
```

**说明**：源数据本身就是混合的，需要修复源数据

#### 情况B：数据源正常（理想）

```
=========================================================
重建完成
=========================================================
总股票数: 5000
通过检查: 5000
未通过: 0

✓ 数据库重建成功!
```

### Step 3: 修复源数据问题

如果重建失败，说明需要检查：

#### 3.1 检查原始CSV文件

```bash
# 查看原始数据
ls -lh /home/niez01/Documents/projects/dev/quant/quant/cache/1d/202601/

# 手动检查600839的原始数据
# 确认是否CSV本身就混合了复权前后的数据
```

#### 3.2 检查复权因子

```bash
# 查看复权因子文件
cat /home/niez01/Documents/projects/dev/quant/quant/cache/adjust_factor/600839.csv

# 确认复权因子是否正确
```

#### 3.3 检查update脚本

```bash
# 查看复权逻辑
vim scripts/update_offline_data.py

# 重点检查 apply_adjust_factors 函数
# 确认复权计算是否正确
```

### Step 4: 根据诊断结果修复

#### 如果是CSV源数据混合

```bash
# 重新获取正确的源数据
# 或者只保留最新的一批数据
```

#### 如果是复权因子错误

```bash
# 更新正确的复权因子文件
# 然后重新运行update脚本
python scripts/update_offline_data.py --full
```

#### 如果是update脚本bug

```bash
# 修复update_offline_data.py的复权逻辑
# 然后重新运行
python scripts/update_offline_data.py --full
```

### Step 5: 重新运行重建

```bash
# 修复源数据后，重新重建数据库
python scripts/rebuild_database.py
```

---

## 📊 数据质量检查项

重建脚本会执行以下严格检查：

### 1. 价格跳跃（Threshold: 30%）

```python
# 单日涨跌幅不应该超过30%（除非真的停牌很久）
price_change = df['close'].pct_change().abs()
if price_change.max() > 0.30:
    raise DataQualityError("价格异常跳跃")
```

### 2. 重复数据

```python
# (trade_date, symbol) 不应该重复
duplicates = df.duplicated(subset=['trade_date', 'symbol'])
if duplicates.any():
    raise DataQualityError("存在重复数据")
```

### 3. 缺失值

```python
# 关键字段不应该有空值
key_columns = ['open', 'high', 'low', 'close', 'volume']
for col in key_columns:
    if df[col].isna().any():
        raise DataQualityError(f"{col} 有缺失值")
```

### 4. 价格逻辑

```python
# 价格关系应该合理
if (df['high'] < df['low']).any():
    raise DataQualityError("high < low")
    
if ((df['close'] > df['high']) | (df['close'] < df['low'])).any():
    raise DataQualityError("close 超出 [low, high]")
```

---

## 🎯 工具脚本

| 脚本 | 用途 |
|------|------|
| `scripts/diagnose_data_quality.py` | 快速诊断数据质量问题 |
| `scripts/rebuild_database.py` | 重建数据库（严格模式） |
| `scripts/update_offline_data.py` | 更新数据（检查此脚本的复权逻辑） |

---

## 📚 文档

| 文档 | 内容 |
|------|------|
| `docs/rebuild_database_guide.md` | 完整的重建指南 |
| `docs/atr_adx_fix.md` | ATR/ADX问题说明 |
| `docs/fix_duplicate_and_performance.md` | 数据去重和性能优化 |

---

## ⚠️ 重要提示

1. **备份自动进行**：重建脚本会自动备份旧数据

2. **严格模式是好的**：发现问题立即报错，这是好事

3. **不要用非严格模式**：除非确认问题不重要

4. **从根本解决问题**：
   - ❌ 不要过滤异常值
   - ❌ 不要掩盖问题
   - ✅ 修复源数据
   - ✅ 确保数据质量

---

## 🚀 快速命令

```bash
cd /home/niez01/Documents/projects/dev/quant_data

# 1. 诊断
python scripts/diagnose_data_quality.py

# 2. 重建（会暴露问题）
python scripts/rebuild_database.py

# 3. 如果失败，检查源数据
# 然后修复源数据，重新运行update脚本

# 4. 再次重建
python scripts/rebuild_database.py
```

---

**核心理念**：数据质量问题应该让系统报错，而不是默默过滤掉。只有暴露问题，才能真正解决问题。
