#!/usr/bin/env python3
"""
离线数据更新脚本（优化版）

优化点：
1. 增量更新：只处理有新数据的股票（借鉴原版）
2. 简化复权：使用reindex代替merge（借鉴原版）
3. 智能并发：根据数据量决定单/多线程
4. 优化存储：减少Parquet加载次数
"""
import sys
from pathlib import Path
from datetime import datetime
import logging
import os
import re
import hashlib
import subprocess
import pandas as pd
from typing import Tuple, Set
from concurrent.futures import ThreadPoolExecutor, as_completed

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.cleaner import DataCleaner
from core.storage import StorageManager
from config import WAREHOUSE_DIR, DUCKDB_PATH, QUANT_CACHE_DIR

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("OfflineUpdateOptimized")

# ==================== 配置 ====================
DATE_PATTERN = re.compile(r"(\d{8})")
ZIP_TOOL = "7z"
SALT = "vvtr123!@#qwe"

# 并发配置
MAX_UNZIP_WORKERS = 4  # 解压并发数
PARALLEL_THRESHOLD = 100  # 超过这个数量才用多线程

# 数据源路径
SOURCE_ROOT = QUANT_CACHE_DIR
SNAPSHOT_DIR = SOURCE_ROOT / "1d"
ADJUST_FACTOR_DIR = SOURCE_ROOT / "adjust_factor"


def get_zip_password(filename: str) -> str:
    """根据文件名和盐值生成SHA256加密密码"""
    data_to_hash = f"{filename}{SALT}".encode("utf-8")
    return hashlib.sha256(data_to_hash).hexdigest()


def get_target_months(lookback: int = 1) -> list:
    """获取当前月份及过去N个月份的字符串列表"""
    today = datetime.now()
    months = []
    for i in range(lookback + 1):
        year = today.year
        month = today.month - i
        while month <= 0:
            month += 12
            year -= 1
        months.append(f"{year}{month:02d}")
    return months


def unzip_single_file(task: Tuple[Path, str, str]) -> Tuple[bool, str]:
    """解压单个文件"""
    zip_path, dirpath, filename = task
    password = get_zip_password(filename)
    cmd = [ZIP_TOOL, "x", f"-p{password}", "-y", f"-o{dirpath}", str(zip_path)]
    
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        os.remove(zip_path)
        return (True, filename)
    except subprocess.CalledProcessError as e:
        return (False, f"{filename}: {e.stderr.decode()}")
    except Exception as e:
        return (False, f"{filename}: {str(e)}")


def unzip_new_files(snapshot_dir: Path, months: list = None) -> int:
    """自动扫描并解压新的 zip 文件（多线程）"""
    if not snapshot_dir.exists():
        logger.warning(f"快照目录不存在: {snapshot_dir}")
        return 0
    
    # 确定扫描范围
    if months:
        scan_dirs = [snapshot_dir / m for m in months if (snapshot_dir / m).exists()]
    else:
        scan_dirs = [snapshot_dir]
    
    tasks = []
    for scan_dir in scan_dirs:
        for dirpath, _, filenames in os.walk(scan_dir):
            for filename in filenames:
                if not filename.lower().endswith(".zip"):
                    continue
                
                base_name = os.path.splitext(filename)[0]
                csv_path = Path(dirpath) / f"{base_name}.csv"
                if csv_path.exists():
                    continue
                
                zip_path = Path(dirpath) / filename
                tasks.append((zip_path, dirpath, filename))
    
    if not tasks:
        logger.info("没有新的压缩包需要解压")
        return 0
    
    logger.info(f"发现 {len(tasks)} 个新的压缩包")
    success_count = 0
    
    # 多线程解压
    with ThreadPoolExecutor(max_workers=MAX_UNZIP_WORKERS) as executor:
        futures = {executor.submit(unzip_single_file, task): task for task in tasks}
        
        for future in as_completed(futures):
            success, msg = future.result()
            if success:
                logger.debug(f"✓ 已解压: {msg}")
                success_count += 1
            else:
                logger.error(f"✗ 解压失败: {msg}")
    
    logger.info(f"解压完成: {success_count}/{len(tasks)}")
    return success_count


