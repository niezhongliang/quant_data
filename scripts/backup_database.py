#!/usr/bin/env python3
"""
数据库备份脚本

功能：
1. 备份 DuckDB 数据库
2. 创建只读副本供查询使用
3. 定期清理旧备份

使用场景：
- 避免 Streamlit 查询阻塞数据更新
- 提供数据回滚能力
- 多进程/多用户并发查询
"""
import sys
import shutil
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config import DUCKDB_PATH, WAREHOUSE_DIR

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger("BackupDB")


def backup_database(
    source_db: Path,
    backup_dir: Path,
    keep_days: int = 7
) -> Optional[Path]:
    """
    备份 DuckDB 数据库
    
    Args:
        source_db: 源数据库路径
        backup_dir: 备份目录
        keep_days: 保留天数（删除更早的备份）
        
    Returns:
        备份文件路径
    """
    if not source_db.exists():
        logger.error(f"源数据库不存在: {source_db}")
        return None
    
    backup_dir.mkdir(parents=True, exist_ok=True)
    
    # 生成备份文件名
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_file = backup_dir / f"master_{timestamp}.duckdb"
    
    try:
        # 复制数据库文件
        logger.info(f"开始备份数据库...")
        shutil.copy2(source_db, backup_file)
        
        # 验证备份
        import duckdb
        conn = duckdb.connect(str(backup_file), read_only=True)
        result = conn.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()
        conn.close()
        
        size_mb = backup_file.stat().st_size / 1024 / 1024
        logger.info(f"✓ 备份完成: {backup_file.name} ({size_mb:.2f} MB)")
        
        # 清理旧备份
        cleanup_old_backups(backup_dir, keep_days)
        
        return backup_file
        
    except Exception as e:
        logger.error(f"备份失败: {e}")
        if backup_file.exists():
            backup_file.unlink()
        return None


def create_readonly_replica(
    source_db: Path,
    replica_path: Path
) -> bool:
    """
    创建只读副本（用于查询，避免锁冲突）
    
    Args:
        source_db: 源数据库
        replica_path: 副本路径
        
    Returns:
        是否成功
    """
    if not source_db.exists():
        logger.error(f"源数据库不存在: {source_db}")
        return False
    
    try:
        # 如果副本已存在，先删除
        if replica_path.exists():
            replica_path.unlink()
        
        # 复制数据库
        shutil.copy2(source_db, replica_path)
        
        # 验证副本
        import duckdb
        conn = duckdb.connect(str(replica_path), read_only=True)
        result = conn.execute("SELECT COUNT(*) as view_count FROM information_schema.tables WHERE table_type='VIEW'").fetchone()
        conn.close()
        
        logger.info(f"✓ 只读副本创建成功: {replica_path.name} ({result[0]} 个视图)")
        return True
        
    except Exception as e:
        logger.error(f"创建副本失败: {e}")
        return False


def cleanup_old_backups(backup_dir: Path, keep_days: int):
    """清理旧备份"""
    if not backup_dir.exists():
        return
    
    cutoff_date = datetime.now() - timedelta(days=keep_days)
    deleted_count = 0
    
    for backup_file in backup_dir.glob("master_*.duckdb"):
        # 从文件名提取时间
        try:
            timestamp_str = backup_file.stem.replace("master_", "")
            file_date = datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")
            
            if file_date < cutoff_date:
                backup_file.unlink()
                deleted_count += 1
                logger.debug(f"已删除旧备份: {backup_file.name}")
        except:
            pass
    
    if deleted_count > 0:
        logger.info(f"清理了 {deleted_count} 个旧备份")


def verify_database(db_path: Path) -> dict:
    """
    验证数据库完整性
    
    Returns:
        统计信息字典
    """
    if not db_path.exists():
        logger.error(f"数据库不存在: {db_path}")
        return {}
    
    try:
        import duckdb
        conn = duckdb.connect(str(db_path), read_only=True)
        
        # 获取视图列表
        views = conn.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_type='VIEW'
        """).fetchdf()
        
        stats = {
            "views": views["table_name"].tolist(),
            "size_mb": db_path.stat().st_size / 1024 / 1024
        }
        
        # 获取每个视图的行数
        for view in stats["views"]:
            try:
                result = conn.execute(f"SELECT COUNT(*) as cnt FROM {view}").fetchone()
                stats[f"{view}_count"] = result[0]
            except:
                stats[f"{view}_count"] = -1
        
        conn.close()
        return stats
        
    except Exception as e:
        logger.error(f"验证失败: {e}")
        return {}


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="DuckDB 数据库备份工具")
    parser.add_argument("--action", choices=["backup", "replica", "verify"], 
                       default="backup", help="操作类型")
    parser.add_argument("--keep-days", type=int, default=7, 
                       help="保留备份天数（默认7天）")
    parser.add_argument("--backup-dir", type=str, 
                       help="自定义备份目录")
    
    args = parser.parse_args()
    
    # 确定路径
    source_db = Path(DUCKDB_PATH)
    backup_dir = Path(args.backup_dir) if args.backup_dir else source_db.parent / "backups"
    replica_path = source_db.parent / "master_readonly.duckdb"
    
    logger.info("=" * 60)
    logger.info("DuckDB 数据库备份工具")
    logger.info("=" * 60)
    logger.info(f"源数据库: {source_db}")
    logger.info(f"备份目录: {backup_dir}")
    
    if args.action == "backup":
        # 完整备份
        backup_file = backup_database(source_db, backup_dir, args.keep_days)
        
        if backup_file:
            # 验证备份
            stats = verify_database(backup_file)
            logger.info("\n备份统计:")
            for key, value in stats.items():
                logger.info(f"  {key}: {value}")
    
    elif args.action == "replica":
        # 创建只读副本
        success = create_readonly_replica(source_db, replica_path)
        
        if success:
            logger.info(f"\n只读副本已创建: {replica_path}")
            logger.info("使用方法:")
            logger.info("  from core.storage import StorageManager")
            logger.info(f"  storage = StorageManager(WAREHOUSE_DIR, '{replica_path}', read_only=True)")
    
    elif args.action == "verify":
        # 验证数据库
        logger.info("\n验证主库:")
        main_stats = verify_database(source_db)
        for key, value in main_stats.items():
            logger.info(f"  {key}: {value}")
        
        if replica_path.exists():
            logger.info("\n验证只读副本:")
            replica_stats = verify_database(replica_path)
            for key, value in replica_stats.items():
                logger.info(f"  {key}: {value}")
        else:
            logger.warning("只读副本不存在，运行 --action replica 创建")
    
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
