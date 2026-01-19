# DuckDB 并发问题解决方案

## 1. 问题描述

当 Streamlit dashboard 打开时，其他仓库调用查询会报 DuckDB 锁错误：

```
duckdb.IOException: Could not set lock on file "master.duckdb": Resource temporarily unavailable
```

**原因**：
- DuckDB 默认是单写多读模式
- Streamlit 持有的连接可能阻塞其他进程
- 多个进程同时访问同一数据库文件

## 2. 解决方案

### 方案 1：只读模式连接（推荐）

**原理**：查询操作使用只读连接，不会阻塞写入

**修改点**：
1. `StorageManager` 支持 `read_only=True` 参数
2. `DataService` 默认使用只读模式
3. 客户端自动使用只读连接

**使用方法**：

```python
# 其他仓库的查询（自动只读）
from client import get_client

client = get_client()
df = client.get_price("600839", "20260101", "20260118")
# ✓ 不会被 Streamlit 阻塞
```

**Dashboard 也使用只读模式**（已自动配置）：

```python
# dashboard/app.py 自动使用只读模式
ds = DataService(read_only=True)  # 默认值
```

### 方案 2：只读副本（隔离更彻底）

**原理**：创建独立的只读数据库副本，完全避免锁冲突

**步骤 1：创建只读副本**

```bash
cd /home/niez01/Documents/projects/dev/quant_data
python scripts/backup_database.py --action replica
```

这将创建 `data/master_readonly.duckdb` 只读副本。

**步骤 2：配置使用副本**

修改 `config.py`：

```python
# 主库（用于写入）
DUCKDB_PATH = DATA_DIR / "master.duckdb"

# 只读副本（用于查询）
DUCKDB_READONLY_PATH = DATA_DIR / "master_readonly.duckdb"
```

修改 `client.py`：

```python
from config import DUCKDB_READONLY_PATH

class QuantDataClient:
    def __init__(self):
        # 使用只读副本
        self.ds = DataService(
            storage=StorageManager(WAREHOUSE_DIR, DUCKDB_READONLY_PATH, read_only=True)
        )
```

**步骤 3：定期更新副本**（crontab）

```bash
# 每小时更新一次只读副本
0 * * * * cd /home/niez01/Documents/projects/dev/quant_data && python scripts/backup_database.py --action replica
```

### 方案 3：混合模式（最灵活）

- **数据更新**：使用主库（读写模式）
- **Dashboard**：使用方案1（只读模式）
- **策略查询**：使用方案2（只读副本）

## 3. 方案对比

| 方案 | 优点 | 缺点 | 适用场景 |
|------|------|------|----------|
| **方案1：只读模式** | 简单，无需额外配置 | 仍共享同一文件 | 轻量级，低并发 |
| **方案2：只读副本** | 完全隔离，无锁冲突 | 需定期同步，略有延迟 | 高并发，多用户 |
| **方案3：混合** | 灵活，按需选择 | 配置稍复杂 | 生产环境 |

## 4. 具体配置

### 4.1 当前默认配置（方案1）

**已自动生效**，无需修改：

```python
# services/data_service.py
class DataService:
    def __init__(self, read_only: bool = True):  # ← 默认只读
        storage = StorageManager(WAREHOUSE_DIR, DUCKDB_PATH, read_only=read_only)
```

```python
# client.py
class QuantDataClient:
    def __init__(self):
        self.ds = DataService()  # ← 自动只读
```

**验证**：

```bash
cd /home/niez01/Documents/projects/dev/quant_data

# 1. 启动 Streamlit（终端1）
conda activate backtrader && export PYTHONPATH="/home/niez01/Documents/projects/dev/quant/quant"
streamlit run dashboard/app.py

# 2. 同时查询（终端2，另一个仓库）
cd /home/niez01/Documents/projects/dev/your_strategy_repo
python -c "
from client import get_client
client = get_client()
df = client.get_price('600839', '20260101', '20260118')
print('✓ 查询成功，无锁冲突:', len(df))
"
```

### 4.2 升级到方案2（推荐生产环境）

**步骤 1：创建只读副本**

```bash
python scripts/backup_database.py --action replica
```

**步骤 2：修改 `config.py`**

```python
# 在 config.py 末尾添加
DUCKDB_READONLY_PATH = DATA_DIR / "master_readonly.duckdb"
```

**步骤 3：修改 `client.py`**

```python
from config import WAREHOUSE_DIR, DUCKDB_READONLY_PATH

class QuantDataClient:
    def __init__(self):
        # 使用只读副本
        from core.storage import StorageManager
        readonly_storage = StorageManager(
            WAREHOUSE_DIR, 
            DUCKDB_READONLY_PATH, 
            read_only=True
        )
        self.ds = DataService(storage=readonly_storage)
```

**步骤 4：定期同步副本**

添加到 crontab：

```bash
crontab -e

# 每小时同步一次
0 * * * * cd /home/niez01/Documents/projects/dev/quant_data && /home/niez01/anaconda3/envs/backtrader/bin/python scripts/backup_database.py --action replica >> logs/replica_sync.log 2>&1
```

或在数据更新脚本后同步：

```bash
# scripts/update_offline_data.py 末尾添加
from scripts.backup_database import create_readonly_replica

# 更新完成后同步副本
create_readonly_replica(DUCKDB_PATH, DUCKDB_READONLY_PATH)
```

## 5. 备份管理

### 5.1 完整备份