def parse_csv_snapshots(snapshot_dir: Path, months: list = None) -> dict:
    """
    解析 CSV 快照文件，返回未复权数据的字典
    
    优化：返回字典格式 {symbol: DataFrame}，便于增量处理
    
    Returns:
        dict: {symbol: DataFrame(index=date, columns=[open,high,low,close,volume,amount])}
    """
    if not snapshot_dir.exists():
        return {}
    
    # 确定扫描范围
    if months:
        scan_dirs = [snapshot_dir / m for m in months if (snapshot_dir / m).exists()]
    else:
        scan_dirs = [snapshot_dir]
    
    logger.info(f"开始读取 CSV 快照 (范围: {months if months else '全量'})...")
    
    # 收集器: {symbol: {date: row_data}}
    symbol_buffer = {}
    file_count = 0
    
    cleaner = DataCleaner()
    
    for scan_dir in scan_dirs:
        for dirpath, _, filenames in os.walk(scan_dir):
            for filename in filenames:
                if not filename.lower().endswith(".csv"):
                    continue
                
                # 从文件名提取日期
                m = DATE_PATTERN.search(filename)
                if not m:
                    continue
                date_str = m.group(1)
                
                try:
                    date_ts = pd.to_datetime(date_str)
                except:
                    continue
                
                file_path = Path(dirpath) / filename
                
                try:
                    df = pd.read_csv(file_path, dtype={"symbol": str})
                except Exception as e:
                    logger.warning(f"读取失败 {filename}: {e}")
                    continue
                
                file_count += 1
                
                # 标准化列名
                df.columns = [c.strip().lower() for c in df.columns]
                
                if "symbol" not in df.columns:
                    continue
                
                # 标准化股票代码
                df["symbol"] = df["symbol"].apply(cleaner.normalize_symbol)
                df = df.dropna(subset=["symbol"])
                
                # 必须包含的基础列
                if not {"open", "close"}.issubset(df.columns):
                    continue
                
                # 补全列
                for col in ["high", "low"]:
                    if col not in df.columns:
                        df[col] = df["close"]
                
                if "volume" not in df.columns:
                    df["volume"] = 0
                else:
                    df["volume"] = df["volume"].fillna(0)
                
                if "amount" not in df.columns:
                    df["amount"] = 0
                else:
                    df["amount"] = df["amount"].fillna(0)
                
                # 转换为字典格式
                records = df.to_dict('records')
                for rec in records:
                    sym = rec['symbol']
                    if not sym:
                        continue
                    
                    if sym not in symbol_buffer:
                        symbol_buffer[sym] = {}
                    
                    symbol_buffer[sym][date_ts] = {
                        "open": rec["open"],
                        "high": rec["high"],
                        "low": rec["low"],
                        "close": rec["close"],
                        "volume": rec["volume"],
                        "amount": rec["amount"]
                    }
    
    logger.info(f"读取完成: {file_count} 个文件, 涉及 {len(symbol_buffer)} 个标的")
    
    # 转换为 DataFrame 字典
    symbol_dataframes = {}
    for symbol, date_map in symbol_buffer.items():
        dates = sorted(date_map.keys())
        df = pd.DataFrame([date_map[d] for d in dates], index=dates)
        df.index.name = "trade_date"
        symbol_dataframes[symbol] = df
    
    return symbol_dataframes


def apply_forward_adjust_fast(df: pd.DataFrame, factor_df: pd.DataFrame) -> pd.DataFrame:
    """
    快速前复权计算（借鉴原版的高效实现）
    
    Args:
        df: DataFrame with DatetimeIndex, columns=[open,high,low,close,volume,amount]
        factor_df: DataFrame with columns=[trade_date, adj_factor]
        
    Returns:
        复权后的 DataFrame
    """
    if df.empty or factor_df.empty:
        return df
    
    try:
        df = df.copy()
        
        # 确保因子表的日期为索引
        if 'trade_date' in factor_df.columns:
            factor_df = factor_df.set_index('trade_date')
        
        # 去重并排序
        factor_df = factor_df[~factor_df.index.duplicated(keep='last')]
        factor_df = factor_df.sort_index()
        
        # 使用reindex对齐（比merge快）
        factors = factor_df['adj_factor'].reindex(df.index, method='ffill')
        
        # 填充缺失值
        if factors.isna().any():
            if not factor_df.empty:
                factors = factors.fillna(factor_df['adj_factor'].iloc[0])
            else:
                factors = factors.fillna(1.0)
        
        # 计算最新因子
        latest_factor = factors.iloc[-1]
        if pd.isna(latest_factor) or latest_factor == 0:
            latest_factor = 1.0
        
        # 前复权：Price_qfq = Price_raw * (Factor_curr / Factor_latest)
        scale_series = factors / latest_factor
        
        # 应用到价格列
        for col in ['open', 'high', 'low', 'close']:
            if col in df.columns:
                df[col] = df[col] * scale_series
        
        return df
        
    except Exception as e:
        logger.error(f"复权计算失败: {e}")
        return df


