# 性能对比分析：原版 vs 当前版本

## 🔍 关键差异

### 1. 数据存储方式

**原版**：
```python
# 每个股票一个pkl文件
cache/1d_unadjusted/000001.pkl
cache/1d_unadjusted/000002.pkl
cache/1d_adjusted/000001.pkl
cache/1d_adjusted/000002.pkl
```

**当前版本**：
```python
# 所有数据在一个Parquet文件中
data/warehouse/stock_daily/year=2024/data.parquet  # 包含所有股票
data/warehouse/stock_daily/year=2025/data.parquet
```

**性能影响**：
- ✓ 原版：增量更新只需读写单个pkl文件
- ✗ 当前版本：每次去重要加载整个年度的Parquet文件

---

### 2. 增量更新策略

**原版**：
```python
# 只处理有新数据的股票
updated_symbols = update_unadjusted_data_auto(...)  # 返回有更新的股票集合
update_adjusted_data(..., target_symbols=updated_symbols)  # 只复权这些股票
```

**当前版本**：
```python
# 处理所有读取到的股票
df = parse_csv_snapshots(...)  # 读取所有CSV
df = apply_adjust_factors(df, ...)  # 对所有股票应用复权
```

**性能影响**：
- ✓ 原版：增量更新时只处理变化的股票（可能只有10-100只）
- ✗ 当前版本：每次处理所有股票（5000+只）

---

### 3. 复权计算

**原版**：
```python
# 简单直接
factors = af['adj_factor'].reindex(df.index, method='ffill')  # pandas内置，快
scale_series = factors / latest_factor
df_adj[col] = df_adj[col] * scale_series
```

**当前版本**：
```python
# 使用EWM，但逻辑基本相同
factors = factor_df[["trade_date", "adj_factor"]].drop_duplicates("trade_date")
df = df.merge(factor_df, on="trade_date", how="left")
df["adj_factor"] = df["adj_factor"].ffill()
```

**性能影响**：
- 两者差不多，但原版用reindex更简洁

---

### 4. 并发处理

**原版**：
```python
# 单线程顺序处理
for fname in files_to_process:
    # 处理单个文件
```

**当前版本**：
```python
# 多进程处理
with ProcessPoolExecutor(max_workers=8) as executor:
    # 创建8个进程
```

**性能影响**：
- ✓ 原版：无进程创建开销，IO密集型任务够用
- ✗ 当前版本：进程创建/销毁开销大，数据量小时反而慢

---

## 📊 性能测试场景

### 场景1：日常增量更新（最常见）

```
假设：
- 总股票数：5000只
- 有新数据：50只（1%）
- 每只新数据：1-5条记录
```

**原版耗时**：
```
1. 解压zip：1秒
2. 读取CSV：2秒
3. 写pkl（50只）：1秒
4. 复权（50只）：2秒
总计：~6秒
```

**当前版本耗时**：
```
1. 解压zip（4线程）：0.5秒
2. 读取CSV：2秒
3. 复权（5000只，8进程）：20秒  ← 瓶颈
4. Parquet去重+写入：5秒
总计：~27秒
```

**差异原因**：当前版本处理了5000只，原版只处理50只

---

### 场景2：全量重建

```
假设：
- 总股票数：5000只
- 历史数据：每只1000条记录
```

**原版耗时**：
```
1. 读取所有CSV：30秒
2. 写pkl（5000只）：20秒
3. 复权（5000只）：60秒
总计：~110秒
```

**当前版本耗时**：
```
1. 读取所有CSV：30秒
2. 复权（5000只，8进程）：40秒  ← 多进程加速
3. Parquet写入：15秒
总计：~85秒
```

**差异原因**：全量时多进程有优势

---

## 🎯 性能问题根源

### 问题1：增量更新时处理了全部股票

当前版本的逻辑：
```python
# update_offline_data()
df = parse_csv_snapshots(snapshot_dir, months)  # 读取最近2个月的所有CSV
df = apply_adjust_factors(df, adjust_factor_dir)  # 对所有股票复权
```

即使只有50只股票有新数据，也会重新处理这50只的所有历史数据。

### 问题2：Parquet去重开销大

```python
# storage.save_parquet()
if mode == "append" and file_path.exists():
    existing = pd.read_parquet(file_path)  # 加载整个年度数据
    combined = pd.concat([existing, group_df])
    group_df = combined.drop_duplicates(...)  # 在内存中去重
```

每个年度的Parquet文件可能有数百万条记录。

### 问题3：多进程开销未必值得

对于增量更新（50只股票），创建8个进程的开销 > 单线程处理的时间。

---

## ✅ 优化建议

### 方案1：保持Parquet，优化更新逻辑（推荐）

```python
# 只处理真正有新数据的股票
def update_offline_data_smart(snapshot_dir, adjust_factor_dir, storage, incremental):
    # 1. 读取CSV
    df = parse_csv_snapshots(snapshot_dir, months)
    
    # 2. 找出有新数据的股票
    new_symbols = df['symbol'].unique()
    logger.info(f"发现 {len(new_symbols)} 只股票有新数据")
    
    # 3. 只对这些股票复权
    df = apply_adjust_factors(df, adjust_factor_dir)
    
    # 4. 智能保存：只更新有变化的股票
    storage.save_parquet_smart(df, ...)
```

### 方案2：双模式存储（兼顾两者）

```python
# pkl: 用于增量更新（保留原版逻辑）
# Parquet: 用于查询和分析（性能好）

# 增量更新时用pkl
if incremental:
    update_via_pkl()  # 原版逻辑
    sync_pkl_to_parquet()  # 定期同步
    
# 全量重建时用Parquet
else:
    update_via_parquet()  # 当前逻辑
```

### 方案3：减少多进程使用

```python
# 根据数据量决定是否用多进程
if len(symbols) < 100:
    # 单线程足够快
    for symbol in symbols:
        apply_adjust(symbol)
else:
    # 多进程加速
    with ProcessPoolExecutor() as executor:
        ...
```

---

## 📝 结论

1. **原版更快的原因**：
   - 增量更新时只处理有新数据的股票
   - pkl分文件存储，无需加载全部数据
   - 单线程简单直接，无进程开销

2. **当前版本慢的原因**：
   - 增量更新时处理了所有股票
   - Parquet去重要加载整个文件
   - 多进程对小数据集反而慢

3. **建议**：
   - 保留Parquet存储（查询性能好）
   - 优化增量更新逻辑（只处理有新数据的股票）
   - 根据数据量动态选择单/多进程

---

**下一步**：我可以重写 `update_offline_data.py`，结合两者优点。
