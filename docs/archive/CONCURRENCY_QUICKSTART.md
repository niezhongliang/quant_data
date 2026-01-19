# DuckDB 并发问题 - 快速指南

## 问题

当 Streamlit dashboard 打开时，其他仓库查询报错：

```
IO Error: Could not set lock on file "master.duckdb": Conflicting lock is held
```

## 解决方案（已配置）

✅ **使用只读副本（完全隔离）**

- 客户端自动使用 `master_readonly.duckdb` 副本
- 数据更新后自动同步副本
- 完全避免锁冲突

## 验证

### 1. 测试并发查询

```bash
cd /home/niez01/Documents/projects/dev/quant_data

# 完整测试
python tests/test_concurrency.py --test all

# 快速验证
python tests/test_concurrency.py --test readonly
```

### 2. 在其他仓库使用

```python
# 在你的策略仓库中
from client import get_client

client = get_client()
df = client.get_price("600839", "20260101", "20260118")
# ✓ 即使 Streamlit 正在运行也不会报错
```

## 维护

### 手动同步副本

```bash
cd /home/niez01/Documents/projects/dev/quant_data
python scripts/backup_database.py --action replica
```

### 定期同步（crontab）

```bash
# 每小时同步一次
0 * * * * cd /home/niez01/Documents/projects/dev/quant_data && /home/niez01/anaconda3/envs/backtrader/bin/python scripts/backup_database.py --action replica >> logs/replica_sync.log 2>&1
```

### 验证副本

```bash
python scripts/backup_database.py --action verify
```

## 架构说明

```
┌─────────────────────┐
│  数据更新脚本       │
│  update_offline_    │
│  data.py            │
└─────────┬───────────┘
          │ 写入
          ▼
┌─────────────────────┐      同步      ┌─────────────────────┐
│  master.duckdb      │ ────────────▶  │ master_readonly.    │
│  (主库)             │                │ duckdb (只读副本)   │
└─────────┬───────────┘                └─────────┬───────────┘
          │                                      │
          │ 查询                                  │ 查询
          ▼                                      ▼
┌─────────────────────┐                ┌─────────────────────┐
│  Streamlit          │                │  其他仓库            │
│  dashboard          │                │  (策略、回测等)      │
└─────────────────────┘                └─────────────────────┘

✓ 无锁冲突                                ✓ 无锁冲突
```

## 文件说明

| 文件 | 用途 | 读写模式 |
|------|------|----------|
| `master.duckdb` | 主库，数据更新 | 读写 |
| `master_readonly.duckdb` | 只读副本，查询 | 只读 |

## 配置文件

### config/settings.py

```python
DUCKDB_PATH = DATA_DIR / "master.duckdb"  # 主库
DUCKDB_READONLY_PATH = DATA_DIR / "master_readonly.duckdb"  # 副本
```

### client.py

```python
# 客户端自动使用只读副本
if readonly_db.exists():
    storage = StorageManager(WAREHOUSE_DIR, readonly_db, read_only=True)
    self.ds = DataService(storage=storage, read_only=True)
```

## 故障排除

### 问题1：副本不存在

**症状**：客户端降级使用主库，仍报锁错误

**解决**：

```bash
python scripts/backup_database.py --action replica
```

### 问题2：副本数据过旧

**症状**：查询结果没有最新数据

**解决**：

```bash
# 手动同步
python scripts/backup_database.py --action replica

# 或重新运行数据更新（会自动同步）
python scripts/update_offline_data_optimized.py
```

### 问题3：仍然报锁错误

**症状**：使用副本仍报错

**诊断**：

```bash
# 检查副本是否存在
ls -lh data/master_readonly.duckdb

# 验证客户端配置
python -c "
from client import get_client
client = get_client()
print('使用数据库:', client.ds.storage.duckdb_path)
print('只读模式:', client.ds.storage.read_only)
"
```

**解决**：

```bash
# 1. 重新安装包
pip install -e . --force-reinstall --no-deps

# 2. 清除缓存
find . -type d -name __pycache__ -exec rm -rf {} +

# 3. 重新创建副本
python scripts/backup_database.py --action replica
```

## 性能对比

### 无副本（锁冲突）

```
Streamlit 运行时：
  查询成功率: 0%
  错误: IO Error - Conflicting lock
```

### 有副本（完全隔离）

```
Streamlit 运行时：
  查询成功率: 100%
  多线程并发: 5个线程, 0.05s
  多进程并发: 3个进程, 0.03s
```

## 最佳实践

1. **开发环境**：使用只读副本（已配置）
2. **生产环境**：定期同步副本（crontab）
3. **数据更新**：自动同步副本（已集成）
4. **备份**：定期完整备份（可选）

## 参考

- 完整文档：[docs/concurrency_solution.md](concurrency_solution.md)
- 备份脚本：[scripts/backup_database.py](../scripts/backup_database.py)
- 并发测试：[tests/test_concurrency.py](../tests/test_concurrency.py)

---

**快速验证命令**：

```bash
# 1. 启动 Streamlit（终端1）
streamlit run dashboard/app.py

# 2. 并发查询（终端2）
python tests/test_concurrency.py --test all
```

预期结果：✓ 所有测试通过
