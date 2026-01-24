"""
数据获取防腐层 (Anti-Corruption Layer)
封装 AkShare 等数据源，外部调用不感知底层实现变更
"""
import logging
from typing import Optional, List
from datetime import datetime, timedelta
import pandas as pd

logger = logging.getLogger(__name__)


class DataFetcher:
    """
    数据获取器 - 防腐层设计
    
    特点:
    - 统一接口，隔离底层数据源变更
    - 内置重试机制和错误处理
    - 支持切换主/备数据源
    """
    
    def __init__(self, source: str = "akshare"):
        self.source = source
        self._ak = None
        self._ts = None
        
    def _get_akshare(self):
        """延迟加载 akshare"""
        if self._ak is None:
            try:
                import akshare as ak
                self._ak = ak
            except ImportError:
                logger.error("akshare 未安装，请执行: pip install akshare")
                raise
        return self._ak
    
    # ==================== 股票数据 ====================
    
    def get_stock_list(self) -> pd.DataFrame:
        """
        获取 A 股股票列表
        
        Returns:
            DataFrame with columns: [symbol, name, market]
        """
        ak = self._get_akshare()
        try:
            # 获取 A 股列表
            df = ak.stock_info_a_code_name()
            df.columns = ["symbol", "name"]
            df["symbol"] = df["symbol"].astype(str).str.zfill(6)
            
            # 判断市场
            def _market(s):
                if s.startswith(("00", "30")):
                    return "SZ"
                elif s.startswith(("60", "68")):
                    return "SH"
                return "OTHER"
            
            df["market"] = df["symbol"].apply(_market)
            return df
            
        except Exception as e:
            logger.error(f"获取股票列表失败: {e}")
            raise
    
    def get_stock_daily(
        self,
        symbol: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        adjust: str = ""
    ) -> pd.DataFrame:
        """
        获取单只股票日线数据
        
        Args:
            symbol: 股票代码 (6位数字)
            start_date: 开始日期 YYYYMMDD
            end_date: 结束日期 YYYYMMDD
            adjust: 复权类型 "" 不复权, "qfq" 前复权, "hfq" 后复权
            
        Returns:
            DataFrame with columns: [trade_date, symbol, open, high, low, close, volume, amount]
        """
        ak = self._get_akshare()
        
        # 默认日期范围
        if end_date is None:
            end_date = datetime.now().strftime("%Y%m%d")
        if start_date is None:
            start_date = (datetime.now() - timedelta(days=365*3)).strftime("%Y%m%d")
        
        try:
            df = ak.stock_zh_a_hist(
                symbol=symbol,
                period="daily",
                start_date=start_date,
                end_date=end_date,
                adjust=adjust
            )
            
            if df.empty:
                return pd.DataFrame()
            
            # 标准化列名
            col_map = {
                "日期": "trade_date",
                "开盘": "open",
                "最高": "high",
                "最低": "low",
                "收盘": "close",
                "成交量": "volume",
                "成交额": "amount",
            }
            df = df.rename(columns=col_map)
            df["symbol"] = symbol
            
            # 仅保留标准列
            cols = ["trade_date", "symbol", "open", "high", "low", "close", "volume", "amount"]
            df = df[[c for c in cols if c in df.columns]]
            
            # 日期转换
            df["trade_date"] = pd.to_datetime(df["trade_date"])
            
            return df
            
        except Exception as e:
            logger.warning(f"获取 {symbol} 日线数据失败: {e}")
            return pd.DataFrame()
    
    def get_stock_daily_all(self, trade_date: str) -> pd.DataFrame:
        """
        获取指定日期全市场日线数据
        
        Args:
            trade_date: 交易日期 YYYYMMDD
            
        Returns:
            DataFrame with columns: [trade_date, symbol, open, high, low, close, volume, amount]
        """
        ak = self._get_akshare()
        
        try:
            df = ak.stock_zh_a_spot_em()
            
            if df.empty:
                return pd.DataFrame()
            
            # 标准化列名
            col_map = {
                "代码": "symbol",
                "名称": "name",
                "最新价": "close",
                "今开": "open",
                "最高": "high",
                "最低": "low",
                "成交量": "volume",
                "成交额": "amount",
            }
            df = df.rename(columns=col_map)
            df["trade_date"] = pd.to_datetime(trade_date)
            df["symbol"] = df["symbol"].astype(str).str.zfill(6)
            
            cols = ["trade_date", "symbol", "open", "high", "low", "close", "volume", "amount"]
            df = df[[c for c in cols if c in df.columns]]
            
            return df
            
        except Exception as e:
            logger.error(f"获取 {trade_date} 全市场数据失败: {e}")
            return pd.DataFrame()
    
    # ==================== ETF 数据 ====================
    
    def get_etf_daily(
        self,
        symbol: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> pd.DataFrame:
        """
        获取 ETF 日线数据（使用东财接口，覆盖范围更广）
        
        Args:
            symbol: ETF 代码（6位数字）
            start_date: 开始日期 YYYYMMDD
            end_date: 结束日期 YYYYMMDD
            
        Returns:
            DataFrame with columns: [trade_date, symbol, open, high, low, close, volume, amount]
        """
        ak = self._get_akshare()
        
        if end_date is None:
            end_date = datetime.now().strftime("%Y%m%d")
        if start_date is None:
            start_date = (datetime.now() - timedelta(days=365*3)).strftime("%Y%m%d")
        
        try:
            # 使用东财 ETF 接口
            df = ak.fund_etf_hist_em(
                symbol=symbol,
                period="daily",
                start_date=start_date,
                end_date=end_date,
                adjust="qfq"
            )
            
            if df.empty:
                return pd.DataFrame()
            
            # 标准化列名
            col_map = {
                "日期": "trade_date",
                "开盘": "open",
                "最高": "high",
                "最低": "low",
                "收盘": "close",
                "成交量": "volume",
                "成交额": "amount",
            }
            df = df.rename(columns=col_map)
            df["symbol"] = symbol
            
            cols = ["trade_date", "symbol", "open", "high", "low", "close", "volume", "amount"]
            df = df[[c for c in cols if c in df.columns]]
            df["trade_date"] = pd.to_datetime(df["trade_date"])
            
            return df
            
        except Exception as e:
            logger.warning(f"获取 ETF {symbol} 数据失败: {e}")
            return pd.DataFrame()
    
    # ==================== 指数数据 ====================
    
    def get_index_daily(
        self,
        symbol: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> pd.DataFrame:
        """
        获取指数日线数据
        
        Args:
            symbol: 指数代码 (如 "000300" 沪深300)
        """
        ak = self._get_akshare()
        
        if end_date is None:
            end_date = datetime.now().strftime("%Y%m%d")
        if start_date is None:
            start_date = (datetime.now() - timedelta(days=365*3)).strftime("%Y%m%d")
        
        try:
            df = ak.index_zh_a_hist(
                symbol=symbol,
                period="daily",
                start_date=start_date,
                end_date=end_date
            )
            
            if df.empty:
                return pd.DataFrame()
            
            col_map = {
                "日期": "trade_date",
                "开盘": "open",
                "最高": "high",
                "最低": "low",
                "收盘": "close",
                "成交量": "volume",
                "成交额": "amount",
            }
            df = df.rename(columns=col_map)
            df["symbol"] = symbol
            
            cols = ["trade_date", "symbol", "open", "high", "low", "close", "volume", "amount"]
            df = df[[c for c in cols if c in df.columns]]
            df["trade_date"] = pd.to_datetime(df["trade_date"])
            
            return df
            
        except Exception as e:
            logger.warning(f"获取指数 {symbol} 数据失败: {e}")
            return pd.DataFrame()
    
    # ==================== 复权因子 ====================
    
    def get_adjust_factor(self, symbol: str) -> pd.DataFrame:
        """
        获取股票复权因子
        
        Args:
            symbol: 股票代码
            
        Returns:
            DataFrame with columns: [trade_date, symbol, adj_factor]
        """
        ak = self._get_akshare()
        
        try:
            df = ak.stock_zh_a_daily(symbol=symbol, adjust="hfq-factor")
            
            if df.empty or "hfq_factor" not in df.columns:
                return pd.DataFrame()
            
            df = df.reset_index()
            df = df.rename(columns={"date": "trade_date", "hfq_factor": "adj_factor"})
            df["symbol"] = symbol
            df["trade_date"] = pd.to_datetime(df["trade_date"])
            
            return df[["trade_date", "symbol", "adj_factor"]]
            
        except Exception as e:
            logger.warning(f"获取 {symbol} 复权因子失败: {e}")
            return pd.DataFrame()
    
    # ==================== 交易日历 ====================
    
    def get_trade_calendar(self, start_date: str, end_date: str) -> List[str]:
        """
        获取交易日历
        
        Returns:
            List of trade dates in YYYYMMDD format
        """
        ak = self._get_akshare()
        
        try:
            df = ak.tool_trade_date_hist_sina()
            df["trade_date"] = pd.to_datetime(df["trade_date"])
            
            start = pd.to_datetime(start_date)
            end = pd.to_datetime(end_date)
            
            mask = (df["trade_date"] >= start) & (df["trade_date"] <= end)
            dates = df.loc[mask, "trade_date"].dt.strftime("%Y%m%d").tolist()
            
            return dates
            
        except Exception as e:
            logger.error(f"获取交易日历失败: {e}")
            return []
    
    def is_trade_day(self, date: str) -> bool:
        """判断是否为交易日"""
        calendar = self.get_trade_calendar(date, date)
        return len(calendar) > 0
    
    # ==================== 板块数据（VVTR API）====================
    
    def get_stock_basic_info_vvtr(self, symbols: List[str] = None) -> pd.DataFrame:
        """
        通过 VVTR API 获取股票基础信息（包括板块信息）
        
        Args:
            symbols: 股票代码列表，None 表示获取全部
            
        Returns:
            DataFrame with columns: [symbol, name, exchange, bk, hy, gn, dy, 
                                    roe, tshares, fshares, fmcap, tmcap, ldate]
        """
        import http.client
        import json
        import urllib.parse
        
        api_key = "86375148-6d6e-49d7-ba2d-f5cd2942ec77"
        
        try:
            # 如果没有指定股票代码，使用 * 获取全部
            if symbols is None or len(symbols) == 0:
                symbols_param = "*"
                logger.info("获取全部股票基础信息...")
            else:
                symbols_param = ",".join(symbols)
                logger.info(f"获取 {len(symbols)} 只股票基础信息...")
            
            # 构建请求
            params = {
                "symbols": symbols_param,
                "apiKey": api_key
            }
            
            conn = http.client.HTTPSConnection("rest.vvtr.com")
            path = f"/v1/stock/a/basic?{urllib.parse.urlencode(params)}"
            
            conn.request("GET", path)
            res = conn.getresponse()
            data = res.read()
            
            if res.status != 200:
                logger.error(f"VVTR API 请求失败: {res.status}")
                return pd.DataFrame()
            
            # 解析 JSON
            json_data = json.loads(data.decode("utf-8"))
            
            if json_data.get("code") != 200:
                logger.error(f"VVTR API 返回错误: {json_data.get('msg')}")
                return pd.DataFrame()
            
            records = json_data.get("data", [])
            if not records:
                logger.warning("VVTR API 返回空数据")
                return pd.DataFrame()
            
            # 转换为 DataFrame
            df = pd.DataFrame(records)
            
            # 确保股票代码为6位
            df['symbol'] = df['symbol'].astype(str).str.zfill(6)
            
            logger.info(f"获取到 {len(df)} 只股票的基础信息")
            return df
            
        except Exception as e:
            logger.error(f"获取股票基础信息失败: {e}")
            import traceback
            traceback.print_exc()
            return pd.DataFrame()
    
    def get_all_symbol_info(self) -> pd.DataFrame:
        """
        获取所有股票的基本信息（包括板块信息）
        使用 VVTR API 一次性获取所有数据
        
        Returns:
            DataFrame with columns: [symbol, name, market, hy, gn, dy, 
                                    exchange, bk, roe, tshares, fshares, 
                                    fmcap, tmcap, ldate]
        """
        logger.info("开始从 VVTR API 获取股票基本信息...")
        
        # 使用 VVTR API 获取全部股票信息
        df = self.get_stock_basic_info_vvtr(symbols=None)
        
        if df.empty:
            logger.warning("未获取到任何股票信息")
            return pd.DataFrame()
        
        # 标准化字段名
        # VVTR 返回的字段：symbol, name, exchange, bk, hy, gn, dy, roe, tshares, fshares, fmcap, tmcap, ldate
        # 我们需要添加 market 字段以保持兼容
        
        # 根据 exchange 字段生成 market
        def exchange_to_market(exchange):
            """将 exchange 转换为 market (SH/SZ/BJ)"""
            if exchange == '1':
                return 'SZ'  # 深圳
            elif exchange == '2':
                return 'SH'  # 上海
            elif exchange == '3':
                return 'BJ'  # 北京
            return 'OTHER'
        
        if 'exchange' in df.columns:
            df['market'] = df['exchange'].apply(exchange_to_market)
        else:
            # 如果没有 exchange 字段，从股票代码判断
            def symbol_to_market(symbol):
                if symbol.startswith(('00', '30')):
                    return 'SZ'
                elif symbol.startswith(('60', '68')):
                    return 'SH'
                elif symbol.startswith('8') or symbol.startswith('4'):
                    return 'BJ'
                return 'OTHER'
            df['market'] = df['symbol'].apply(symbol_to_market)
        
        # 为了兼容性，保留 hy_name, gn_names, dy_name 字段
        if 'hy' in df.columns:
            df['hy_name'] = df['hy']
        if 'gn' in df.columns:
            df['gn_names'] = df['gn']
        if 'dy' in df.columns:
            df['dy_name'] = df['dy']
        
        logger.info(f"股票基本信息获取完成: {len(df)} 只股票")
        return df