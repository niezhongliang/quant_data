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
    
    # ==================== 板块信息查询 ====================
    
    def get_symbol_info(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        获取股票基本信息（包括板块）
        
        Args:
            symbol: 股票代码
            
        Returns:
            包含板块信息的字典
        """
        sql = f"""
        SELECT *
        FROM v_symbol_info
        WHERE symbol = '{symbol}'
        """
        
        df = self.storage.query(sql)
        if df.empty:
            return None
        
        row = df.iloc[0]
        return {
            "symbol": row["symbol"],
            "name": row.get("name"),
            "market": row.get("market"),
            "hy_code": row.get("hy_code"),
            "hy_name": row.get("hy_name"),
            "gn_codes": row.get("gn_codes"),
            "gn_names": row.get("gn_names"),
            "dy_code": row.get("dy_code"),
            "dy_name": row.get("dy_name"),
        }
    
    def get_symbols_by_industry(self, industry_name: str) -> List[str]:
        """
        获取指定行业的所有股票代码
        
        Args:
            industry_name: 行业名称（如"银行"）
        """
        # 兼容 hy 和 hy_name 字段
        sql = f"""
        SELECT symbol
        FROM v_symbol_info
        WHERE (hy LIKE '%{industry_name}%' OR hy_name LIKE '%{industry_name}%')
        ORDER BY symbol
        """
        
        result = self.storage.query(sql)
        return result["symbol"].tolist() if not result.empty else []
    
    def get_symbols_by_concept(self, concept_name: str) -> List[str]:
        """
        获取指定概念的所有股票代码
        
        Args:
            concept_name: 概念名称（如"新能源"）
        """
        # 兼容 gn 和 gn_names 字段
        sql = f"""
        SELECT symbol
        FROM v_symbol_info
        WHERE (gn LIKE '%{concept_name}%' OR gn_names LIKE '%{concept_name}%')
        ORDER BY symbol
        """
        
        result = self.storage.query(sql)
        return result["symbol"].tolist() if not result.empty else []
    
    def get_symbols_by_region(self, region_name: str) -> List[str]:
        """
        获取指定地域的所有股票代码
        
        Args:
            region_name: 地域名称（如"浙江"）
        """
        # 兼容 dy 和 dy_name 字段
        sql = f"""
        SELECT symbol
        FROM v_symbol_info
        WHERE (dy LIKE '%{region_name}%' OR dy_name LIKE '%{region_name}%')
        ORDER BY symbol
        """
        
        result = self.storage.query(sql)
        return result["symbol"].tolist() if not result.empty else []
    
    def get_all_industries(self) -> pd.DataFrame:
        """
        获取所有行业板块列表
        
        Returns:
            DataFrame with columns: [hy_name, stock_count]
        """
        # 使用 COALESCE 兼容 hy 和 hy_name 字段
        sql = """
        SELECT 
            COALESCE(hy, hy_name) as hy_name,
            COUNT(*) as stock_count
        FROM v_symbol_info
        WHERE COALESCE(hy, hy_name) IS NOT NULL 
          AND COALESCE(hy, hy_name) != ''
        GROUP BY COALESCE(hy, hy_name)
        ORDER BY stock_count DESC
        """
        
        return self.storage.query(sql)
    
    def get_all_concepts(self) -> pd.DataFrame:
        """
        获取所有概念板块列表（需要解析逗号分隔的概念）
        
        Returns:
            DataFrame with columns: [concept_name, stock_count]
        """
        # 兼容 gn 和 gn_names 字段
        sql = """
        SELECT COALESCE(gn, gn_names) as concepts
        FROM v_symbol_info
        WHERE COALESCE(gn, gn_names) IS NOT NULL
          AND COALESCE(gn, gn_names) != ''
        """
        
        df = self.storage.query(sql)
        if df.empty:
            return pd.DataFrame(columns=["concept_name", "stock_count"])
        
        # 解析逗号分隔的概念
        all_concepts = []
        for concepts_str in df["concepts"]:
            if pd.notna(concepts_str) and str(concepts_str) not in ['None', '']:
                all_concepts.extend(str(concepts_str).split(','))
        
        # 统计每个概念的股票数
        from collections import Counter
        concept_counts = Counter(all_concepts)
        
        result = pd.DataFrame([
            {"concept_name": name.strip(), "stock_count": count}
            for name, count in concept_counts.most_common()
            if name.strip()  # 过滤空字符串
        ])
        
        return result
    
    def get_all_regions(self) -> pd.DataFrame:
        """
        获取所有地域板块列表
        
        Returns:
            DataFrame with columns: [dy_name, stock_count]
        """
        # 使用 COALESCE 兼容 dy 和 dy_name 字段
        sql = """
        SELECT 
            COALESCE(dy, dy_name) as dy_name,
            COUNT(*) as stock_count
        FROM v_symbol_info
        WHERE COALESCE(dy, dy_name) IS NOT NULL
          AND COALESCE(dy, dy_name) != ''
        GROUP BY COALESCE(dy, dy_name)
        ORDER BY stock_count DESC
        """
        
        return self.storage.query(sql)
    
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
        获取行业板块排名（按平均收益率）
        
        Args:
            days: 收益率统计天数（如5日）
            min_stocks: 最少股票数量（过滤小板块）
            adx_threshold: ADX阈值，用于筛选强趋势股
            adx_period: ADX计算周期（默认14）
            adx_lookback_days: ADX计算所需历史数据天数（默认365天）
            
        Returns:
            DataFrame with columns: [hy_name, stock_count, avg_return, 
                                    strong_trend_count, strong_stocks]
        """
        return self._get_sector_ranking(
            sector_field='hy',
            days=days,
            min_stocks=min_stocks,
            adx_threshold=adx_threshold,
            adx_period=adx_period,
            adx_lookback_days=adx_lookback_days
        )
    
    def get_concept_ranking(
        self,
        days: int = 5,
        min_stocks: int = 10,
        adx_threshold: float = 25.0,
        adx_period: int = 14,
        adx_lookback_days: int = 365
    ) -> pd.DataFrame:
        """
        获取概念板块排名（按平均收益率）
        
        Args:
            days: 收益率统计天数（如5日）
            min_stocks: 最少股票数量（过滤小概念）
            adx_threshold: ADX阈值，用于筛选强趋势股
            adx_period: ADX计算周期（默认14）
            adx_lookback_days: ADX计算所需历史数据天数（默认365天）
            
        Returns:
            DataFrame with columns: [concept_name, stock_count, avg_return,
                                    strong_trend_count, strong_stocks]
        """
        # 概念板块需要特殊处理（一只股票可能属于多个概念）
        from datetime import datetime, timedelta
        
        latest_date = self.storage.get_latest_date()
        if not latest_date:
            return pd.DataFrame()
        
        start_date = (datetime.strptime(latest_date, '%Y-%m-%d') - timedelta(days=days)).strftime('%Y-%m-%d')
        
        # 获取所有概念
        concepts_df = self.get_all_concepts()
        if concepts_df.empty:
            return pd.DataFrame()
        
        results = []
        for _, row in concepts_df.iterrows():
            concept_name = row['concept_name']
            
            # 获取该概念的股票
            symbols = self.get_symbols_by_concept(concept_name)
            if len(symbols) < min_stocks:
                continue
            
            # 计算板块收益
            sector_data = self._calculate_sector_performance(
                symbols, start_date, latest_date, adx_threshold, adx_period, adx_lookback_days
            )
            
            if sector_data:
                results.append({
                    'concept_name': concept_name,
                    'stock_count': len(symbols),
                    'avg_return': sector_data['avg_return'],
                    'strong_trend_count': sector_data['strong_trend_count'],
                    'strong_stocks': sector_data['strong_stocks']
                })
        
        if not results:
            return pd.DataFrame()
        
        df = pd.DataFrame(results)
        df = df.sort_values('avg_return', ascending=False)
        df['rank'] = range(1, len(df) + 1)
        
        return df
    
    def get_region_ranking(
        self,
        days: int = 5,
        min_stocks: int = 5,
        adx_threshold: float = 25.0,
        adx_period: int = 14,
        adx_lookback_days: int = 365
    ) -> pd.DataFrame:
        """
        获取地域板块排名（按平均收益率）
        
        Args:
            days: 收益率统计天数（如5日）
            min_stocks: 最少股票数量（过滤小地域）
            adx_threshold: ADX阈值，用于筛选强趋势股
            adx_period: ADX计算周期（默认14）
            adx_lookback_days: ADX计算所需历史数据天数（默认365天）
            
        Returns:
            DataFrame with columns: [dy_name, stock_count, avg_return,
                                    strong_trend_count, strong_stocks]
        """
        return self._get_sector_ranking(
            sector_field='dy',
            days=days,
            min_stocks=min_stocks,
            adx_threshold=adx_threshold,
            adx_period=adx_period,
            adx_lookback_days=adx_lookback_days
        )
    
    def _get_sector_ranking(
        self,
        sector_field: str,
        days: int,
        min_stocks: int,
        adx_threshold: float,
        adx_period: int = 14,
        adx_lookback_days: int = 365
    ) -> pd.DataFrame:
        """
        通用板块排名方法
        
        Args:
            sector_field: 板块字段名 ('hy', 'dy')
            days: 收益率统计天数
            min_stocks: 最少股票数量
            adx_threshold: ADX阈值
            adx_period: ADX计算周期
            adx_lookback_days: ADX计算所需历史数据天数
        """
        from datetime import datetime, timedelta
        
        latest_date = self.storage.get_latest_date()
        if not latest_date:
            return pd.DataFrame()
        
        start_date = (datetime.strptime(latest_date, '%Y-%m-%d') - timedelta(days=days)).strftime('%Y-%m-%d')
        
        # 获取所有板块
        if sector_field == 'hy':
            sectors_df = self.get_all_industries()
            sector_name_col = 'hy_name'
        elif sector_field == 'dy':
            sectors_df = self.get_all_regions()
            sector_name_col = 'dy_name'
        else:
            return pd.DataFrame()
        
        if sectors_df.empty:
            return pd.DataFrame()
        
        results = []
        for _, row in sectors_df.iterrows():
            sector_name = row[sector_name_col]
            
            # 获取板块的股票列表
            if sector_field == 'hy':
                symbols = self.get_symbols_by_industry(sector_name)
            else:
                symbols = self.get_symbols_by_region(sector_name)
            
            if len(symbols) < min_stocks:
                continue
            
            # 计算板块收益和强趋势股
            sector_data = self._calculate_sector_performance(
                symbols, start_date, latest_date, adx_threshold, adx_period, adx_lookback_days
            )
            
            if sector_data:
                results.append({
                    sector_name_col: sector_name,
                    'stock_count': len(symbols),
                    'avg_return': sector_data['avg_return'],
                    'strong_trend_count': sector_data['strong_trend_count'],
                    'strong_stocks': sector_data['strong_stocks']
                })
        
        if not results:
            return pd.DataFrame()
        
        df = pd.DataFrame(results)
        df = df.sort_values('avg_return', ascending=False)
        df['rank'] = range(1, len(df) + 1)
        
        # 调整列顺序
        cols = ['rank', sector_name_col, 'stock_count', 'avg_return', 'strong_trend_count', 'strong_stocks']
        df = df[cols]
        
        return df
    
    def _calculate_sector_performance(
        self,
        symbols: List[str],
        start_date: str,
        end_date: str,
        adx_threshold: float,
        adx_period: int = 14,
        adx_lookback_days: int = 365
    ) -> Optional[Dict[str, Any]]:
        """
        计算板块表现和强趋势股
        
        Args:
            symbols: 股票代码列表
            start_date: 收益率计算开始日期
            end_date: 收益率计算结束日期
            adx_threshold: ADX阈值
            adx_period: ADX计算周期（默认14）
            adx_lookback_days: ADX计算所需历史数据天数（默认365天）
            
        Returns:
            包含板块表现数据的字典
        """
        from core.indicators import calculate_adx
        from datetime import datetime, timedelta
        
        # 计算ADX所需的历史数据起始日期
        adx_start_date = (datetime.strptime(end_date, '%Y-%m-%d') - timedelta(days=adx_lookback_days)).strftime('%Y-%m-%d')
        
        returns = []
        strong_stocks = []
        
        for symbol in symbols[:100]:  # 限制数量，避免太慢
            # 获取收益率计算数据（短期）
            df_return = self.get_stock_daily(symbol, start_date, end_date, limit=100)
            
            if df_return.empty or len(df_return) < 2:
                continue
            
            # 计算收益率
            first_close = df_return.iloc[0]['close']
            last_close = df_return.iloc[-1]['close']
            
            if first_close <= 0:
                continue
                
            ret = (last_close / first_close - 1) * 100
            returns.append(ret)
            
            # 获取ADX计算数据（长期）
            df_adx = self.get_stock_daily(symbol, adx_start_date, end_date, limit=adx_lookback_days + 50)
            
            # 计算ADX（需要足够的历史数据）
            min_required = adx_period * 2 + 10  # ADX需要的最小数据量
            if len(df_adx) >= min_required:
                try:
                    adx, plus_di, minus_di = calculate_adx(df_adx, period=adx_period)
                    latest_adx = adx.iloc[-1] if not adx.empty else 0
                    
                    # 判断是否强趋势
                    if latest_adx >= adx_threshold:
                        strong_stocks.append({
                            'symbol': symbol,
                            'return': round(ret, 2),
                            'adx': round(latest_adx, 2)
                        })
                except Exception:
                    pass
        
        if not returns:
            return None
        
        # 按ADX降序排序
        strong_stocks.sort(key=lambda x: x['adx'], reverse=True)
        
        return {
            'avg_return': round(sum(returns) / len(returns), 2),
            'strong_trend_count': len(strong_stocks),
            'strong_stocks': strong_stocks[:10]  # 只保留前10只
        }
    
    # ==================== 辅助方法 ====================
    
    @staticmethod
    def _format_date(date_str: str) -> str:
        """格式化日期为 YYYY-MM-DD"""
        date_str = str(date_str).replace("/", "-").strip()
        
        # 如果是 YYYYMMDD 格式
        if len(date_str) == 8 and date_str.isdigit():
            return f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}"
        
        return date_str[:10]