```bash
# 备份主库（保留7天）
python scripts/backup_database.py --action backup --keep-days 7

# 自定义备份目录
python scripts/backup_database.py --action backup --backup-dir /path/to/backups
```

### 5.2 验证数据库

```bash
# 验证主库和副本
python scripts/backup_database.py --action verify
```

输出示例：

```
验证主库:
  views: ['v_stock_daily', 'v_etf_daily']
  size_mb: 245.67
  v_stock_daily_count: 8234567
  v_etf_daily_count: 123456

验证只读副本:
  views: ['v_stock_daily', 'v_etf_daily']
  size_mb: 245.67
  v_stock_daily_count: 8234567
  v_etf_daily_count: 123456
```

## 6. 性能监控

### 6.1 检查锁状态

```python
import psutil
import os

def check_db_locks():
    """检查数据库文件是否被锁定"""
    db_path = "/home/niez01/Documents/projects/dev/quant_data/data/master.duckdb"
    
    for proc in psutil.process_iter(['pid', 'name', 'open_files']):
        try:
            for file in proc.info['open_files'] or []:
                if db_path in file.path:
                    print(f"进程 {proc.info['pid']} ({proc.info['name']}) 正在使用数据库")
        except:
            pass

check_db_locks()
```

### 6.2 并发测试

```python
# test_concurrency.py
from concurrent.futures import ThreadPoolExecutor
from client import get_client
import time

def query_data(i):
    """并发查询测试"""
    start = time.time()
    client = get_client()
    df = client.get_price("600839", "20260101", "20260118")
    elapsed = time.time() - start
    print(f"查询 {i}: {len(df)} 行, 耗时 {elapsed:.2f}s")
    return len(df)

# 10个并发查询
with ThreadPoolExecutor(max_workers=10) as executor:
    results = list(executor.map(query_data, range(10)))

print(f"✓ 所有查询完成: {sum(results)} 条记录")
```

## 7. 常见问题

### Q1: 方案1 还是报锁错误？

**原因**：可能是旧代码缓存

**解决**：

```bash
# 1. 重新安装包
cd /home/niez01/Documents/projects/dev/quant_data
pip install -e . --force-reinstall --no-deps

# 2. 清除 Python 缓存
find . -type d -name __pycache__ -exec rm -rf {} +
find . -type f -name "*.pyc" -delete

# 3. 重启 Streamlit
```

### Q2: 只读副本数据不一致？

**原因**：副本未及时同步

**解决**：

```bash
# 手动同步
python scripts/backup_database.py --action replica

# 验证一致性
python scripts/backup_database.py --action verify
```

### Q3: 如何回滚到历史数据？

```bash
# 1. 查看备份
ls -lh data/backups/

# 2. 恢复备份
cp data/backups/master_20260118_180000.duckdb data/master.duckdb

# 3. 重建视图
python -c "
from core.storage import StorageManager
from config import WAREHOUSE_DIR, DUCKDB_PATH
storage = StorageManager(WAREHOUSE_DIR, DUCKDB_PATH)
storage.create_all_views()
print('✓ 视图重建完成')
"
```

## 8. 最佳实践

### 8.1 开发环境

```python
# 使用方案1（简单）
from client import get_client

client = get_client()  # 自动只读模式
df = client.get_price("600839")
```

### 8.2 生产环境

```python
# 使用方案2（稳定）
from core.storage import StorageManager
from services.data_service import DataService
from config import WAREHOUSE_DIR, DUCKDB_READONLY_PATH

# 策略查询：使用只读副本
storage = StorageManager(WAREHOUSE_DIR, DUCKDB_READONLY_PATH, read_only=True)
ds = DataService(storage=storage)

# 数据更新：使用主库
from config import DUCKDB_PATH
storage_writer = StorageManager(WAREHOUSE_DIR, DUCKDB_PATH, read_only=False)
```

### 8.3 定时任务

```bash
# crontab -e

# 1. 每天收盘后更新数据（主库）
0 18 * * 1-5 cd /home/niez01/Documents/projects/dev/quant_data && /home/niez01/anaconda3/envs/backtrader/bin/python scripts/update_offline_data_optimized.py >> logs/update.log 2>&1

# 2. 每小时同步副本
0 * * * * cd /home/niez01/Documents/projects/dev/quant_data && /home/niez01/anaconda3/envs/backtrader/bin/python scripts/backup_database.py --action replica >> logs/replica.log 2>&1

# 3. 每周日完整备份
0 3 * * 0 cd /home/niez01/Documents/projects/dev/quant_data && /home/niez01/anaconda3/envs/backtrader/bin/python scripts/backup_database.py --action backup --keep-days 30 >> logs/backup.log 2>&1
```

## 9. 总结

**当前已生效**：
- ✅ `DataService` 默认只读模式
- ✅ `QuantDataClient` 自动使用只读
- ✅ Streamlit 不会阻塞其他查询

**可选升级**（生产环境）：
- 创建只读副本（完全隔离）
- 定期备份数据库（数据安全）
- 监控并发性能（问题排查）

**推荐配置**：
- 开发环境：方案1（简单，已生效）
- 生产环境：方案2（稳定，需手动配置）

---

**验证当前方案是否生效**：

```bash
# 同时运行 Streamlit 和查询脚本，不应报错
python -c "
from client import get_client
client = get_client()
print('✓ 只读模式已生效:', client.ds.storage.read_only)
"
```

预期输出：`✓ 只读模式已生效: True`
