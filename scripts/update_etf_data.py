#!/usr/bin/env python3
"""
ETF 数据更新脚本（在线数据源）
使用 AkShare 实时获取 ETF/指数基金数据
"""
import sys
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta
import logging

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.fetcher import DataFetcher
from core.cleaner import DataCleaner
from core.storage import StorageManager
from config import WAREHOUSE_DIR, DUCKDB_PATH

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("ETFUpdate")

# ETF 列表（可在此维护）
DEFAULT_ETF_LIST = [
    "159920",  # 恒生ETF
    "513100",  # 纳指ETF
    "518880",  # 黄金ETF
    "159682",  # 科创100ETF
    "510500",  # 中证500ETF
]


def update_etf_data(
    fetcher: DataFetcher,
    cleaner: DataCleaner,
    storage: StorageManager,
    etf_codes: list,
    start_date: str = None,
    end_date: str = None
) -> int:
    """
    更新 ETF 数据
    
    Args:
        etf_codes: ETF 代码列表
        start_date: 开始日期 YYYYMMDD
        end_date: 结束日期 YYYYMMDD
        
    Returns:
        成功更新的 ETF 数量
    """
    if end_date is None:
        end_date = datetime.now().strftime("%Y%m%d")
    if start_date is None:
        start_date = (datetime.now() - timedelta(days=365)).strftime("%Y%m%d")
    
    success_count = 0
    all_data = []
    
    for etf_code in etf_codes:
        try:
            logger.info(f"获取 {etf_code} 数据...")
            
            # 使用 ETF 专用接口（覆盖范围更广）
            df = fetcher.get_etf_daily(
                symbol=etf_code,
                start_date=start_date,
                end_date=end_date
            )
            
            if df.empty:
                logger.warning(f"{etf_code} 无数据")
                continue
            
            # 清洗数据
            df = cleaner.clean_ohlcv(df)
            
            if df.empty:
                continue
            
            # 添加分区字段
            df["year"] = df["trade_date"].dt.year
            
            all_data.append(df)
            success_count += 1
            logger.info(f"{etf_code} 获取成功: {len(df)} 条记录")
            
        except Exception as e:
            logger.error(f"更新 {etf_code} 失败: {e}")
    
    # 批量保存
    if all_data:
        combined_df = pd.concat(all_data, ignore_index=True)
        
        logger.info(f"保存 ETF 数据到 Parquet (共 {len(combined_df)} 条)...")
        storage.save_parquet(
            df=combined_df,
            table_name="etf_daily",
            partition_by="year",
            mode="append"
        )
    
    return success_count


def main():
    """主函数"""
    import argparse
    import pandas as pd
    
    parser = argparse.ArgumentParser(description="ETF 数据更新脚本（在线数据源）")
    parser.add_argument("--etf-codes", nargs="*", help="要更新的 ETF 代码列表")
    parser.add_argument("--start", help="开始日期 YYYYMMDD")
    parser.add_argument("--end", help="结束日期 YYYYMMDD")
    parser.add_argument("--all", action="store_true", help="更新所有默认 ETF")
    parser.add_argument("--notify", action="store_true", help="发送飞书通知")
    
    args = parser.parse_args()
    
    # 确定 ETF 列表
    if args.etf_codes:
        etf_codes = args.etf_codes
    else:
        etf_codes = DEFAULT_ETF_LIST
    
    # 初始化组件
    fetcher = DataFetcher()
    cleaner = DataCleaner()
    storage = StorageManager(WAREHOUSE_DIR, DUCKDB_PATH)
    
    try:
        logger.info("=== 开始 ETF 数据更新 ===")
        logger.info(f"ETF 列表: {etf_codes}")
        
        # 更新 ETF 数据
        count = update_etf_data(
            fetcher=fetcher,
            cleaner=cleaner,
            storage=storage,
            etf_codes=etf_codes,
            start_date=args.start,
            end_date=args.end
        )
        
        logger.info(f"ETF 数据更新完成: {count}/{len(etf_codes)} 只成功")
        
        # 刷新 DuckDB 视图
        logger.info("刷新 DuckDB 视图...")
        storage.create_all_views()
        
        # 同步只读副本
        logger.info("同步只读副本...")
        try:
            from config import DUCKDB_READONLY_PATH
            from scripts.backup_database import create_readonly_replica
            
            if create_readonly_replica(DUCKDB_PATH, DUCKDB_READONLY_PATH):
                logger.info("✓ 只读副本已同步")
            else:
                logger.warning("✗ 只读副本同步失败")
        except Exception as e:
            logger.warning(f"副本同步失败: {e}")
        
        # 显示 ETF 统计
        stats = storage.query("""
        SELECT 
            COUNT(*) as total_rows,
            COUNT(DISTINCT symbol) as total_etfs,
            MIN(trade_date) as min_date,
            MAX(trade_date) as max_date
        FROM v_etf_daily
        """)
        
        if not stats.empty:
            row = stats.iloc[0]
            logger.info("=== ETF 数据库统计 ===")
            logger.info(f"  总记录数: {row['total_rows']:,}")
            logger.info(f"  ETF 数量: {row['total_etfs']:,}")
            logger.info(f"  日期范围: {row['min_date']} ~ {row['max_date']}")
        
        # 发送飞书通知（可选）
        if args.notify:
            try:
                from services.feishu_sync import FeishuBot
                bot = FeishuBot()
                bot.send_update_notification(
                    stock_count=0,
                    etf_count=count,
                    success=True
                )
            except Exception as e:
                logger.warning(f"飞书通知发送失败: {e}")
        
        logger.info("=== 更新完成 ===")
        
    finally:
        storage.close()


if __name__ == "__main__":
    main()
