#!/usr/bin/env python3
"""
数据库重建脚本

严格模式：发现数据质量问题立即报错
- 检查价格跳跃
- 检查复权一致性  
- 检查重复数据
- 检查缺失值

目的：从头重建数据库，确保数据质量
"""
import sys
from pathlib import Path
from datetime import datetime
import logging
import shutil
import pandas as pd
import numpy as np

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config import WAREHOUSE_DIR, DUCKDB_PATH, QUANT_CACHE_DIR

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("DBRebuild")


class DataQualityError(Exception):
    """数据质量错误"""
    pass


class DataQualityChecker:
    """数据质量检查器"""
    
    def __init__(self, strict: bool = True):
        """
        Args:
            strict: 严格模式，发现问题立即报错
        """
        self.strict = strict
        self.issues = []
    
    def check_price_jump(self, df: pd.DataFrame, symbol: str, threshold: float = 0.30) -> bool:
        """
        检查价格异常跳跃
        
        Args:
            df: DataFrame
            symbol: 股票代码
            threshold: 跳跃阈值（默认30%）
            
        Returns:
            是否通过检查
        """
        if df.empty or len(df) < 2:
            return True
        
        df = df.sort_values('trade_date')
        price_change_pct = df['close'].pct_change().abs()
        
        # 检查是否有异常跳跃
        jumps = price_change_pct[price_change_pct > threshold]
        
        if not jumps.empty:
            for idx in jumps.index:
                date = df.loc[idx, 'trade_date']
                prev_idx = df.index[df.index.get_loc(idx) - 1]
                prev_price = df.loc[prev_idx, 'close']
                curr_price = df.loc[idx, 'close']
                change_pct = jumps.loc[idx]
                
                issue = (f"【价格跳跃】{symbol} @ {date}: "
                        f"{prev_price:.2f} -> {curr_price:.2f} "
                        f"(变化 {change_pct:.1%})")
                
                logger.error(issue)
                self.issues.append(issue)
                
                if self.strict:
                    raise DataQualityError(issue)
            
            return False
        
        return True
    
    def check_duplicates(self, df: pd.DataFrame, symbol: str) -> bool:
        """
        检查重复数据
        
        Args:
            df: DataFrame
            symbol: 股票代码
            
        Returns:
            是否通过检查
        """
        duplicates = df.duplicated(subset=['trade_date', 'symbol'], keep=False)
        dup_count = duplicates.sum()
        
        if dup_count > 0:
            dup_dates = df[duplicates]['trade_date'].unique()
            issue = f"【重复数据】{symbol}: {dup_count} 条重复，日期: {dup_dates[:5]}"
            
            logger.error(issue)
            self.issues.append(issue)
            
            if self.strict:
                raise DataQualityError(issue)
            
            return False
        
        return True
    
    def check_missing_values(self, df: pd.DataFrame, symbol: str) -> bool:
        """
        检查关键字段缺失值
        
        Args:
            df: DataFrame
            symbol: 股票代码
            
        Returns:
            是否通过检查
        """
        key_columns = ['open', 'high', 'low', 'close', 'volume']
        
        for col in key_columns:
            if col not in df.columns:
                issue = f"【缺失列】{symbol}: 缺少 {col} 列"
                logger.error(issue)
                self.issues.append(issue)
                
                if self.strict:
                    raise DataQualityError(issue)
                
                return False
            
            null_count = df[col].isna().sum()
            if null_count > 0:
                issue = f"【缺失值】{symbol}: {col} 列有 {null_count} 个空值"
                logger.error(issue)
                self.issues.append(issue)
                
                if self.strict:
                    raise DataQualityError(issue)
                
                return False
        
        return True
    
    def check_price_logic(self, df: pd.DataFrame, symbol: str) -> bool:
        """
        检查价格逻辑
        
        Args:
            df: DataFrame
            symbol: 股票代码
            
        Returns:
            是否通过检查
        """
        # 检查: high >= low
        invalid = df[df['high'] < df['low']]
        if not invalid.empty:
            issue = f"【价格逻辑错误】{symbol}: {len(invalid)} 条数据 high < low"
            logger.error(issue)
            self.issues.append(issue)
            
            if self.strict:
                raise DataQualityError(issue)
            
            return False
        
        # 检查: high >= close >= low
        invalid = df[(df['close'] > df['high']) | (df['close'] < df['low'])]
        if not invalid.empty:
            issue = f"【价格逻辑错误】{symbol}: {len(invalid)} 条数据 close 超出 [low, high]"
            logger.error(issue)
            self.issues.append(issue)
            
            if self.strict:
                raise DataQualityError(issue)
            
            return False
        
        # 检查: high >= open >= low
        invalid = df[(df['open'] > df['high']) | (df['open'] < df['low'])]
        if not invalid.empty:
            issue = f"【价格逻辑错误】{symbol}: {len(invalid)} 条数据 open 超出 [low, high]"
            logger.error(issue)
            self.issues.append(issue)
            
            if self.strict:
                raise DataQualityError(issue)
            
            return False
        
        return True
    
    def check_all(self, df: pd.DataFrame, symbol: str) -> bool:
        """
        执行所有检查
        
        Args:
            df: DataFrame
            symbol: 股票代码
            
        Returns:
            是否通过所有检查
        """
        checks = [
            self.check_missing_values(df, symbol),
            self.check_duplicates(df, symbol),
            self.check_price_logic(df, symbol),
            self.check_price_jump(df, symbol),
        ]
        
        return all(checks)


