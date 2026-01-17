#!/usr/bin/env python3
"""
离线数据更新脚本（A股主数据源）
处理供应商提供的加密 zip 文件 -> 解压 -> 清洗 -> Parquet -> DuckDB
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
logger = logging.getLogger("OfflineUpdate")

# ==================== 配置 ====================
DATE_PATTERN = re.compile(r"(\d{8})")
ZIP_TOOL = "7z"
SALT = "vvtr123!@#qwe"

# 数据源路径（使用 quant 项目的缓存）
SOURCE_ROOT = QUANT_CACHE_DIR
SNAPSHOT_DIR = SOURCE_ROOT / "1d"  # zip/csv 文件
ADJUST_FACTOR_DIR = SOURCE_ROOT / "adjust_factor"  # 复权因子


def get_zip_password(filename: str) -> str:
    """根据文件名和盐值生成SHA256加密密码"""
    data_to_hash = f"{filename}{SALT}".encode("utf-8")
    return hashlib.sha256(data_to_hash).hexdigest()


def get_target_months(lookback: int = 1) -> list:
    """
    获取当前月份及过去N个月份的字符串列表 (格式: YYYYMM)
    """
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


def unzip_new_files(snapshot_dir: Path, months: list = None) -> int:
    """
    自动扫描并解压新的 zip 文件
    
    Returns:
        解压成功的文件数
    """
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
                
                # 检查是否已解压（存在同名csv）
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
    
    for zip_path, dirpath, filename in tasks:
        password = get_zip_password(filename)
        cmd = [ZIP_TOOL, "x", f"-p{password}", "-y", f"-o{dirpath}", str(zip_path)]
        
        try:
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            logger.info(f"已解压: {filename}")
            os.remove(zip_path)  # 解压成功后删除zip
            success_count += 1
        except subprocess.CalledProcessError as e:
            logger.error(f"解压失败 {filename}: {e.stderr.decode()}")
        except Exception as e:
            logger.error(f"处理错误 {filename}: {e}")
    
    return success_count


def parse_csv_snapshots(snapshot_dir: Path, months: list = None) -> pd.DataFrame:
    """
    解析 CSV 快照文件，返回未复权的原始数据
    
    Returns:
        DataFrame with columns: [trade_date, symbol, open, high, low, close, volume, amount]
    """
    if not snapshot_dir.exists():
        return pd.DataFrame()
    
    # 确定扫描范围
    if months:
        scan_dirs = [snapshot_dir / m for m in months if (snapshot_dir / m).exists()]
    else:
        scan_dirs = [snapshot_dir]
    
    logger.info(f"开始读取 CSV 快照 (范围: {months if months else '全量'})...")
    
    # 收集器: {symbol: {date: row_data}}
    symbol_buffer = {}
    file_count = 0
    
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
                cleaner = DataCleaner()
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
    
    # 转换为 DataFrame
    all_rows = []
    for symbol, date_map in symbol_buffer.items():
        for date_ts, data in date_map.items():
            all_rows.append({
                "trade_date": date_ts,
                "symbol": symbol,
                **data
            })
    
    return pd.DataFrame(all_rows)


def apply_adjust_factors(
    df: pd.DataFrame,
    adjust_factor_dir: Path
) -> pd.DataFrame:
    """
    对数据进行前复权处理
    
    Args:
        df: 未复权的 DataFrame
        adjust_factor_dir: 复权因子目录
    """
    if df.empty:
        return df
    
    logger.info("开始复权处理...")
    cleaner = DataCleaner()
    adjusted_rows = []
    
    symbols = df["symbol"].unique()
    success_count = 0
    
    for symbol in symbols:
        symbol_df = df[df["symbol"] == symbol].copy()
        
        # 读取复权因子
        factor_path = adjust_factor_dir / f"{symbol}.csv"
        if not factor_path.exists():
            # 无复权因子，直接使用原数据
            adjusted_rows.append(symbol_df)
            continue
        
        try:
            factor_df = pd.read_csv(factor_path)
            factor_df['date'] = pd.to_datetime(factor_df['date'])
            factor_df = factor_df.rename(columns={'date': 'trade_date', 'adj_factor': 'adj_factor'})
            
            # 应用复权
            adjusted = cleaner.apply_forward_adjust(symbol_df, factor_df)
            adjusted_rows.append(adjusted)
            success_count += 1
            
        except Exception as e:
            logger.warning(f"复权失败 {symbol}: {e}, 使用原始数据")
            adjusted_rows.append(symbol_df)
    
    logger.info(f"复权处理完成: {success_count}/{len(symbols)} 只股票")
    
    return pd.concat(adjusted_rows, ignore_index=True)


def update_offline_data(
    snapshot_dir: Path,
    adjust_factor_dir: Path,
    storage: StorageManager,
    incremental: bool = True
) -> int:
    """
    更新离线数据到 Parquet + DuckDB
    
    Args:
        snapshot_dir: 快照目录
        adjust_factor_dir: 复权因子目录
        storage: 存储管理器
        incremental: 是否增量更新（仅处理最近2个月）
        
    Returns:
        更新的记录数
    """
    # 1. 解压新文件
    months = get_target_months(lookback=1) if incremental else None
    unzip_count = unzip_new_files(snapshot_dir, months)
    logger.info(f"解压完成: {unzip_count} 个文件")
    
    # 2. 解析 CSV
    df = parse_csv_snapshots(snapshot_dir, months)
    if df.empty:
        logger.warning("未读取到任何数据")
        return 0
    
    logger.info(f"解析完成: {len(df)} 条原始记录")
    
    # 3. 复权处理
    df = apply_adjust_factors(df, adjust_factor_dir)
    
    # 4. 清洗数据
    cleaner = DataCleaner()
    df = cleaner.clean_ohlcv(df)
    
    # 5. 添加分区字段
    df["year"] = df["trade_date"].dt.year
    
    # 6. 保存到 Parquet
    logger.info("保存到 Parquet...")
    storage.save_parquet(
        df=df,
        table_name="stock_daily",
        partition_by="year",
        mode="append"
    )
    
    return len(df)


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="离线数据更新脚本（A股主数据源）")
    parser.add_argument("--full", action="store_true", help="全量更新（默认增量）")
    parser.add_argument("--snapshot-dir", type=str, help="自定义快照目录")
    parser.add_argument("--factor-dir", type=str, help="自定义复权因子目录")
    parser.add_argument("--notify", action="store_true", help="发送飞书通知")
    
    args = parser.parse_args()
    
    # 确定数据源路径
    snapshot_dir = Path(args.snapshot_dir) if args.snapshot_dir else SNAPSHOT_DIR
    adjust_factor_dir = Path(args.factor_dir) if args.factor_dir else ADJUST_FACTOR_DIR
    
    storage = StorageManager(WAREHOUSE_DIR, DUCKDB_PATH)
    
    try:
        logger.info("=== 开始离线数据更新 ===")
        logger.info(f"快照目录: {snapshot_dir}")
        logger.info(f"复权因子: {adjust_factor_dir}")
        logger.info(f"更新模式: {'全量' if args.full else '增量'}")
        
        # 执行更新
        count = update_offline_data(
            snapshot_dir=snapshot_dir,
            adjust_factor_dir=adjust_factor_dir,
            storage=storage,
            incremental=not args.full
        )
        
        logger.info(f"数据更新完成: {count} 条记录")
        
        # 刷新 DuckDB 视图
        logger.info("刷新 DuckDB 视图...")
        storage.create_all_views()
        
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
            logger.info("=== 数据库统计 ===")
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
        
        logger.info("=== 更新完成 ===")
        
    finally:
        storage.close()


if __name__ == "__main__":
    main()
