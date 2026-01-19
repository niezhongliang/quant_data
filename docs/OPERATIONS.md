# 运维手册

> 日常运维、监控和维护指南

## 目录

1. [日常运维](#日常运维)
2. [监控检查](#监控检查)
3. [备份策略](#备份策略)
4. [性能优化](#性能优化)
5. [故障恢复](#故障恢复)

---

## 日常运维

### 每日任务

#### 1. 数据更新

```bash
# 增量更新（推荐）
cd /home/niez01/Documents/projects/dev/quant_data
conda activate backtrader
export PYTHONPATH="/home/niez01/Documents/projects/dev/quant/quant"
python scripts/update_offline_data.py
```

**检查点**：
- ✅ 解压文件数量
- ✅ 更新记录数
- ✅ 耗时是否正常（< 2分钟）
- ✅ 无错误日志

#### 2. 验证数据

```bash
# 快速验证
python -c "
from client import get_client
client = get_client()
min_date, max_date = client.get_date_range()
symbols = client.get_all_symbols()
print(f'数据范围: {min_date} ~ {max_date}')
print(f'股票数量: {len(symbols)}')
"
```

### 每周任务

#### 1. 完整备份

```bash
# 每周日备份（保留30天）
python scripts/backup_database.py --action backup --keep-days 30
```

#### 2. 数据验证

```bash
# 验证主库和副本一致性
python scripts/backup_database.py --action verify
```

#### 3. 日志检查

```bash
# 查看更新日志
tail -n 100 logs/update.log

# 查看错误
grep -i "error" logs/update.log | tail -20
```

### 定时任务配置

```bash
crontab -e
```

```cron
# 环境变量
PYTHONPATH=/home/niez01/Documents/projects/dev/quant/quant
PATH=/home/niez01/anaconda3/envs/backtrader/bin:$PATH

# 每天收盘后更新数据（周一到周五 18:00）
0 18 * * 1-5 cd /home/niez01/Documents/projects/dev/quant_data && python scripts/update_offline_data.py >> logs/update.log 2>&1

# 每小时同步只读副本
0 * * * * cd /home/niez01/Documents/projects/dev/quant_data && python scripts/backup_database.py --action replica >> logs/replica.log 2>&1

# 每周日凌晨3点完整备份
0 3 * * 0 cd /home/niez01/Documents/projects/dev/quant_data && python scripts/backup_database.py --action backup --keep-days 30 >> logs/backup.log 2>&1

# 每天凌晨4点清理旧日志（保留30天）
0 4 * * * find /home/niez01/Documents/projects/dev/quant_data/logs -name "*.log" -mtime +30 -delete
```

## 监控检查

### 数据完整性

```python
# scripts/maintenance/check_data_health.py
from client import get_client
from datetime import datetime, timedelta

def check_data_health():
    client = get_client()
    
    # 1. 检查日期范围
    min_date, max_date = client.get_date_range()
    print(f"数据范围: {min_date} ~ {max_date}")
    
    # 2. 检查最新日期（不应超过3天）
    latest = datetime.strptime(max_date, "%Y-%m-%d")
    days_old = (datetime.now() - latest).days
    
    if days_old > 3:
        print(f"⚠️ 警告: 数据过期 {days_old} 天")
    else:
        print(f"✓ 数据更新正常（{days_old} 天前）")
    
    # 3. 检查股票数量
    symbols = client.get_all_symbols()
    print(f"股票数量: {len(symbols)}")
    
    if len(symbols) < 4000:
        print("⚠️ 警告: 股票数量偏少")
    else:
        print("✓ 股票数量正常")
    
    # 4. 检查最近交易日数据
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y%m%d")
    df = client.get_price("000001", yesterday, yesterday)
    
    if df.empty:
        print(f"⚠️ 警告: {yesterday} 无数据")
    else:
        print(f"✓ 最近交易日数据正常")

if __name__ == "__main__":
    check_data_health()
```

运行：
```bash
python scripts/maintenance/check_data_health.py
```

### 数据库大小监控

```bash
# 检查数据库文件大小
du -sh data/*.duckdb
du -sh data/warehouse/

# 检查磁盘空间
df -h data/
```

**正常范围**：
- `master.duckdb`: 50-200 MB
- `warehouse/`: 500 MB - 2 GB（视数据量）

### 性能监控

```python
# 测试查询性能
import time
from client import get_client

client = get_client()

start = time.time()
df = client.get_price("600839", "20250101", "20260118")
elapsed = time.time() - start

print(f"查询耗时: {elapsed:.3f}s")
print(f"记录数: {len(df)}")

if elapsed > 0.1:
    print("⚠️ 警告: 查询速度异常")
else:
    print("✓ 查询性能正常")
```

## 备份策略

### 备份类型

| 类型 | 频率 | 保留时间 | 用途 |
|------|------|----------|------|
| 只读副本 | 每小时 | 实时覆盖 | 并发查询 |
| 完整备份 | 每周 | 30天 | 数据恢复 |
| 归档备份 | 每月 | 永久 | 历史存档 |

### 备份脚本

```bash
#!/bin/bash
# backup_weekly.sh

cd /home/niez01/Documents/projects/dev/quant_data

# 1. 完整备份
python scripts/backup_database.py --action backup --keep-days 30

# 2. 验证备份
python scripts/backup_database.py --action verify

# 3. 备份到远程（可选）
# rsync -avz data/backups/ remote_server:/backup/quant_data/

echo "✓ 备份完成"
```

### 恢复数据

```bash
# 1. 列出备份
ls -lh data/backups/

# 2. 恢复备份（示例）
cp data/master.duckdb data/master.duckdb.old  # 备份当前
cp data/backups/master_20260118_030000.duckdb data/master.duckdb

# 3. 验证恢复
python scripts/backup_database.py --action verify

# 4. 重建视图
python -c "
from core.storage import StorageManager
from config import WAREHOUSE_DIR, DUCKDB_PATH
storage = StorageManager(WAREHOUSE_DIR, DUCKDB_PATH)
storage.create_all_views()
print('✓ 视图重建完成')
"

# 5. 同步只读副本
python scripts/backup_database.py --action replica
```

## 性能优化

### 数据库优化

```python
# 定期执行（每月一次）
from core.storage import StorageManager
from config import WAREHOUSE_DIR, DUCKDB_PATH

storage = StorageManager(WAREHOUSE_DIR, DUCKDB_PATH)

# 1. VACUUM（压缩数据库）
storage.execute("VACUUM")

# 2. ANALYZE（更新统计信息）
storage.execute("ANALYZE")

storage.close()
print("✓ 数据库优化完成")
```

### Parquet 文件维护

```bash
# 检查碎片化
find data/warehouse -name "*.parquet" | wc -l

# 如果文件过多（> 1000），考虑合并
python scripts/maintenance/compact_parquet.py
```

### 清理临时文件

```bash
# 清理解压后的 CSV（数据已导入 Parquet）
find data/raw -name "*.csv" -mtime +7 -delete

# 清理旧日志
find logs -name "*.log" -mtime +30 -delete
```

## 故障恢复

### 情况1：数据库损坏

**症状**：查询报错，无法连接

**解决**：

```bash
# 1. 检查文件
ls -lh data/master.duckdb

# 2. 从备份恢复
cp data/backups/master_最新.duckdb data/master.duckdb

# 3. 验证
python scripts/backup_database.py --action verify

# 4. 同步副本
python scripts/backup_database.py --action replica
```

### 情况2：只读副本不同步

**症状**：查询数据过旧

**解决**：

```bash
# 重新创建副本
python scripts/backup_database.py --action replica

# 验证
python scripts/backup_database.py --action verify
```

### 情况3：数据更新失败

**症状**：定时任务报错，数据未更新

**诊断**：

```bash
# 1. 查看日志
tail -100 logs/update.log

# 2. 手动运行
python scripts/update_offline_data.py

# 3. 检查数据源
ls -lh /path/to/data/source/1d/

# 4. 检查磁盘空间
df -h
```

**常见原因**：
- 数据源文件缺失
- 磁盘空间不足
- 权限问题
- Python 环境问题

### 情况4：性能下降

**症状**：查询变慢，更新变慢

**诊断**：

```bash
# 1. 检查数据库大小
du -sh data/*.duckdb

# 2. 检查 Parquet 文件数量
find data/warehouse -name "*.parquet" | wc -l

# 3. 运行性能测试
python tests/test_concurrency.py --test all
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
"

# 2. 重建数据库（如果严重）
python scripts/maintenance/rebuild_database.py
```

## 维护清单

### 每日检查

- [ ] 数据更新是否成功
- [ ] 日志是否有错误
- [ ] 最新日期是否正确

### 每周检查

- [ ] 完整备份
- [ ] 验证备份
- [ ] 查看磁盘空间
- [ ] 检查性能

### 每月检查

- [ ] 数据库优化（VACUUM）
- [ ] 清理旧文件
- [ ] 归档备份
- [ ] 审查日志

### 季度检查

- [ ] 全面性能测试
- [ ] 数据完整性审计
- [ ] 文档更新
- [ ] 架构审查

## 监控脚本示例

```bash
#!/bin/bash
# monitor.sh - 综合监控脚本

cd /home/niez01/Documents/projects/dev/quant_data

echo "========== 数据库健康检查 =========="

# 1. 检查文件
echo "数据库文件:"
ls -lh data/*.duckdb

# 2. 检查数据范围
echo -e "\n数据范围:"
python scripts/maintenance/check_data_health.py

# 3. 检查磁盘空间
echo -e "\n磁盘空间:"
df -h data/

# 4. 检查最近更新
echo -e "\n最近更新:"
tail -5 logs/update.log

# 5. 性能测试
echo -e "\n性能测试:"
python -c "
import time
from client import get_client
client = get_client()
start = time.time()
df = client.get_price('600839', '20250101', '20260118')
print(f'查询耗时: {time.time()-start:.3f}s, 记录数: {len(df)}')
"

echo -e "\n========== 检查完成 =========="
```

## 相关文档

- [使用手册](USAGE.md) - 基础使用
- [故障排查](TROUBLESHOOTING.md) - 常见问题
- [历史文档](archive/) - 已解决问题参考

---

**运维支持**：定期审查本文档，确保流程有效
