# 脚本说明

> 数据更新、备份管理和维护工具

## 核心脚本（日常使用）

### update_offline_data.py

**用途**：股票日线数据更新（主脚本）

**功能**：
- 自动解压加密 zip 文件
- 解析 CSV 快照
- 应用前复权因子
- 保存到 Parquet
- 刷新 DuckDB 视图
- 同步只读副本

**使用**：

```bash
# 增量更新（默认，推荐日常使用）
python scripts/update_offline_data.py

# 全量更新（首次或数据修复）
python scripts/update_offline_data.py --full

# 发送飞书通知
python scripts/update_offline_data.py --notify

# 查看帮助
python scripts/update_offline_data.py --help
```

**定时任务**：

```cron
# 每天收盘后更新
0 18 * * 1-5 python scripts/update_offline_data.py >> logs/update.log 2>&1
```

**性能**：
- 增量模式：1-2 分钟
- 全量模式：5-10 分钟

---

### update_etf_data.py

**用途**：ETF 日线数据更新

**使用**：

```bash
# 更新 ETF 数据
python scripts/update_etf_data.py

# 全量更新
python scripts/update_etf_data.py --full
```

---

### backup_database.py

**用途**：数据库备份和只读副本管理

**功能**：
- 创建只读副本（解决并发冲突）
- 完整备份
- 数据验证
- 自动清理旧备份

**使用**：

```bash
# 创建只读副本（用于并发查询）
python scripts/backup_database.py --action replica

# 完整备份（保留7天）
python scripts/backup_database.py --action backup --keep-days 7

# 验证数据库完整性
python scripts/backup_database.py --action verify

# 自定义备份目录
python scripts/backup_database.py --action backup --backup-dir /path/to/backups
```

**定时任务**：

```cron
# 每小时同步副本
0 * * * * python scripts/backup_database.py --action replica >> logs/replica.log 2>&1

# 每周日备份
0 3 * * 0 python scripts/backup_database.py --action backup --keep-days 30 >> logs/backup.log 2>&1
```

---

## 维护脚本（maintenance/）

### diagnose_data_quality.py

**用途**：数据质量诊断

**检查项**：
- 价格跳跃（> 30%）
- 重复数据
- 缺失值
- 数据范围

**使用**：

```bash
python scripts/maintenance/diagnose_data_quality.py
```

**输出示例**：

```
========== 数据质量诊断 ==========
检查股票: 600839

✓ 无重复数据
✓ 无缺失值
⚠️ 发现价格跳跃:
  2026-01-15: 162.19 -> 10.19 (变化 93.7%)

建议: 检查复权数据
```

---

### rebuild_database.py

**用途**：从头重建数据库（严格模式）

**使用场景**：
- 数据质量问题严重
- 数据库损坏
- 需要全面清理

**特点**：
- 严格数据验证
- 发现问题立即停止
- 重新应用复权
- 重建所有索引

**使用**：

```bash
# 重建数据库
python scripts/maintenance/rebuild_database.py

# 查看帮助
python scripts/maintenance/rebuild_database.py --help
```

**警告**：⚠️ 耗时较长（30-60分钟），建议先备份

---

## 历史脚本（archive/）

### migrate_from_quant.py

**用途**：从旧 quant 仓库迁移数据（一次性）

**状态**：已完成，归档

**说明**：用于项目初始化时的数据迁移，现已不需要

---

### bugfix/

**目录说明**：一次性修复脚本归档

#### fix_duplicate_data.py

**用途**：修复历史重复数据问题

**状态**：问题已解决，脚本归档

**说明**：修复了早期数据更新时产生的重复记录，当前更新脚本已自动去重

#### fix_schema.py

**用途**：修复 Parquet 文件 schema 不一致问题

**状态**：问题已解决，脚本归档

**说明**：修复了 `year` 列类型不一致导致的 `ArrowTypeError`，当前已统一为 `int32`

---

## 脚本分类总结

