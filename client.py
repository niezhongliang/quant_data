"""
Quant Data 客户端
供其他仓库使用的简化接口
"""
import pandas as pd
from typing import Optional, List
from datetime import datetime, timedelta
from pathlib import Path

from services.data_service import DataService
from core.storage import StorageManager
from config import WAREHOUSE_DIR, DUCKDB_READONLY_PATH


class QuantDataClient:
    """
    量化数据客户端（简化版）
    
    专为策略仓库设计的便捷接口，兼容 backtrader 使用习惯
    """
    
    def __init__(self):
        """
        初始化客户端，自动连接数据库
        
        使用只读副本，避免与 Streamlit 冲突
        """
        # 使用只读副本（避免锁冲突）
        readonly_db = Path(DUCKDB_READONLY_PATH)
        
        if readonly_db.exists():
            # 使用只读副本
            storage = StorageManager(WAREHOUSE_DIR, readonly_db, read_only=True)
            self.ds = DataService(storage=storage, read_only=True)
        else:
            # 降级：使用主库只读模式
            self.ds = DataService(read_only=True)
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
    
    def close(self):
        """关闭连接"""
        self.ds.close()
    
    # ==================== 股票数据 ====================
    
    def get_price(
        self,
        symbol: str,
        start: Optional[str] = None,
        end: Optional[str] = None,
        freq: str = "daily"
    ) -> pd.DataFrame:
        """
        获取股票价格数据（前复权）
        
        Args:
            symbol: 股票代码（6位数字）
            start: 开始日期 YYYY-MM-DD
            end: 结束日期 YYYY-MM-DD
            freq: 频率 "daily" (默认), "15m", "1m"
            
        Returns:
            DataFrame with columns: [trade_date, open, high, low, close, volume, amount]
            索引为 trade_date
            
        Example:
            client = QuantDataClient()
            df = client.get_price("000001", start="2024-01-01", end="2024-12-31")
        """
        if freq != "daily":
            raise NotImplementedError(f"频率 '{freq}' 暂未实现")
        
        df = self.ds.get_stock_daily(symbol, start, end)
        
        if not df.empty:
            df = df.set_index("trade_date")
            df.index = pd.to_datetime(df.index)
            # 移除 symbol 列，只保留 OHLCV
            if "symbol" in df.columns:
                df = df.drop(columns=["symbol"])
        
        return df
    
    def get_latest_price(self, symbol: str) -> Optional[float]:
        """
        获取最新收盘价
        
        Example:
            price = client.get_latest_price("000001")
        """
        latest = self.ds.get_latest_price(symbol)
        return latest["close"] if latest else None
    
    def get_batch_price(
        self,
        symbols: List[str],
        start: str,
        end: str
    ) -> pd.DataFrame:
        """
        批量获取多只股票数据
        
        Returns:
            MultiIndex DataFrame (trade_date, symbol)
        """
        return self.ds.get_multiple_stocks(symbols, start, end)
    
    # ==================== ETF 数据 ====================
    
    def get_etf_price(
        self,
        symbol: str,
        start: Optional[str] = None,
        end: Optional[str] = None
    ) -> pd.DataFrame:
        """
        获取 ETF 价格数据
        
        Example:
            df = client.get_etf_price("159920", start="2024-01-01")
        """
        df = self.ds.get_etf_daily(symbol, start, end)
        
        if not df.empty:
            df = df.set_index("trade_date")
            df.index = pd.to_datetime(df.index)
            if "symbol" in df.columns:
                df = df.drop(columns=["symbol"])
        
        return df
    
    # ==================== 便捷方法 ====================
    
    def get_universe(
        self,
        date: Optional[str] = None,
        min_amount: float = 2e7
    ) -> List[str]:
        """
        获取股票池（流动性筛选）
        
        Args:
            date: 查询日期，默认最新
            min_amount: 最小日均成交额
            
        Returns:
            股票代码列表
        """
        if date is None:
            date = self.ds.storage.get_latest_date()
        
        sql = f"""
        SELECT symbol
        FROM v_stock_daily
        WHERE trade_date = '{date}'
          AND amount >= {min_amount}
        ORDER BY amount DESC
        """
        
        result = self.ds.storage.query(sql)
        return result["symbol"].tolist() if not result.empty else []
    
    def get_all_symbols(self) -> List[str]:
        """获取所有股票代码"""
        return self.ds.get_all_symbols()
    
    def get_date_range(self) -> tuple:
        """
        获取数据日期范围
        
        Returns:
            (min_date, max_date)
        """
        stats = self.ds.get_data_stats()
        return (stats.get("min_date"), stats.get("max_date"))
    
    # ==================== 板块信息查询 ====================
    
    def get_symbol_info(self, symbol: str) -> Optional[dict]:
        """
        获取股票基本信息（包括板块）
        
        Args:
            symbol: 股票代码
            
        Returns:
            包含板块信息的字典，字段包括：
            - symbol: 股票代码
            - name: 股票名称
            - market: 市场 (SH/SZ)
            - hy_code: 行业代码
            - hy_name: 行业名称
            - gn_codes: 概念代码（多个用逗号分隔）
            - gn_names: 概念名称（多个用逗号分隔）
            - dy_code: 地域代码
            - dy_name: 地域名称
            
        Example:
            info = client.get_symbol_info("600839")
            print(f"行业: {info['hy_name']}")
            print(f"概念: {info['gn_names']}")
            print(f"地域: {info['dy_name']}")
        """
        return self.ds.get_symbol_info(symbol)
    
    def get_symbols_by_industry(self, industry_name: str) -> List[str]:
        """
        获取指定行业的所有股票代码
        
        Args:
            industry_name: 行业名称（支持模糊匹配）
            
        Example:
            symbols = client.get_symbols_by_industry("银行")
        """
        return self.ds.get_symbols_by_industry(industry_name)
    
    def get_symbols_by_concept(self, concept_name: str) -> List[str]:
        """
        获取指定概念的所有股票代码
        
        Args:
            concept_name: 概念名称（支持模糊匹配）
            
        Example:
            symbols = client.get_symbols_by_concept("新能源")
        """
        return self.ds.get_symbols_by_concept(concept_name)
    
    def get_symbols_by_region(self, region_name: str) -> List[str]:
        """
        获取指定地域的所有股票代码
        
        Args:
            region_name: 地域名称（支持模糊匹配）
            
        Example:
            symbols = client.get_symbols_by_region("浙江")
        """
        return self.ds.get_symbols_by_region(region_name)
    
    def get_all_industries(self) -> pd.DataFrame:
        """
        获取所有行业板块列表
        
        Returns:
            DataFrame with columns: [hy_code, hy_name, stock_count]
            
        Example:
            industries = client.get_all_industries()
            print(industries.head())
        """
        return self.ds.get_all_industries()
    
    def get_all_concepts(self) -> pd.DataFrame:
        """
        获取所有概念板块列表
        
        Returns:
            DataFrame with columns: [concept_name, stock_count]
            
        Example:
            concepts = client.get_all_concepts()
            print(concepts.head(20))
        """
        return self.ds.get_all_concepts()
    
    def get_all_regions(self) -> pd.DataFrame:
        """
        获取所有地域板块列表
        
        Returns:
            DataFrame with columns: [dy_code, dy_name, stock_count]
            
        Example:
            regions = client.get_all_regions()
            print(regions.head())
        """
        return self.ds.get_all_regions()
    
    # ==================== 板块排名统计 ====================
    
    def get_industry_ranking(
        self,
        days: int = 5,
        min_stocks: int = 5,
        adx_threshold: float = 25.0,
        adx_period: int = 14,
        adx_lookback_days: int = 365
    ) -> pd.DataFrame:
        """
        获取行业板块排名（按最近N日平均收益率）
        
        Args:
            days: 收益率统计天数（如5日）
            min_stocks: 最少股票数量（过滤小板块）
            adx_threshold: ADX阈值，用于筛选强趋势股
            adx_period: ADX计算周期（默认14）
            adx_lookback_days: ADX计算所需历史数据天数（默认365天，确保ADX计算准确）
            
        Returns:
            DataFrame with columns: [rank, hy_name, stock_count, avg_return,
                                    strong_trend_count, strong_stocks]
            
        Example:
            # 获取最近5日行业板块排名，使用最近1年数据计算ADX
            ranking = client.get_industry_ranking(days=5, adx_period=14)
            print(ranking.head(10))
            
            # 查看排名第一的板块的强趋势股
            top_sector = ranking.iloc[0]
            print(f"最强板块: {top_sector['hy_name']}")
            print(f"平均收益: {top_sector['avg_return']}%")
            print(f"强趋势股: {top_sector['strong_stocks']}")
        """
        return self.ds.get_industry_ranking(days, min_stocks, adx_threshold, adx_period, adx_lookback_days)
    
    def get_concept_ranking(
        self,
        days: int = 5,
        min_stocks: int = 10,
        adx_threshold: float = 25.0,
        adx_period: int = 14,
        adx_lookback_days: int = 365
    ) -> pd.DataFrame:
        """
        获取概念板块排名（按最近N日平均收益率）
        
        Args:
            days: 收益率统计天数（如5日）
            min_stocks: 最少股票数量（过滤小概念）
            adx_threshold: ADX阈值，用于筛选强趋势股
            adx_period: ADX计算周期（默认14）
            adx_lookback_days: ADX计算所需历史数据天数（默认365天，确保ADX计算准确）
            
        Returns:
            DataFrame with columns: [rank, concept_name, stock_count, avg_return,
                                    strong_trend_count, strong_stocks]
            
        Example:
            # 获取最近3日概念板块排名，使用最近1年数据计算ADX
            ranking = client.get_concept_ranking(days=3, min_stocks=20)
            print(ranking.head(20))
        """
        return self.ds.get_concept_ranking(days, min_stocks, adx_threshold, adx_period, adx_lookback_days)
    
    def get_region_ranking(
        self,
        days: int = 5,
        min_stocks: int = 5,
        adx_threshold: float = 25.0,
        adx_period: int = 14,
        adx_lookback_days: int = 365
    ) -> pd.DataFrame:
        """
        获取地域板块排名（按最近N日平均收益率）
        
        Args:
            days: 收益率统计天数（如5日）
            min_stocks: 最少股票数量（过滤小地域）
            adx_threshold: ADX阈值，用于筛选强趋势股
            adx_period: ADX计算周期（默认14）
            adx_lookback_days: ADX计算所需历史数据天数（默认365天，确保ADX计算准确）
            
        Returns:
            DataFrame with columns: [rank, dy_name, stock_count, avg_return,
                                    strong_trend_count, strong_stocks]
            
        Example:
            # 获取最近5日地域板块排名，使用最近1年数据计算ADX
            ranking = client.get_region_ranking(days=5)
            print(ranking.head(10))
        """
        return self.ds.get_region_ranking(days, min_stocks, adx_threshold, adx_period, adx_lookback_days)
    
    # ==================== SQL 查询（高级）====================
    
    def query(self, sql: str) -> pd.DataFrame:
        """
        直接执行 SQL 查询（高级用法）
        
        Example:
            sql = "SELECT * FROM v_stock_daily WHERE symbol='000001' LIMIT 10"
            df = client.query(sql)
        """
        return self.ds.storage.query(sql)


# ==================== 全局单例（可选）====================

_global_client = None

def get_client() -> QuantDataClient:
    """
    获取全局单例客户端
    
    Example:
        from quant_data.client import get_client
        
        client = get_client()
        df = client.get_price("000001")
    """
    global _global_client
    if _global_client is None:
        _global_client = QuantDataClient()
    return _global_client


def close_client():
    """关闭全局客户端"""
    global _global_client
    if _global_client is not None:
        _global_client.close()
        _global_client = None