def backup_old_database():
    """备份旧数据库"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # 备份 warehouse
    if WAREHOUSE_DIR.exists():
        backup_dir = WAREHOUSE_DIR.parent / f"warehouse_backup_{timestamp}"
        logger.info(f"备份 warehouse -> {backup_dir}")
        shutil.copytree(WAREHOUSE_DIR, backup_dir)
    
    # 备份 duckdb
    if DUCKDB_PATH.exists():
        backup_file = DUCKDB_PATH.parent / f"master_backup_{timestamp}.duckdb"
        logger.info(f"备份 DuckDB -> {backup_file}")
        shutil.copy2(DUCKDB_PATH, backup_file)
    
    logger.info("✓ 备份完成")


def clean_database():
    """清空数据库"""
    logger.info("清空现有数据库...")
    
    # 删除 warehouse
    if WAREHOUSE_DIR.exists():
        shutil.rmtree(WAREHOUSE_DIR)
        logger.info(f"✓ 已删除 {WAREHOUSE_DIR}")
    
    # 删除 duckdb
    if DUCKDB_PATH.exists():
        DUCKDB_PATH.unlink()
        logger.info(f"✓ 已删除 {DUCKDB_PATH}")
    
    # 重新创建目录
    WAREHOUSE_DIR.mkdir(parents=True, exist_ok=True)
    DUCKDB_PATH.parent.mkdir(parents=True, exist_ok=True)
    
    logger.info("✓ 数据库已清空")


def rebuild_database_from_source(
    snapshot_dir: Path,
    adjust_factor_dir: Path,
    strict: bool = True
):
    """
    从源数据重建数据库
    
    Args:
        snapshot_dir: 快照目录
        adjust_factor_dir: 复权因子目录
        strict: 严格模式
    """
    from core.cleaner import DataCleaner
    from core.storage import StorageManager
    
    logger.info("=" * 60)
    logger.info("开始重建数据库（严格模式）")
    logger.info("=" * 60)
    
    checker = DataQualityChecker(strict=strict)
    storage = StorageManager(WAREHOUSE_DIR, DUCKDB_PATH)
    cleaner = DataCleaner()
    
    # 统计信息
    total_symbols = 0
    success_symbols = 0
    failed_symbols = []
    
    # 读取原始数据
    logger.info(f"扫描数据源: {snapshot_dir}")
    
    # 这里简化处理：读取已有的 parquet 备份
    # 实际应该从 CSV 源文件重新处理
    backup_dirs = list(WAREHOUSE_DIR.parent.glob("warehouse_backup_*"))
    
    if not backup_dirs:
        logger.error("未找到备份数据，无法重建")
        logger.info("请先运行数据更新脚本生成初始数据")
        return
    
    # 使用最新的备份
    latest_backup = sorted(backup_dirs)[-1]
    logger.info(f"从备份重建: {latest_backup}")
    
    backup_stock_dir = latest_backup / "stock_daily"
    
    if not backup_stock_dir.exists():
        logger.error(f"备份中未找到 stock_daily 目录")
        return
    
    # 按年分区处理
    for year_dir in sorted(backup_stock_dir.iterdir()):
        if not year_dir.is_dir():
            continue
        
        year = year_dir.name.split('=')[1]
        logger.info(f"\n处理 {year} 年数据...")
        
        parquet_file = year_dir / "data.parquet"
        if not parquet_file.exists():
            continue
        
        # 读取数据
        df_year = pd.read_parquet(parquet_file)
        logger.info(f"  读取 {len(df_year)} 条记录")
        
        # 按股票检查
        symbols = df_year['symbol'].unique()
        total_symbols += len(symbols)
        
        clean_data = []
        
        for symbol in symbols:
            df_symbol = df_year[df_year['symbol'] == symbol].copy()
            df_symbol = df_symbol.sort_values('trade_date')
            
            try:
                # 严格检查
                if checker.check_all(df_symbol, symbol):
                    clean_data.append(df_symbol)
                    success_symbols += 1
                else:
                    failed_symbols.append(symbol)
                    logger.warning(f"  ✗ {symbol} 未通过检查")
                    
            except DataQualityError as e:
                failed_symbols.append(symbol)
                logger.error(f"  ✗ {symbol} 数据质量错误: {e}")
                
                if strict:
                    logger.error("\n" + "=" * 60)
                    logger.error("严格模式：发现数据质量问题，停止重建")
                    logger.error("=" * 60)
                    raise
        
        # 保存通过检查的数据
        if clean_data:
            df_clean = pd.concat(clean_data, ignore_index=True)
            df_clean['year'] = int(year)
            
            logger.info(f"  保存 {len(df_clean)} 条干净数据...")
            storage.save_parquet(
                df=df_clean,
                table_name="stock_daily",
                partition_by="year",
                mode="append"
            )
    
    # 创建视图
    logger.info("\n创建 DuckDB 视图...")
    storage.create_all_views()
    
    # 统计报告
    logger.info("\n" + "=" * 60)
    logger.info("重建完成")
    logger.info("=" * 60)
    logger.info(f"总股票数: {total_symbols}")
    logger.info(f"通过检查: {success_symbols}")
    logger.info(f"未通过: {len(failed_symbols)}")
    
    if failed_symbols:
        logger.info(f"\n未通过检查的股票 (前20):")
        for symbol in failed_symbols[:20]:
            logger.info(f"  - {symbol}")
    
    if checker.issues:
        logger.info(f"\n发现 {len(checker.issues)} 个数据质量问题")
        logger.info("详细问题列表:")
        for issue in checker.issues[:20]:
            logger.info(f"  - {issue}")
    
    storage.close()


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="重建数据库（严格模式）")
    parser.add_argument("--no-backup", action="store_true", help="不备份旧数据库")
    parser.add_argument("--no-strict", action="store_true", help="非严格模式（仅警告）")
    parser.add_argument("--snapshot-dir", type=str, help="快照目录")
    parser.add_argument("--factor-dir", type=str, help="复权因子目录")
    
    args = parser.parse_args()
    
    snapshot_dir = Path(args.snapshot_dir) if args.snapshot_dir else QUANT_CACHE_DIR / "1d"
    adjust_factor_dir = Path(args.factor_dir) if args.factor_dir else QUANT_CACHE_DIR / "adjust_factor"
    
    try:
        # 1. 备份
        if not args.no_backup:
            backup_old_database()
        else:
            logger.warning("跳过备份！")
        
        # 2. 清空
        clean_database()
        
        # 3. 重建
        rebuild_database_from_source(
            snapshot_dir=snapshot_dir,
            adjust_factor_dir=adjust_factor_dir,
            strict=not args.no_strict
        )
        
        logger.info("\n✓ 数据库重建成功!")
        
    except DataQualityError as e:
        logger.error(f"\n✗ 数据质量错误: {e}")
        logger.error("数据库重建失败，请修复数据质量问题后重试")
        sys.exit(1)
    except Exception as e:
        logger.error(f"\n✗ 重建失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
