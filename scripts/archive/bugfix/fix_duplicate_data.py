#!/usr/bin/env python3
"""
修复重复数据脚本

问题：同一天、同一股票存在多条记录（前复权和未复权数据混合）
解决：保留最新的记录（前复权数据）
"""
import sys
from pathlib import Path
import pandas as pd
import logging

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config import WAREHOUSE_DIR

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("FixDuplicates")


def fix_duplicate_data(warehouse_dir: Path, table_name: str = "stock_daily"):
    """
    修复 Parquet 文件中的重复数据
    
    策略：按 (trade_date, symbol) 去重，保留最后一条（最新的前复权数据）
    """
    table_dir = warehouse_dir / table_name
    
    if not table_dir.exists():
        logger.error(f"表目录不存在: {table_dir}")
        return
    
    logger.info(f"开始扫描 {table_dir} 的重复数据...")
    
    # 按分区处理
    for partition_dir in table_dir.iterdir():
        if not partition_dir.is_dir():
            continue
        
        parquet_file = partition_dir / "data.parquet"
        if not parquet_file.exists():
            continue
        
        partition_name = partition_dir.name
        logger.info(f"处理分区: {partition_name}")
        
        # 读取数据
        df = pd.read_parquet(parquet_file)
        original_count = len(df)
        
        # 检查重复
        duplicates = df.duplicated(subset=["trade_date", "symbol"], keep=False)
        dup_count = duplicates.sum()
        
        if dup_count == 0:
            logger.info(f"  无重复数据")
            continue
        
        logger.warning(f"  发现 {dup_count} 条重复记录")
        
        # 显示重复样例
        if dup_count > 0:
            sample = df[duplicates].head(4)
            logger.info(f"  重复样例:")
            for _, row in sample.iterrows():
                logger.info(f"    {row['trade_date']} {row['symbol']}: close={row['close']:.6f}")
        
        # 去重：保留最后一条（最新的前复权数据）
        df_clean = df.drop_duplicates(subset=["trade_date", "symbol"], keep="last")
        clean_count = len(df_clean)
        
        logger.info(f"  去重结果: {original_count} -> {clean_count} 条 (删除 {original_count - clean_count} 条)")
        
        # 保存
        df_clean.to_parquet(parquet_file, index=False, engine="pyarrow")
        logger.info(f"  ✓ 已更新: {parquet_file}")
    
    logger.info("=" * 60)
    logger.info("重复数据修复完成！")
    logger.info("建议运行以下命令刷新 DuckDB 视图:")
    logger.info("  python -c \"from core.storage import StorageManager; from config import *; StorageManager(WAREHOUSE_DIR, DUCKDB_PATH).create_all_views()\"")


def verify_fix(warehouse_dir: Path, table_name: str = "stock_daily", test_symbol: str = "603058", test_date: str = "2026-01-13"):
    """
    验证修复结果
    """
    table_dir = warehouse_dir / table_name
    
    logger.info("=" * 60)
    logger.info(f"验证修复结果: {test_symbol} @ {test_date}")
    
    # 逐个分区读取，避免类型冲突
    all_dfs = []
    for partition_dir in table_dir.iterdir():
        if not partition_dir.is_dir():
            continue
        
        parquet_file = partition_dir / "data.parquet"
        if not parquet_file.exists():
            continue
        
        try:
            # 读取时禁用字典编码，避免类型冲突
            df_part = pd.read_parquet(parquet_file, use_nullable_dtypes=False)
            all_dfs.append(df_part)
        except Exception as e:
            logger.warning(f"读取分区失败 {partition_dir.name}: {e}")
    
    if not all_dfs:
        logger.error("  ✗ 无法读取任何数据")
        return False
    
    # 合并所有分区
    df = pd.concat(all_dfs, ignore_index=True)
    
    # 检查测试股票
    test_df = df[(df['symbol'] == test_symbol) & (df['trade_date'] == test_date)]
    
    logger.info(f"  记录数: {len(test_df)}")
    
    if len(test_df) > 0:
        logger.info("  数据详情:")
        for _, row in test_df.iterrows():
            logger.info(f"    trade_date={row['trade_date']}, symbol={row['symbol']}, close={row['close']:.6f}")
    
    if len(test_df) == 1:
        logger.info("  ✓ 验证通过：无重复数据")
        return True
    elif len(test_df) > 1:
        logger.error("  ✗ 验证失败：仍存在重复数据")
        return False
    else:
        logger.warning("  ⚠ 未找到测试数据")
        return None


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="修复 Parquet 文件中的重复数据")
    parser.add_argument("--table", default="stock_daily", help="表名（默认：stock_daily）")
    parser.add_argument("--verify-only", action="store_true", help="仅验证，不修复")
    parser.add_argument("--test-symbol", default="603058", help="验证用的测试股票代码")
    parser.add_argument("--test-date", default="2026-01-13", help="验证用的测试日期")
    
    args = parser.parse_args()
    
    if args.verify_only:
        verify_fix(WAREHOUSE_DIR, args.table, args.test_symbol, args.test_date)
    else:
        # 先修复
        fix_duplicate_data(WAREHOUSE_DIR, args.table)
        
        # 再验证
        verify_fix(WAREHOUSE_DIR, args.table, args.test_symbol, args.test_date)


if __name__ == "__main__":
    main()