### 核心脚本（scripts/）

日常运维必需，保留在主目录：

| 脚本 | 频率 | 重要性 |
|------|------|--------|
| `update_offline_data.py` | 每日 | ⭐⭐⭐ |
| `update_etf_data.py` | 每日 | ⭐⭐⭐ |
| `backup_database.py` | 每周 | ⭐⭐⭐ |

### 维护脚本（maintenance/）

定期或按需使用：

| 脚本 | 使用场景 | 频率 |
|------|----------|------|
| `diagnose_data_quality.py` | 数据质量检查 | 每月 |
| `rebuild_database.py` | 数据修复/重建 | 按需 |

### 历史脚本（archive/）

已完成使命，仅供参考：

| 脚本 | 说明 |
|------|------|
| `migrate_from_quant.py` | 数据迁移（已完成） |
| `bugfix/fix_duplicate_data.py` | 修复重复数据（已修复） |
| `bugfix/fix_schema.py` | 修复 schema 错误（已修复） |

---

## 脚本开发规范

### 命名规范

- **核心脚本**：`update_*.py`, `backup_*.py`
- **维护脚本**：`check_*.py`, `diagnose_*.py`, `rebuild_*.py`
- **一次性脚本**：`fix_*.py`, `migrate_*.py`

### 代码规范

```python
#!/usr/bin/env python3
"""
脚本用途简述

功能：
- 功能1
- 功能2

使用：
    python scripts/xxx.py [--options]
"""
import sys
from pathlib import Path
import logging

# 添加项目路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="脚本说明")
    parser.add_argument("--option", help="选项说明")
    
    args = parser.parse_args()
    
    try:
        # 主逻辑
        logger.info("开始执行...")
        # ...
        logger.info("✓ 执行完成")
        
    except Exception as e:
        logger.error(f"✗ 执行失败: {e}")
        raise


if __name__ == "__main__":
    main()
```

### 日志规范

- 使用 `logging` 模块
- INFO：正常流程
- WARNING：需要注意但不影响运行
- ERROR：错误但可继续
- CRITICAL：严重错误，必须停止

### 错误处理

- 捕获具体异常
- 提供明确错误信息
- 失败时给出解决建议

---

## 常见任务

### 日常更新

```bash
# 更新股票数据
python scripts/update_offline_data.py

# 更新 ETF 数据
python scripts/update_etf_data.py

# 同步只读副本
python scripts/backup_database.py --action replica
```

### 数据检查

```bash
# 诊断数据质量
python scripts/maintenance/diagnose_data_quality.py

# 验证数据库
python scripts/backup_database.py --action verify
```

### 数据恢复

```bash
# 1. 列出备份
ls -lh data/backups/

# 2. 恢复备份
cp data/backups/master_20260118_*.duckdb data/master.duckdb

# 3. 验证
python scripts/backup_database.py --action verify

# 4. 同步副本
python scripts/backup_database.py --action replica
```

### 完全重建

```bash
# 警告：耗时较长，先备份
python scripts/backup_database.py --action backup

# 重建数据库
python scripts/maintenance/rebuild_database.py

# 验证
python scripts/backup_database.py --action verify
```

---

## 脚本依赖

所有脚本依赖项目已安装（`pip install -e .`）

额外依赖：
- `7z`：解压加密 zip（系统安装）
- `psutil`：进程监控（可选）

安装：

```bash
# Linux
sudo apt-get install p7zip-full

# macOS
brew install p7zip

# Python 可选依赖
pip install psutil
```

---

## 相关文档

- [使用手册](../docs/USAGE.md) - 完整使用指南
- [运维手册](../docs/OPERATIONS.md) - 日常维护
- [故障排查](../docs/TROUBLESHOOTING.md) - 常见问题

---

**维护原则**：
- 核心脚本保持稳定
- 新功能充分测试后添加
- 一次性脚本完成后归档
- 定期审查脚本有效性
