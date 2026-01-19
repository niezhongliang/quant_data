"""
数据工程配置文件
"""
import os
from pathlib import Path

# ==================== 路径配置 ====================
PROJECT_ROOT = Path(__file__).parent.parent
DATA_ROOT = PROJECT_ROOT / "data"

# 数据分层目录
RAW_DIR = DATA_ROOT / "raw"           # 原始数据
WAREHOUSE_DIR = DATA_ROOT / "warehouse"  # 清洗后的历史数据 (Parquet)
DUCKDB_PATH = DATA_ROOT / "master.duckdb"  # 核心数据库文件（写入）
DUCKDB_READONLY_PATH = DATA_ROOT / "master_readonly.duckdb"  # 只读副本（查询）

# 关联的 quant 项目缓存 (可选: 从现有数据迁移)
QUANT_CACHE_DIR = Path(RAW_DIR)

# ==================== 数据 Schema 定义 ====================
# 标准列名 (所有数据表统一使用英文列名)
OHLCV_COLUMNS = ["trade_date", "symbol", "open", "high", "low", "close", "volume", "amount"]
FACTOR_COLUMNS = ["trade_date", "symbol", "adj_factor"]

# ==================== 数据源配置 ====================
DATA_SOURCE = {
    "primary": "akshare",      # 主数据源
    "fallback": "tushare",     # 备用数据源 (可选)
}

# Tushare Token (如有)
TUSHARE_TOKEN = os.environ.get("TUSHARE_TOKEN", "")

# ==================== 飞书配置 ====================
# 支持两种方式：
#
# 方式1【推荐】: 自建应用（可发送个人消息）
# 1. 在飞书开放平台创建企业自建应用
# 2. 获取 app_id 和 app_secret
# 3. 开通"发送消息"权限
# 4. 获取接收者的 user_id（在飞书管理后台查看）
#
# 方式2: Webhook 机器人（仅群消息，需升级权限）
# 1. 在群聊中添加自定义机器人
# 2. 复制 Webhook 地址
#
FEISHU_CONFIG = {
    # 应用方式（推荐）
    "app_id": os.environ.get("FEISHU_APP_ID", "cli_a9e18f4a39b8dcd1"),
    "app_secret": os.environ.get("FEISHU_APP_SECRET", "h2SLwhyR0Mzec1of3loiwgxTuYeABYNg"),
    "user_id": os.environ.get("FEISHU_USER_ID", "6791735771255554049"),  # 默认接收消息的用户 ID
    
    # Webhook 方式（备用）
    "webhook_url": os.environ.get("FEISHU_WEBHOOK_URL", ""),
}

# ==================== 日志配置 ====================
LOG_CONFIG = {
    "level": "INFO",
    "format": "%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    "datefmt": "%Y-%m-%d %H:%M:%S",
}

# ==================== Streamlit 配置 ====================
STREAMLIT_CONFIG = {
    "page_title": "量化数据看板",
    "page_icon": "📈",
    "layout": "wide",
}