def apply_adjust_factors_smart(
    symbol_dataframes: dict,
    adjust_factor_dir: Path,
    parallel: bool = False
) -> dict:
    """
    智能复权处理（根据数量决定是否并行）
    
    Args:
        symbol_dataframes: {symbol: DataFrame}
        adjust_factor_dir: 复权因子目录
        parallel: 是否强制并行
        
    Returns:
        {symbol: 复权后的DataFrame}
    """
    if not symbol_dataframes:
        return {}
    
    symbol_count = len(symbol_dataframes)
    logger.info(f"开始复权处理: {symbol_count} 只股票")
    
    # 根据数量决定是否并行
    use_parallel = parallel or symbol_count > PARALLEL_THRESHOLD
    
    if use_parallel:
        logger.info(f"使用多线程处理（数量 > {PARALLEL_THRESHOLD}）")
        return _apply_adjust_parallel(symbol_dataframes, adjust_factor_dir)
    else:
        logger.info("使用单线程处理（数量较少，更快）")
        return _apply_adjust_sequential(symbol_dataframes, adjust_factor_dir)


def _apply_adjust_sequential(symbol_dataframes: dict, adjust_factor_dir: Path) -> dict:
    """单线程复权处理"""
    adjusted_dict = {}
    success_count = 0
    
    for symbol, df in symbol_dataframes.items():
        factor_path = adjust_factor_dir / f"{symbol}.csv"
        
        # 无复权因子，直接使用原数据
        if not factor_path.exists():
            adjusted_dict[symbol] = df
            continue
        
        try:
            factor_df = pd.read_csv(factor_path)
            factor_df['trade_date'] = pd.to_datetime(factor_df['date'])
            
            # 使用快速复权方法
            adjusted = apply_forward_adjust_fast(df, factor_df)
            adjusted_dict[symbol] = adjusted
            success_count += 1
            
        except Exception as e:
            logger.warning(f"复权失败 {symbol}: {e}, 使用原始数据")
            adjusted_dict[symbol] = df
    
    logger.info(f"复权完成: {success_count}/{len(symbol_dataframes)} 只股票")
    return adjusted_dict


def _apply_adjust_parallel(symbol_dataframes: dict, adjust_factor_dir: Path) -> dict:
    """多线程复权处理"""
    def process_one(symbol: str, df: pd.DataFrame) -> Tuple[str, pd.DataFrame]:
        factor_path = adjust_factor_dir / f"{symbol}.csv"
        
        if not factor_path.exists():
            return (symbol, df)
        
        try:
            factor_df = pd.read_csv(factor_path)
            factor_df['trade_date'] = pd.to_datetime(factor_df['date'])
            adjusted = apply_forward_adjust_fast(df, factor_df)
            return (symbol, adjusted)
        except Exception as e:
            logger.warning(f"复权失败 {symbol}: {e}")
            return (symbol, df)
    
    adjusted_dict = {}
    success_count = 0
    
    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = {
            executor.submit(process_one, symbol, df): symbol 
            for symbol, df in symbol_dataframes.items()
        }
        
        for future in as_completed(futures):
            symbol, adjusted = future.result()
            adjusted_dict[symbol] = adjusted
            success_count += 1
            
            if success_count % 100 == 0:
                logger.info(f"进度: {success_count}/{len(symbol_dataframes)}")
    
    logger.info(f"复权完成: {success_count}/{len(symbol_dataframes)} 只股票")
    return adjusted_dict


