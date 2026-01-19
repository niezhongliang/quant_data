#!/usr/bin/env python3
"""
修复 Parquet 文件类型不一致问题

问题：year 字段在不同分区中类型不一致
- 有的分区是 int32
- 有的分区是 dictionary<int32>

解决：统一重写所有分区，使用 int32 类型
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
logger = logging.getLogger("FixSchema")


def fix_partition_schema(warehouse_dir: Path, table_name: str = "stock_daily"):
    """
    修复分区文件的 schema 不一致问题
    """
    table_dir = warehouse_dir / table_name
    
    if not table_dir.exists():
        logger.error(f"表目录不存在: {table_dir}")
        return
    
    logger.info(f"开始修复 {table_dir} 的 schema 一致性...")
    
    # 遍历所有分区
    for partition_dir in table_dir.iterdir():
        if not partition_dir.is_dir():
            continue
        
        parquet_file = partition_dir / "data.parquet"
        if not parquet_file.exists():
            continue
        
        partition_name = partition_dir.name
        logger.info(f"处理分区: {partition_name}")
        
        try:
            # 读取数据
            df = pd.read_parquet(parquet_file)
            original_count = len(df)
            
            # 统一类型
            if 'year' in df.columns:
                # 强制转换为 int32
                df['year'] = df['year'].astype('int32')
            
            if 'symbol' in df.columns:
                # symbol 统一为 string
                df['symbol'] = df['symbol'].astype(str)
            
            if 'trade_date' in df.columns:
                # 确保是 datetime64
                df['trade_date'] = pd.to_datetime(df['trade_date'])
            
            # 重写文件
            df.to_parquet(parquet_file, index=False, engine="pyarrow")
            
            logger.info(f"  ✓ 已更新: {parquet_file} ({original_count} 行)")
            
        except Exception as e:
            logger.error(f"  ✗ 处理失败 {partition_name}: {e}")
    
    logger.info("=" * 60)
    logger.info("Schema 修复完成！")


def verify_schema_consistency(warehouse_dir: Path, table_name: str = "stock_daily"):
    """
    验证所有分区的 schema 是否一致
    """
    table_dir = warehouse_dir / table_name
    
    logger.info("=" * 60)
    logger.info(f"验证 schema 一致性...")
    
    schemas = {}
    
    for partition_dir in table_dir.iterdir():
        if not partition_dir.is_dir():
            continue
        
        parquet_file = partition_dir / "data.parquet"
        if not parquet_file.exists():
            continue
        
        try:
            import pyarrow.parquet as pq
            
            table = pq.read_table(parquet_file)
            partition_name = partition_dir.name
            schemas[partition_name] = table.schema
            
            logger.info(f"{partition_name}:")
            for field in table.schema:
                logger.info(f"  - {field.name}: {field.type}")
        
        except Exception as e:
            logger.error(f"读取 schema 失败 {partition_dir.name}: {e}")
    
    # 检查一致性
    if len(schemas) <= 1:
        logger.info("✓ Schema 一致（只有一个或零个分区）")
        return True
    
    first_schema = list(schemas.values())[0]
    inconsistent = False
    
    for partition_name, schema in schemas.items():
        if schema != first_schema:
            logger.error(f"✗ {partition_name} 的 schema 与其他分区不一致")
            inconsistent = True
    
    if not inconsistent:
        logger.info("✓ 所有分区 schema 一致")
        return True
    else:
        logger.error("✗ 发现 schema 不一致")
        return False


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="修复 Parquet Schema 不一致问题")
    parser.add_argument("--table", default="stock_daily", help="表名（默认：stock_daily）")
    parser.add_argument("--verify-only", action="store_true", help="仅验证，不修复")
    
    args = parser.parse_args()
    
    if args.verify_only:
        verify_schema_consistency(WAREHOUSE_DIR, args.table)
    else:
        # 先修复
        fix_partition_schema(WAREHOUSE_DIR, args.table)
        
        # 再验证
        verify_schema_consistency(WAREHOUSE_DIR, args.table)


if __name__ == "__main__":
    main()
