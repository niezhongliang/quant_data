#!/usr/bin/env python3
"""
数据迁移脚本
从现有的 quant 项目缓存迁移数据到新的 Parquet + DuckDB 架构
"""
import sys
from pathlib import Path
import logging
import pandas as pd

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.storage import StorageManager
from config import WAREHOUSE_DIR, DUCKDB_PATH, QUANT_CACHE_DIR

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("DataMigration")


def migrate_pickle_to_parquet(
    pkl_dir: Path,
    storage: StorageManager,
    table_name: str = "stock_daily"
) -> int:
    """
    将 pkl 文件迁移到 Parquet 格式
    
    Args:
        pkl_dir: pkl 文件目录
        storage: 存储管理器
        table_name: 目标表名
        
    Returns:
        迁移成功的文件数
    """
    if not pkl_dir.exists():
        logger.warning(f"目录不存在: {pkl_dir}")
        return 0
    
    pkl_files = list(pkl_dir.glob("*.pkl"))
    if not pkl_files:
        logger.warning(f"未找到 pkl 文件: {pkl_dir}")
        return 0
    
    logger.info(f"发现 {len(pkl_files)} 个 pkl 文件")
    
    success_count = 0
    all_data = []
    
    for pkl_path in pkl_files:
        try:
            symbol = pkl_path.stem
            
            # 跳过元数据文件
            if symbol.endswith("_metadata"):
                continue
            
            df = pd.read_pickle(pkl_path)
            
            if df.empty:
                continue
            
            # 确保有日期索引
            if isinstance(df.index, pd.DatetimeIndex):
                df = df.reset_index()
                df.columns = ["trade_date"] + list(df.columns[1:])
            elif "date" in df.columns:
                df = df.rename(columns={"date": "trade_date"})
            
            # 添加 symbol 列
            df["symbol"] = symbol
            
            # 确保日期列格式
            if "trade_date" in df.columns:
                df["trade_date"] = pd.to_datetime(df["trade_date"])
            
            all_data.append(df)
            success_count += 1
            
        except Exception as e:
            logger.warning(f"处理 {pkl_path.name} 失败: {e}")
    
    if all_data:
        logger.info("合并数据...")
        combined_df = pd.concat(all_data, ignore_index=True)
        
        # 添加年份列用于分区
        combined_df["year"] = combined_df["trade_date"].dt.year
        
        logger.info(f"保存到 Parquet (共 {len(combined_df)} 行)...")
        storage.save_parquet(
            df=combined_df,
            table_name=table_name,
            partition_by="year",
            mode="overwrite"
        )
    
    return success_count


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="数据迁移脚本")
    parser.add_argument(
        "--source",
        type=str,
        default=str(QUANT_CACHE_DIR / "1d_adjusted"),
        help="源数据目录 (pkl 文件)"
    )
    parser.add_argument(
        "--table",
        type=str,
        default="stock_daily",
        help="目标表名"
    )
    
    args = parser.parse_args()
    
    storage = StorageManager(WAREHOUSE_DIR, DUCKDB_PATH)
    
    try:
        logger.info("=== 开始数据迁移 ===")
        logger.info(f"源目录: {args.source}")
        logger.info(f"目标表: {args.table}")
        
        # 执行迁移
        count = migrate_pickle_to_parquet(
            pkl_dir=Path(args.source),
            storage=storage,
            table_name=args.table
        )
        
        logger.info(f"迁移完成: {count} 个文件")
        
        # 创建 DuckDB 视图
        logger.info("创建 DuckDB 视图...")
        storage.create_all_views()
        
        # 验证
        logger.info("验证数据...")
        stats = storage.query("""
        SELECT 
            COUNT(*) as total_rows,
            COUNT(DISTINCT symbol) as total_symbols,
            MIN(trade_date) as min_date,
            MAX(trade_date) as max_date
        FROM v_stock_daily
        """)
        
        if not stats.empty:
            row = stats.iloc[0]
            logger.info(f"  - 总行数: {row['total_rows']:,}")
            logger.info(f"  - 股票数: {row['total_symbols']:,}")
            logger.info(f"  - 日期范围: {row['min_date']} ~ {row['max_date']}")
        
        logger.info("=== 迁移完成 ===")
        
    finally:
        storage.close()


if __name__ == "__main__":
    main()
    # storage = StorageManager(WAREHOUSE_DIR, DUCKDB_PATH)
    # data = storage.get_symbol_data(
    #     symbol="600839",
    #     start_date="2026-01-01",
    #     end_date="2026-01-15",
    #     view_name="v_stock_daily"
    # )
    # print(data)