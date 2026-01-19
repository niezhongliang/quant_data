"""
数据服务层
为 Streamlit 和其他应用提供统一的数据访问接口
"""
import logging
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
import pandas as pd

from core.storage import StorageManager
from config import WAREHOUSE_DIR, DUCKDB_PATH

logger = logging.getLogger(__name__)


class DataService:
    """
    数据服务类
    
    作为 Streamlit 和飞书同步的统一数据接口
    封装 DuckDB 查询，提供业务级别的数据访问方法
    """
    
    def __init__(self, storage: Optional[StorageManager] = None, read_only: bool = True):
        """
        初始化数据服务
        
        Args:
            storage: StorageManager 实例
            read_only: 是否使用只读模式（默认True，避免锁冲突）
        """
        if storage is None:
            storage = StorageManager(WAREHOUSE_DIR, DUCKDB_PATH, read_only=read_only)
        self.storage = storage
    
    def close(self):
        """关闭连接"""
        self.storage.close()
    
    # ==================== 股票数据查询 ====================
    
    def get_stock_daily(
        self,
        symbol: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: int = 500
    ) -> pd.DataFrame:
        """
        获取股票日线数据
        
        Args:
            symbol: 股票代码
            start_date: 开始日期 (YYYY-MM-DD 或 YYYYMMDD)
            end_date: 结束日期
            limit: 最大返回行数
        """
        if start_date is None:
            start_date = (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
        if end_date is None:
            end_date = datetime.now().strftime("%Y-%m-%d")
        
        # 格式化日期
        start_date = self._format_date(start_date)
        end_date = self._format_date(end_date)
        
        sql = f"""
        SELECT trade_date, symbol, open, high, low, close, volume, amount
        FROM v_stock_daily
        WHERE symbol = '{symbol}'
          AND trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
        ORDER BY trade_date DESC
        LIMIT {limit}
        """
        
        df = self.storage.query(sql)
        if not df.empty:
            df = df.sort_values("trade_date")
        return df
    
    def get_latest_price(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        获取股票最新价格 (毫秒级响应)
        """
        sql = f"""
        SELECT trade_date, symbol, open, high, low, close, volume, amount
        FROM v_stock_daily
        WHERE symbol = '{symbol}'
        ORDER BY trade_date DESC
        LIMIT 1
        """
        
        df = self.storage.query(sql)
        if df.empty:
            return None
        
        row = df.iloc[0]
        return {
            "trade_date": str(row["trade_date"])[:10],
            "symbol": row["symbol"],
            "open": row["open"],
            "high": row["high"],
            "low": row["low"],
            "close": row["close"],
            "volume": row["volume"],
            "amount": row["amount"],
        }
    
    def get_multiple_stocks(
        self,
        symbols: List[str],
        start_date: str,
        end_date: str
    ) -> pd.DataFrame:
        """
        批量获取多只股票数据
        """
        symbols_str = "', '".join(symbols)
        start_date = self._format_date(start_date)
        end_date = self._format_date(end_date)
        
        sql = f"""
        SELECT trade_date, symbol, open, high, low, close, volume, amount
        FROM v_stock_daily
        WHERE symbol IN ('{symbols_str}')
          AND trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
        ORDER BY symbol, trade_date
        """
        
        return self.storage.query(sql)
    
    # ==================== 市场概览 ====================
    
    def get_market_summary(self, trade_date: Optional[str] = None) -> Dict[str, Any]:
        """
        获取市场概览数据
        """
        if trade_date is None:
            trade_date = self.storage.get_latest_date()
        
        if trade_date is None:
            return {}
        
        sql = f"""
        SELECT 
            COUNT(DISTINCT symbol) as total_stocks,
            SUM(amount) as total_amount,
            AVG(close) as avg_price,
            COUNT(CASE WHEN close > open THEN 1 END) as up_count,
            COUNT(CASE WHEN close < open THEN 1 END) as down_count
        FROM v_stock_daily
        WHERE trade_date = '{trade_date}'
        """
        
        df = self.storage.query(sql)
        if df.empty:
            return {}
        
        row = df.iloc[0]
        return {
            "trade_date": trade_date,
            "total_stocks": int(row["total_stocks"]) if row["total_stocks"] else 0,
            "total_amount": float(row["total_amount"]) if row["total_amount"] else 0,
            "avg_price": float(row["avg_price"]) if row["avg_price"] else 0,
            "up_count": int(row["up_count"]) if row["up_count"] else 0,
            "down_count": int(row["down_count"]) if row["down_count"] else 0,
        }
    
    def get_top_gainers(
        self,
        trade_date: Optional[str] = None,
        limit: int = 10
    ) -> pd.DataFrame:
        """
        获取涨幅榜
        """
        if trade_date is None:
            trade_date = self.storage.get_latest_date()
        
        sql = f"""
        WITH today AS (
            SELECT symbol, close, open
            FROM v_stock_daily
            WHERE trade_date = '{trade_date}'
        )
        SELECT 
            symbol,
            close,
            open,
            ROUND((close - open) / open * 100, 2) as pct_change
        FROM today
        WHERE open > 0
        ORDER BY pct_change DESC
        LIMIT {limit}
        """
        
        return self.storage.query(sql)
    
    def get_top_losers(
        self,
        trade_date: Optional[str] = None,
        limit: int = 10
    ) -> pd.DataFrame:
        """
        获取跌幅榜
        """
        if trade_date is None:
            trade_date = self.storage.get_latest_date()
        
        sql = f"""
        WITH today AS (
            SELECT symbol, close, open
            FROM v_stock_daily
            WHERE trade_date = '{trade_date}'
        )
        SELECT 
            symbol,
            close,
            open,
            ROUND((close - open) / open * 100, 2) as pct_change
        FROM today
        WHERE open > 0
        ORDER BY pct_change ASC
        LIMIT {limit}
        """
        
        return self.storage.query(sql)
    
    def get_volume_leaders(
        self,
        trade_date: Optional[str] = None,
        limit: int = 10
    ) -> pd.DataFrame:
        """
        获取成交额排行
        """
        if trade_date is None:
            trade_date = self.storage.get_latest_date()
        
        sql = f"""
        SELECT symbol, close, volume, amount
        FROM v_stock_daily
        WHERE trade_date = '{trade_date}'
        ORDER BY amount DESC
        LIMIT {limit}
        """
        
        return self.storage.query(sql)
    
    # ==================== ETF 数据查询 ====================
    
    def get_etf_daily(
        self,
        symbol: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: int = 500
    ) -> pd.DataFrame:
        """
        获取 ETF 日线数据
        """
        if start_date is None:
            start_date = (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
        if end_date is None:
            end_date = datetime.now().strftime("%Y-%m-%d")
        
        start_date = self._format_date(start_date)
        end_date = self._format_date(end_date)
        
        sql = f"""
        SELECT trade_date, symbol, open, high, low, close, volume, amount
        FROM v_etf_daily
        WHERE symbol = '{symbol}'
          AND trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
        ORDER BY trade_date DESC
        LIMIT {limit}
        """
        
        df = self.storage.query(sql)
        if not df.empty:
            df = df.sort_values("trade_date")
        return df
    
    def get_etf_latest_price(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        获取 ETF 最新价格
        """
        sql = f"""
        SELECT trade_date, symbol, open, high, low, close, volume, amount
        FROM v_etf_daily
        WHERE symbol = '{symbol}'
        ORDER BY trade_date DESC
        LIMIT 1
        """
        
        df = self.storage.query(sql)
        if df.empty:
            return None
        
        row = df.iloc[0]
        return {
            "trade_date": str(row["trade_date"])[:10],
            "symbol": row["symbol"],
            "open": row["open"],
            "high": row["high"],
            "low": row["low"],
            "close": row["close"],
            "volume": row["volume"],
            "amount": row["amount"],
        }
    
    def get_all_etfs(self) -> List[str]:
        """
        获取所有 ETF 代码列表
        """
        sql = "SELECT DISTINCT symbol FROM v_etf_daily ORDER BY symbol"
        result = self.storage.query(sql)
        return result["symbol"].tolist() if not result.empty else []
    
    def get_etf_stats(self) -> Dict[str, Any]:
        """
        获取 ETF 数据库统计信息
        """
        stats = {}
        
        sql = """
        SELECT 
            MIN(trade_date) as min_date,
            MAX(trade_date) as max_date,
            COUNT(*) as total_rows,
            COUNT(DISTINCT symbol) as total_etfs
        FROM v_etf_daily
        """
        
        df = self.storage.query(sql)
        if not df.empty:
            row = df.iloc[0]
            stats = {
                "min_date": str(row["min_date"])[:10] if row["min_date"] else None,
                "max_date": str(row["max_date"])[:10] if row["max_date"] else None,
                "total_rows": int(row["total_rows"]) if row["total_rows"] else 0,
                "total_etfs": int(row["total_etfs"]) if row["total_etfs"] else 0,
            }
        
        return stats
    
    # ==================== 搜索功能 ====================
    
    def search_symbols(self, keyword: str) -> List[str]:
        """
        搜索股票代码
        """
        return self.storage.search_symbols(keyword)
    
    def get_all_symbols(self) -> List[str]:
        """
        获取所有股票代码
        """
        return self.storage.get_symbols_list()
    
    # ==================== 数据统计 ====================
    
    def get_data_stats(self) -> Dict[str, Any]:
        """
        获取数据库统计信息
        """
        stats = {}
        
        # 获取数据范围
        sql = """
        SELECT 
            MIN(trade_date) as min_date,
            MAX(trade_date) as max_date,
            COUNT(*) as total_rows,
            COUNT(DISTINCT symbol) as total_symbols
        FROM v_stock_daily
        """
        
        df = self.storage.query(sql)
        if not df.empty:
            row = df.iloc[0]
            stats = {
                "min_date": str(row["min_date"])[:10] if row["min_date"] else None,
                "max_date": str(row["max_date"])[:10] if row["max_date"] else None,
                "total_rows": int(row["total_rows"]) if row["total_rows"] else 0,
                "total_symbols": int(row["total_symbols"]) if row["total_symbols"] else 0,
            }
        
        return stats
    
    # ==================== 辅助方法 ====================
    
    @staticmethod
    def _format_date(date_str: str) -> str:
        """格式化日期为 YYYY-MM-DD"""
        date_str = str(date_str).replace("/", "-").strip()
        
        # 如果是 YYYYMMDD 格式
        if len(date_str) == 8 and date_str.isdigit():
            return f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}"
        
        return date_str[:10]