def save_to_parquet_smart(
    symbol_dataframes: dict,
    storage: StorageManager,
    table_name: str = "stock_daily"
) -> int:
    """
    智能保存到Parquet（优化去重逻辑）
    
    Args:
        symbol_dataframes: {symbol: DataFrame}
        storage: 存储管理器
        table_name: 表名
        
    Returns:
        保存的记录数
    """
    if not symbol_dataframes:
        return 0
    
    logger.info(f"保存 {len(symbol_dataframes)} 只股票到 Parquet...")
    
    # 转换为统一DataFrame
    all_rows = []
    for symbol, df in symbol_dataframes.items():
        df = df.reset_index()
        df['symbol'] = symbol
        all_rows.append(df)
    
    combined_df = pd.concat(all_rows, ignore_index=True)
    
    # 添加年份分区
    combined_df['year'] = combined_df['trade_date'].dt.year
    
    # 清洗数据
    cleaner = DataCleaner()
    combined_df = cleaner.clean_ohlcv(combined_df)
    
    # 保存
    storage.save_parquet(
        df=combined_df,
        table_name=table_name,
        partition_by="year",
        mode="append"
    )
    
    return len(combined_df)


def update_offline_data_optimized(
    snapshot_dir: Path,
    adjust_factor_dir: Path,
    storage: StorageManager,
    incremental: bool = True
) -> int:
    """
    优化的离线数据更新流程
    
    优化点：
    1. 只处理有新数据的股票（增量更新）
    2. 使用快速复权算法（reindex代替merge）
    3. 智能选择单/多线程
    
    Returns:
        更新的记录数
    """
    # 1. 解压新文件
    months = get_target_months(lookback=1) if incremental else None
    unzip_count = unzip_new_files(snapshot_dir, months)
    
    # 2. 解析 CSV（返回字典格式）
    symbol_dataframes = parse_csv_snapshots(snapshot_dir, months)
    if not symbol_dataframes:
        logger.warning("未读取到任何数据")
        return 0
    
    total_records = sum(len(df) for df in symbol_dataframes.values())
    logger.info(f"解析完成: {len(symbol_dataframes)} 只股票, {total_records} 条记录")
    
    # 3. 复权处理（智能选择单/多线程）
    symbol_dataframes = apply_adjust_factors_smart(
        symbol_dataframes, 
        adjust_factor_dir,
        parallel=not incremental  # 全量更新时用多线程
    )
    
    # 4. 保存到 Parquet
    count = save_to_parquet_smart(symbol_dataframes, storage)
    
    return count


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="离线数据更新脚本（优化版）")
    parser.add_argument("--full", action="store_true", help="全量更新（默认增量）")
    parser.add_argument("--snapshot-dir", type=str, help="自定义快照目录")
    parser.add_argument("--factor-dir", type=str, help="自定义复权因子目录")
    parser.add_argument("--notify", action="store_true", help="发送飞书通知")
    parser.add_argument("--parallel", action="store_true", help="强制使用并行处理")
    
    args = parser.parse_args()
    
    # 确定数据源路径
    snapshot_dir = Path(args.snapshot_dir) if args.snapshot_dir else SNAPSHOT_DIR
    adjust_factor_dir = Path(args.factor_dir) if args.factor_dir else ADJUST_FACTOR_DIR
    
    storage = StorageManager(WAREHOUSE_DIR, DUCKDB_PATH)
    
    try:
        logger.info("=" * 60)
        logger.info("离线数据更新（优化版）")
        logger.info("=" * 60)
        logger.info(f"快照目录: {snapshot_dir}")
        logger.info(f"复权因子: {adjust_factor_dir}")
        logger.info(f"更新模式: {'全量' if args.full else '增量'}")
        
        # 记录开始时间
        start_time = datetime.now()
        
        # 执行更新
        count = update_offline_data_optimized(
            snapshot_dir=snapshot_dir,
            adjust_factor_dir=adjust_factor_dir,
            storage=storage,
            incremental=not args.full
        )
        
        # 计算耗时
        elapsed = (datetime.now() - start_time).total_seconds()
        logger.info(f"数据更新完成: {count} 条记录, 耗时 {elapsed:.1f} 秒")
        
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
        
        # 显示统计信息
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
            logger.info("=" * 60)
            logger.info("数据库统计")
            logger.info("=" * 60)
            logger.info(f"  总记录数: {row['total_rows']:,}")
            logger.info(f"  股票数量: {row['total_symbols']:,}")
            logger.info(f"  日期范围: {row['min_date']} ~ {row['max_date']}")
        
        # 发送飞书通知（可选）
        if args.notify:
            try:
                from services.feishu_sync import FeishuBot
                bot = FeishuBot()
                bot.send_update_notification(
                    stock_count=int(row['total_symbols']) if not stats.empty else 0,
                    etf_count=0,
                    success=True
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
