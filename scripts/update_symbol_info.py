#!/usr/bin/env python3
"""
股票基本信息更新脚本

功能：
- 获取A股股票列表
- 获取行业板块信息（hy）
- 获取概念板块信息（gn）
- 获取地域板块信息（dy）
- 保存到 symbol_info 表
"""
import sys
from pathlib import Path
from datetime import datetime
import logging
import pandas as pd

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.fetcher import DataFetcher
from core.storage import StorageManager
from config import WAREHOUSE_DIR, DUCKDB_PATH

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("SymbolInfoUpdate")


def update_symbol_info(storage: StorageManager) -> int:
    """
    更新股票基本信息（使用 VVTR API）
    
    Args:
        storage: 存储管理器
        
    Returns:
        更新的记录数
    """
    logger.info("=" * 60)
    logger.info("开始更新股票基本信息 (VVTR API)")
    logger.info("=" * 60)
    
    # 1. 获取数据（从 VVTR API）
    fetcher = DataFetcher()
    df = fetcher.get_all_symbol_info()
    
    if df.empty:
        logger.warning("未获取到任何数据")
        return 0
    
    logger.info(f"获取到 {len(df)} 只股票的基本信息")
    
    # 2. 添加更新时间
    df['update_time'] = datetime.now()
    
    # 3. 数据清洗
    # VVTR API 返回的字段：symbol, name, exchange, bk, hy, gn, dy, roe, tshares, fshares, fmcap, tmcap, ldate, market
    # 为了兼容性，已在 fetcher 中添加了 hy_name, gn_names, dy_name
    
    # 确保所有字符串列的空值统一处理
    str_columns = ['name', 'market', 'exchange', 'bk', 
                   'hy', 'hy_name', 'gn', 'gn_names', 'dy', 'dy_name', 'ldate']
    for col in str_columns:
        if col in df.columns:
            df[col] = df[col].astype(str)
            df[col] = df[col].replace('nan', None)
            df[col] = df[col].replace('', None)
    
    # 数值列处理
    numeric_columns = ['roe', 'tshares', 'fshares', 'fmcap', 'tmcap']
    for col in numeric_columns:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    
    # 4. 保存到 Parquet（覆盖模式）
    logger.info("保存到 Parquet...")
    storage.save_parquet(
        df=df,
        table_name="symbol_info",
        partition_by=None,
        mode="overwrite"
    )
    
    logger.info(f"✓ 数据已保存: {len(df)} 条记录")
    
    # 5. 统计信息
    stats = {
        '总股票数': len(df),
        '上海证券': (df['market'] == 'SH').sum() if 'market' in df.columns else 0,
        '深圳证券': (df['market'] == 'SZ').sum() if 'market' in df.columns else 0,
        '北京证券': (df['market'] == 'BJ').sum() if 'market' in df.columns else 0,
        '有行业信息': df['hy'].notna().sum() if 'hy' in df.columns else 0,
        '有概念信息': df['gn'].notna().sum() if 'gn' in df.columns else 0,
        '有地域信息': df['dy'].notna().sum() if 'dy' in df.columns else 0,
    }
    
    logger.info("=" * 60)
    logger.info("统计信息")
    logger.info("=" * 60)
    for key, value in stats.items():
        logger.info(f"  {key}: {value:,}")
    
    # 显示示例数据
    if len(df) > 0:
        logger.info("\n示例数据 (前3只股票):")
        sample_cols = ['symbol', 'name', 'market', 'hy', 'gn', 'dy']
        available_cols = [col for col in sample_cols if col in df.columns]
        logger.info(df[available_cols].head(3).to_string(index=False))
    
    return len(df)


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="更新股票基本信息")
    parser.add_argument("--notify", action="store_true", help="发送飞书通知")
    
    args = parser.parse_args()
    
    storage = StorageManager(WAREHOUSE_DIR, DUCKDB_PATH)
    
    try:
        # 记录开始时间
        start_time = datetime.now()
        
        # 执行更新
        count = update_symbol_info(storage)
        
        # 计算耗时
        elapsed = (datetime.now() - start_time).total_seconds()
        
        # 刷新 DuckDB 视图
        logger.info("刷新 DuckDB 视图...")
        storage.create_all_views()
        
        # 同步只读副本
        logger.info("同步只读副本...")
        from config import DUCKDB_READONLY_PATH
        from scripts.backup_database import create_readonly_replica
        
        if create_readonly_replica(DUCKDB_PATH, DUCKDB_READONLY_PATH):
            logger.info("✓ 只读副本已同步")
        else:
            logger.warning("✗ 只读副本同步失败")
        
        # 发送飞书通知（可选）
        if args.notify:
            try:
                from services.feishu_sync import FeishuBot
                bot = FeishuBot()
                bot.send_message(
                    f"📊 股票基本信息更新完成\n"
                    f"更新数量: {count} 只股票\n"
                    f"耗时: {elapsed:.1f} 秒"
                )
            except Exception as e:
                logger.warning(f"飞书通知发送失败: {e}")
        
        logger.info("=" * 60)
        logger.info(f"✓ 更新完成 (耗时 {elapsed:.1f}s)")
        logger.info("=" * 60)
        
    finally:
        storage.close()


if __name__ == "__main__":
    main()
