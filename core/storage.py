"""
存储管理模块
负责 Parquet 落地 和 DuckDB 服务层管理
"""
import logging
from pathlib import Path
from typing import Optional, List, Union
import pandas as pd

logger = logging.getLogger(__name__)


class StorageManager:
    """
    存储管理器
    
    职责:
    - Parquet 文件读写 (冷存储)
    - DuckDB 视图管理 (热存储/服务层)
    """
    
    def __init__(
        self,
        warehouse_dir: Union[str, Path],
        duckdb_path: Union[str, Path]
    ):
        self.warehouse_dir = Path(warehouse_dir)
        self.duckdb_path = Path(duckdb_path)
        self._conn = None
        
        # 确保目录存在
        self.warehouse_dir.mkdir(parents=True, exist_ok=True)
        self.duckdb_path.parent.mkdir(parents=True, exist_ok=True)
    
    # ==================== DuckDB 连接管理 ====================
    
    def _get_conn(self):
        """获取 DuckDB 连接 (延迟加载)"""
        if self._conn is None:
            try:
                import duckdb
                self._conn = duckdb.connect(str(self.duckdb_path))
                logger.info(f"DuckDB 连接已建立: {self.duckdb_path}")
            except ImportError:
                logger.error("duckdb 未安装，请执行: pip install duckdb")
                raise
        return self._conn
    
    def close(self):
        """关闭 DuckDB 连接"""
        if self._conn is not None:
            self._conn.close()
            self._conn = None
    
    # ==================== Parquet 操作 ====================
    
    def save_parquet(
        self,
        df: pd.DataFrame,
        table_name: str,
        partition_by: Optional[str] = None,
        mode: str = "append"
    ) -> Path:
        """
        保存 DataFrame 为 Parquet 文件
        
        Args:
            df: 要保存的数据
            table_name: 表名 (如 "stock_daily")
            partition_by: 分区列 (如 "year" 则按年分区)
            mode: "append" 追加, "overwrite" 覆盖
            
        Returns:
            保存的文件路径
        """
        if df.empty:
            logger.warning(f"DataFrame 为空，跳过保存: {table_name}")
            return None
        
        table_dir = self.warehouse_dir / table_name
        table_dir.mkdir(parents=True, exist_ok=True)
        
        if partition_by and partition_by in df.columns:
            # 分区写入
            for partition_value, group_df in df.groupby(partition_by):
                partition_path = table_dir / f"{partition_by}={partition_value}"
                partition_path.mkdir(parents=True, exist_ok=True)
                file_path = partition_path / "data.parquet"
                
                if mode == "append" and file_path.exists():
                    existing = pd.read_parquet(file_path)
                    group_df = pd.concat([existing, group_df]).drop_duplicates()
                
                group_df.to_parquet(file_path, index=False, engine="pyarrow")
                logger.debug(f"已保存分区: {file_path}")
        else:
            # 单文件写入
            file_path = table_dir / "data.parquet"
            
            if mode == "append" and file_path.exists():
                existing = pd.read_parquet(file_path)
                df = pd.concat([existing, df]).drop_duplicates()
            
            df.to_parquet(file_path, index=False, engine="pyarrow")
            logger.info(f"已保存: {file_path} ({len(df)} 行)")
        
        return table_dir
    
    def read_parquet(
        self,
        table_name: str,
        columns: Optional[List[str]] = None,
        filters: Optional[List] = None
    ) -> pd.DataFrame:
        """
        读取 Parquet 表
        
        Args:
            table_name: 表名
            columns: 要读取的列
            filters: PyArrow 过滤条件
        """
        table_dir = self.warehouse_dir / table_name
        
        if not table_dir.exists():
            logger.warning(f"表不存在: {table_name}")
            return pd.DataFrame()
        
        # 支持分区和非分区读取
        parquet_files = list(table_dir.rglob("*.parquet"))
        if not parquet_files:
            return pd.DataFrame()
        
        try:
            df = pd.read_parquet(
                table_dir,
                columns=columns,
                filters=filters,
                engine="pyarrow"
            )
            return df
        except Exception as e:
            logger.error(f"读取 {table_name} 失败: {e}")
            return pd.DataFrame()
    
    # ==================== DuckDB 视图操作 ====================
    
    def create_view(self, view_name: str, table_name: str) -> None:
        """
        创建 DuckDB 视图，映射到 Parquet 文件
        
        这是关键: DuckDB 可以直接查询 Parquet 文件，无需加载到内存
        """
        conn = self._get_conn()
        table_dir = self.warehouse_dir / table_name
        
        if not table_dir.exists():
            logger.warning(f"表目录不存在: {table_dir}")
            return
        
        # 使用 glob 模式匹配所有 parquet 文件
        parquet_pattern = str(table_dir / "**/*.parquet")
        
        sql = f"""
        CREATE OR REPLACE VIEW {view_name} AS 
        SELECT * FROM read_parquet('{parquet_pattern}', union_by_name=true)
        """
        
        try:
            conn.execute(sql)
            logger.info(f"已创建视图: {view_name} -> {parquet_pattern}")
        except Exception as e:
            logger.error(f"创建视图失败: {e}")
    
    def create_all_views(self) -> None:
        """
        为 warehouse 中的所有表创建 DuckDB 视图
        """
        for table_dir in self.warehouse_dir.iterdir():
            if table_dir.is_dir():
                table_name = table_dir.name
                view_name = f"v_{table_name}"
                self.create_view(view_name, table_name)
    
    def query(self, sql: str) -> pd.DataFrame:
        """
        执行 SQL 查询并返回 DataFrame
        
        这是 Streamlit 前端的核心查询接口
        """
        conn = self._get_conn()
        try:
            return conn.execute(sql).fetchdf()
        except Exception as e:
            logger.error(f"查询失败: {e}")
            return pd.DataFrame()
    
    def execute(self, sql: str) -> None:
        """执行 SQL 语句 (无返回值)"""
        conn = self._get_conn()
        try:
            conn.execute(sql)
        except Exception as e:
            logger.error(f"执行失败: {e}")
    
    # ==================== 便捷查询方法 ====================
    
    def get_latest_date(self, view_name: str = "v_stock_daily") -> Optional[str]:
        """获取数据的最新日期"""
        sql = f"SELECT MAX(trade_date) as max_date FROM {view_name}"
        result = self.query(sql)
        if result.empty or result["max_date"].iloc[0] is None:
            return None
        return str(result["max_date"].iloc[0])[:10]
    
    def get_symbol_data(
        self,
        symbol: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        view_name: str = "v_stock_daily"
    ) -> pd.DataFrame:
        """
        获取单只股票数据 (毫秒级响应)
        """
        conditions = [f"symbol = '{symbol}'"]
        
        if start_date:
            conditions.append(f"trade_date >= '{start_date}'")
        if end_date:
            conditions.append(f"trade_date <= '{end_date}'")
        
        where_clause = " AND ".join(conditions)
        sql = f"SELECT * FROM {view_name} WHERE {where_clause} ORDER BY trade_date"
        
        return self.query(sql)
    
    def get_symbols_list(self, view_name: str = "v_stock_daily") -> List[str]:
        """获取所有股票代码列表"""
        sql = f"SELECT DISTINCT symbol FROM {view_name} ORDER BY symbol"
        result = self.query(sql)
        return result["symbol"].tolist() if not result.empty else []
    
    def search_symbols(
        self,
        pattern: str,
        view_name: str = "v_stock_daily"
    ) -> List[str]:
        """模糊搜索股票代码"""
        sql = f"""
        SELECT DISTINCT symbol FROM {view_name} 
        WHERE symbol LIKE '%{pattern}%'
        ORDER BY symbol
        LIMIT 50
        """
        result = self.query(sql)
        return result["symbol"].tolist() if not result.empty else []
