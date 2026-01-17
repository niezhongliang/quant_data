"""
数据清洗模块
负责数据标准化、缺失值处理、异常值处理
"""
import logging
import re
from typing import Optional, List
import pandas as pd

logger = logging.getLogger(__name__)


class DataCleaner:
    """
    数据清洗器
    
    功能:
    - 股票代码标准化
    - 列名统一
    - 缺失值/异常值处理
    - 前复权计算
    """
    
    @staticmethod
    def normalize_symbol(raw_symbol: str) -> Optional[str]:
        """
        标准化股票代码，提取6位数字
        
        Examples:
            "000001.SZ" -> "000001"
            "SH600000" -> "600000"
            "1" -> "000001"
        """
        if raw_symbol is None:
            return None
        
        s = str(raw_symbol).strip()
        
        # 移除交易所后缀
        if "." in s:
            s = s.split(".")[0]
        
        # 提取数字
        digits = re.sub(r"\D", "", s)
        if not digits:
            return None
        
        # 取后6位并补零
        if len(digits) >= 6:
            digits = digits[-6:]
        
        return digits.zfill(6)
    
    @staticmethod
    def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
        """
        标准化列名 (去空格、小写化)
        """
        df = df.copy()
        df.columns = [c.strip().lower() for c in df.columns]
        return df
    
    def clean_ohlcv(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        清洗 OHLCV 数据
        
        处理:
        1. 列名标准化
        2. 数值类型转换
        3. 缺失值填充
        4. 异常值过滤
        """
        if df.empty:
            return df
        
        df = self.normalize_columns(df)
        
        # 标准化股票代码
        if "symbol" in df.columns:
            df["symbol"] = df["symbol"].apply(self.normalize_symbol)
            df = df.dropna(subset=["symbol"])
        
        # 数值列转换
        numeric_cols = ["open", "high", "low", "close", "volume", "amount"]
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")
        
        # 缺失值处理
        if "volume" in df.columns:
            df["volume"] = df["volume"].fillna(0)
        if "amount" in df.columns:
            df["amount"] = df["amount"].fillna(0)
        
        # 补全 high/low (如果缺失)
        if "high" not in df.columns and "close" in df.columns:
            df["high"] = df["close"]
        if "low" not in df.columns and "close" in df.columns:
            df["low"] = df["close"]
        
        # 异常值过滤: 价格为0或负数
        price_cols = ["open", "high", "low", "close"]
        for col in price_cols:
            if col in df.columns:
                df = df[df[col] > 0]
        
        return df
    
    def apply_forward_adjust(
        self,
        df: pd.DataFrame,
        factor_df: pd.DataFrame
    ) -> pd.DataFrame:
        """
        应用前复权 (QFQ)
        
        Args:
            df: OHLCV 数据，需包含 trade_date 列
            factor_df: 复权因子数据，需包含 trade_date, adj_factor 列
            
        Returns:
            前复权后的 DataFrame
        """
        if df.empty:
            return df
        
        if factor_df.empty or "adj_factor" not in factor_df.columns:
            logger.warning("无复权因子数据，返回原始数据")
            return df
        
        df = df.copy()
        factor_df = factor_df.copy()
        
        # 确保日期列为 datetime
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        factor_df["trade_date"] = pd.to_datetime(factor_df["trade_date"])
        
        # 合并复权因子
        factor_df = factor_df[["trade_date", "adj_factor"]].drop_duplicates("trade_date")
        df = df.merge(factor_df, on="trade_date", how="left")
        
        # 向前填充缺失的复权因子
        df["adj_factor"] = df["adj_factor"].ffill()
        
        # 如果还有缺失，使用第一个有效值填充
        if df["adj_factor"].isna().any():
            first_valid = factor_df["adj_factor"].iloc[0] if not factor_df.empty else 1.0
            df["adj_factor"] = df["adj_factor"].fillna(first_valid)
        
        # 计算前复权价格
        latest_factor = df["adj_factor"].iloc[-1]
        if pd.isna(latest_factor) or latest_factor == 0:
            latest_factor = 1.0
        
        scale = df["adj_factor"] / latest_factor
        
        for col in ["open", "high", "low", "close"]:
            if col in df.columns:
                df[col] = df[col] * scale
        
        # 移除复权因子列
        df = df.drop(columns=["adj_factor"])
        
        return df
    
    def validate_ohlcv(self, df: pd.DataFrame) -> List[str]:
        """
        验证 OHLCV 数据质量，返回问题列表
        """
        issues = []
        
        if df.empty:
            issues.append("DataFrame 为空")
            return issues
        
        # 检查必要列
        required = ["trade_date", "open", "high", "low", "close"]
        missing = [c for c in required if c not in df.columns]
        if missing:
            issues.append(f"缺少必要列: {missing}")
        
        # 检查价格逻辑
        if all(c in df.columns for c in ["high", "low", "open", "close"]):
            invalid_hl = df[df["high"] < df["low"]]
            if not invalid_hl.empty:
                issues.append(f"存在 high < low 的记录: {len(invalid_hl)} 条")
            
            invalid_oh = df[(df["open"] > df["high"]) | (df["open"] < df["low"])]
            if not invalid_oh.empty:
                issues.append(f"存在 open 超出 high/low 范围: {len(invalid_oh)} 条")
        
        # 检查日期重复
        if "trade_date" in df.columns:
            dups = df["trade_date"].duplicated()
            if dups.any():
                issues.append(f"存在重复日期: {dups.sum()} 条")
        
        return issues
