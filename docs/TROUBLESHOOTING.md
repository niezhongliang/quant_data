# 故障排查指南

> 常见问题快速诊断和解决

## 快速索引

| 问题分类 | 跳转 |
|----------|------|
| 🔌 连接问题 | [连接错误](#连接错误) |
| 🔒 并发锁冲突 | [锁冲突](#锁冲突) |
| 📊 数据问题 | [数据异常](#数据异常) |
| ⚡ 性能问题 | [性能下降](#性能下降) |
| 🔄 更新失败 | [更新错误](#更新错误) |
| 📈 指标异常 | [指标计算](#指标计算异常) |

---

## 连接错误

### 问题1：无法导入模块

**症状**：
```python
ImportError: No module named 'client'
```

**原因**：包未安装或路径问题

**解决**：

```bash
# 方法1：重新安装
cd /home/niez01/Documents/projects/dev/quant_data
pip install -e .

# 方法2：检查路径
python -c "import sys; print('\n'.join(sys.path))"

# 方法3：清除缓存后重装
find . -type d -name __pycache__ -exec rm -rf {} +
find . -type f -name "*.pyc" -delete
pip install -e . --force-reinstall --no-deps
```

### 问题2：数据库文件不存在

**症状**：
```
FileNotFoundError: master.duckdb not found
```

**解决**：

```bash
# 1. 检查文件
ls -lh data/*.duckdb

# 2. 如果不存在，运行数据更新
python scripts/update_offline_data.py --full

# 3. 如果有备份，恢复
cp data/backups/master_最新.duckdb data/master.duckdb
```

### 问题3：DuckDB 连接失败

**症状**：
```
duckdb.IOException: Failed to open database
```

**原因**：文件损坏或权限问题

**解决**：

```bash
# 1. 检查权限
ls -la data/master.duckdb

# 2. 修复权限
chmod 644 data/master.duckdb

# 3. 如果损坏，从备份恢复
cp data/backups/master_最新.duckdb data/master.duckdb

# 4. 重建视图
python -c "
from core.storage import StorageManager
from config import WAREHOUSE_DIR, DUCKDB_PATH
storage = StorageManager(WAREHOUSE_DIR, DUCKDB_PATH)
storage.create_all_views()
"
```

## 锁冲突

### 问题4：Streamlit 运行时其他程序报锁错误

**症状**：
```
IO Error: Could not set lock on file "master.duckdb": 
Conflicting lock is held
```

**原因**：多个进程同时访问主库

**解决**（已自动配置，但如果仍报错）：

```bash
# 1. 检查是否使用只读副本
python -c "
from client import get_client
client = get_client()
print(f'数据库: {client.ds.storage.duckdb_path}')
print(f'只读: {client.ds.storage.read_only}')
"

# 2. 如果副本不存在，创建
python scripts/backup_database.py --action replica

# 3. 验证副本
python scripts/backup_database.py --action verify

# 4. 重新安装包
pip install -e . --force-reinstall --no-deps

# 5. 测试并发
python tests/test_concurrency.py --test readonly
```

**预期结果**：
- 数据库路径：`master_readonly.duckdb`
- 只读模式：`True`
- 测试通过：✓

### 问题5：数据更新时报锁错误

**症状**：更新脚本报错，无法写入

**原因**：其他进程持有连接

**解决**：

```bash
# 1. 检查占用
lsof data/master.duckdb

# 2. 或使用 fuser
fuser data/master.duckdb

# 3. 关闭占用进程
# 找到 PID 后
kill -9 <PID>

# 4. 重新更新
python scripts/update_offline_data.py
```

## 数据异常

### 问题6：查询返回空数据

**症状**：
```python
df = client.get_price("600839", "20260101", "20260118")
# df 为空
```

**诊断**：

```python
from client import get_client

client = get_client()

# 1. 检查股票代码是否存在
all_symbols = client.get_all_symbols()
if "600839" not in all_symbols:
    print("股票代码不存在")

# 2. 检查数据范围
min_date, max_date = client.get_date_range()
print(f"数据范围: {min_date} ~ {max_date}")

# 3. 检查该股票的数据范围
sql = "SELECT MIN(trade_date), MAX(trade_date) FROM v_stock_daily WHERE symbol='600839'"
result = client.query(sql)
print(result)
```

**解决**：
- 如果股票不存在：更新数据
- 如果日期范围不对：调整查询日期
- 如果该股票无数据：检查数据源

### 问题7：价格数据异常

**症状**：价格突然跳跃，如 162.19 → 10.19

**原因**：数据混合了复权和未复权

**诊断**：

```python
# 检查价格跳跃
from client import get_client

client = get_client()
df = client.get_price("600839", "20250101", "20260118")

# 计算价格变化
df['price_change'] = df['close'].pct_change().abs()
extreme = df[df['price_change'] > 0.30]  # 30%阈值

if not extreme.empty:
    print("发现异常价格跳跃:")
    print(extreme[['close', 'price_change']])
```

**解决**：

```bash
# 1. 检查数据质量
python scripts/maintenance/diagnose_data_quality.py

# 2. 如果需要，重建数据库
python scripts/maintenance/rebuild_database.py

# 3. 更新数据
python scripts/update_offline_data.py --full
```

### 问题8：重复数据

**症状**：同一日期有多条记录

**诊断**：

```python
from client import get_client

client = get_client()

# 检查重复
sql = """
SELECT trade_date, symbol, COUNT(*) as cnt
FROM v_stock_daily
WHERE symbol = '600839'
GROUP BY trade_date, symbol
HAVING COUNT(*) > 1
"""

duplicates = client.query(sql)
print(duplicates)
```

**解决**：

已自动去重（`drop_duplicates(subset=["trade_date", "symbol"], keep="last")`），如果仍有问题：

```bash
# 强制全量更新
python scripts/update_offline_data.py --full
```

## 性能下降

### 问题9：查询变慢

**症状**：查询耗时从 50ms 增加到 5s

**诊断**：

```python
import time
from client import get_client

client = get_client()

start = time.time()
df = client.get_price("600839", "20250101", "20260118")
elapsed = time.time() - start

print(f"查询耗时: {elapsed:.3f}s")
print(f"记录数: {len(df)}")

if elapsed > 0.5:
    print("⚠️ 查询异常慢")
```

**解决**：

```bash
# 1. 优化数据库
python -c "
from core.storage import StorageManager
from config import WAREHOUSE_DIR, DUCKDB_PATH
storage = StorageManager(WAREHOUSE_DIR, DUCKDB_PATH)
storage.execute('VACUUM')
storage.execute('ANALYZE')
print('✓ 优化完成')
"

# 2. 检查 Parquet 文件数
find data/warehouse -name "*.parquet" | wc -l

# 3. 如果文件过多，考虑重建
python scripts/maintenance/rebuild_database.py
```

### 问题10：数据更新变慢

**症状**：更新从 2分钟增加到 30分钟

**原因**：
- CSV 文件过多
- 未使用增量模式
- Parquet 文件碎片化

**解决**：

```bash
# 1. 使用增量模式（默认）
python scripts/update_offline_data.py

# 2. 清理旧 CSV
find data/raw -name "*.csv" -mtime +7 -delete

# 3. 检查进程数
ps aux | grep python | wc -l

# 4. 如果太慢，检查日志
tail -100 logs/update.log
```

## 更新错误

### 问题11：解压失败

**症状**：
```
✗ 解压失败: xxx.zip: incorrect password
```

**原因**：加密密码生成错误或文件损坏

**解决**：

```bash
# 1. 检查 zip 文件
file data/raw/1d/202601/xxx.zip

# 2. 手动测试密码
python -c "
import hashlib
filename = 'xxx.zip'
salt = 'vvtr123!@#qwe'
password = hashlib.sha256(f'{filename}{salt}'.encode()).hexdigest()
print(f'密码: {password}')
"

# 3. 重新下载文件（如果损坏）
```

### 问题12：CSV 解析失败

**症状**：
```
ParserError: Error tokenizing data
```

**解决**：

```bash
# 1. 检查 CSV 文件
head -20 /path/to/problematic.csv

# 2. 查看编码
file -i /path/to/problematic.csv

# 3. 跳过问题文件（手动修复后再导入）
# 或删除重新下载
rm /path/to/problematic.csv
```

### 问题13：复权因子缺失

**症状**：日志显示 "复权失败，使用原始数据"

**影响**：该股票数据未复权

**解决**：

```bash
# 1. 检查复权因子文件
ls /path/to/adjust_factor/600839.csv

# 2. 如果缺失，从数据源补充
# 3. 重新运行更新
python scripts/update_offline_data.py --full
```

## 指标计算异常

### 问题14：ATR 值异常大

**症状**：ATR = 20+，但股价只有 10 元

**原因**：底层数据有价格跳跃

**诊断**：

```python
from client import get_client
from core.indicators import calculate_atr

client = get_client()
df = client.get_price("600839", "20260101", "20260118")

# 检查价格跳跃
df['price_jump'] = df['close'].diff().abs()
print(df[df['price_jump'] > df['close'] * 0.3])

# 计算 ATR
df['atr'] = calculate_atr(df, period=14)
print(df[['close', 'atr']].tail())
```

**解决**：修复底层数据（参考问题7）

### 问题15：ADX 计算错误

**症状**：ADX 为 NaN 或异常值

**原因**：数据不足或包含 NaN

**解决**：

```python
from client import get_client
from core.indicators import calculate_adx

client = get_client()

# 确保至少有 30 天数据（ADX 需要足够数据）
df = client.get_price("600839", "20250101", "20260118")

if len(df) < 30:
    print("数据不足，至少需要30天")
else:
    df['adx'], df['plus_di'], df['minus_di'] = calculate_adx(df, period=14)
    print(df[['adx', 'plus_di', 'minus_di']].tail())
```

## Dashboard 问题

### 问题16：Streamlit 启动失败

**症状**：
```
ModuleNotFoundError: No module named 'streamlit'
```

**解决**：

```bash
# 安装依赖
pip install streamlit plotly

# 或使用 requirements.txt
pip install -r requirements.txt
```

### 问题17：Dashboard 图表不显示

**症状**：K线图为空或报错

**诊断**：
- 检查日期输入是否有效
- 检查股票代码是否存在
- 查看浏览器控制台错误

**解决**：
- 调整日期范围
- 验证股票代码
- 清除浏览器缓存

## 环境问题

### 问题18：conda 环境激活失败

**症状**：
```
conda: command not found
```

**解决**：

```bash
# 检查 conda 路径
which conda

# 如果未初始化
~/anaconda3/bin/conda init bash
source ~/.bashrc

# 激活环境
conda activate backtrader
```

### 问题19：Python 版本不兼容

**症状**：语法错误或模块不支持

**要求**：Python 3.8+

**解决**：

```bash
# 检查版本
python --version

# 创建新环境（如果需要）
conda create -n backtrader python=3.10
conda activate backtrader
pip install -r requirements.txt
```

## 权限问题

### 问题20：权限被拒绝

**症状**：
```
PermissionError: Permission denied
```

**解决**：

```bash
# 检查文件权限
ls -la data/

# 修复权限
chmod -R 755 data/
chmod 644 data/*.duckdb

# 检查目录所有权
ls -ld data/
```

## 诊断工具

### 综合诊断

```bash
# 运行诊断脚本
cat > diagnose.sh << 'EOF'
#!/bin/bash
echo "========== 系统诊断 =========="

echo "1. Python 环境:"
which python
python --version

echo -e "\n2. 包安装:"
pip show quant-data | grep Location

echo -e "\n3. 数据库文件:"
ls -lh data/*.duckdb

echo -e "\n4. 磁盘空间:"
df -h data/

echo -e "\n5. 数据范围:"
python -c "
from client import get_client
try:
    client = get_client()
    min_d, max_d = client.get_date_range()
    symbols = client.get_all_symbols()
    print(f'日期: {min_d} ~ {max_d}')
    print(f'股票: {len(symbols)} 只')
except Exception as e:
    print(f'错误: {e}')
"

echo -e "\n6. 并发测试:"
python tests/test_concurrency.py --test readonly

echo -e "\n========== 诊断完成 =========="
EOF

chmod +x diagnose.sh
./diagnose.sh
```

### 数据质量检查

```bash
python scripts/maintenance/diagnose_data_quality.py
```

### 性能测试

```bash
python tests/test_concurrency.py --test all
```

## 获取帮助

如果以上方法都无法解决：

1. **查看日志**：
   ```bash
   tail -100 logs/update.log
   tail -100 logs/error.log
   ```

2. **查看历史文档**：
   - [docs/archive/](archive/) - 已解决问题的详细记录

3. **运行诊断**：
   ```bash
   ./diagnose.sh
   ```

4. **提供信息**：
   - 错误信息完整堆栈
   - 诊断脚本输出
   - 相关日志

---

**持续更新**：遇到新问题解决后，请补充到本文档
