"""
Streamlit 量化数据看板
"""
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from services.data_service import DataService
from config import STREAMLIT_CONFIG

# ==================== 页面配置 ====================
st.set_page_config(
    page_title=STREAMLIT_CONFIG["page_title"],
    page_icon=STREAMLIT_CONFIG["page_icon"],
    layout=STREAMLIT_CONFIG["layout"],
)

# ==================== 样式 ====================
st.markdown("""
<style>
    .metric-card {
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
        border-radius: 10px;
        padding: 20px;
        margin: 10px 0;
    }
    .stMetric {
        background: rgba(255,255,255,0.05);
        border-radius: 8px;
        padding: 10px;
    }
</style>
""", unsafe_allow_html=True)


# ==================== 缓存数据服务 ====================
@st.cache_resource
def get_data_service():
    """缓存数据服务实例"""
    return DataService()


def render_sidebar():
    """渲染侧边栏"""
    st.sidebar.title("📈 量化数据看板")
    
    # 数据概览
    ds = get_data_service()
    stats = ds.get_data_stats()
    
    st.sidebar.markdown("---")
    st.sidebar.markdown("### 📊 数据概览")
    st.sidebar.write(f"数据范围: {stats.get('min_date', 'N/A')} ~ {stats.get('max_date', 'N/A')}")
    st.sidebar.write(f"股票数量: {stats.get('total_symbols', 0):,}")
    st.sidebar.write(f"数据行数: {stats.get('total_rows', 0):,}")
    
    st.sidebar.markdown("---")
    
    # 页面导航
    page = st.sidebar.radio(
        "选择页面",
        ["🏠 首页", "📊 个股查询", "💎 ETF查询", "🔥 行情排行", "⚙️ 数据管理"]
    )
    
    return page


def render_home():
    """首页 - 市场概览"""
    st.header("🏠 市场概览")
    
    ds = get_data_service()
    summary = ds.get_market_summary()
    
    if not summary:
        st.warning("暂无市场数据，请先更新数据")
        return
    
    # 指标卡片
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            label="📅 最新日期",
            value=summary.get("trade_date", "N/A")
        )
    
    with col2:
        st.metric(
            label="📈 上涨家数",
            value=f"{summary.get('up_count', 0):,}",
            delta=None
        )
    
    with col3:
        st.metric(
            label="📉 下跌家数",
            value=f"{summary.get('down_count', 0):,}",
            delta=None
        )
    
    with col4:
        amount_yi = summary.get("total_amount", 0) / 1e8
        st.metric(
            label="💰 总成交额",
            value=f"{amount_yi:.2f} 亿"
        )
    
    # 涨跌幅排行
    st.markdown("---")
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("🚀 涨幅榜 Top 10")
        gainers = ds.get_top_gainers(limit=10)
        if not gainers.empty:
            gainers["pct_change"] = gainers["pct_change"].apply(lambda x: f"+{x}%" if x > 0 else f"{x}%")
            st.dataframe(
                gainers[["symbol", "close", "pct_change"]],
                column_config={
                    "symbol": "股票代码",
                    "close": st.column_config.NumberColumn("收盘价", format="%.2f"),
                    "pct_change": "涨跌幅"
                },
                hide_index=True,
                use_container_width=True
            )
    
    with col2:
        st.subheader("📉 跌幅榜 Top 10")
        losers = ds.get_top_losers(limit=10)
        if not losers.empty:
            losers["pct_change"] = losers["pct_change"].apply(lambda x: f"{x}%")
            st.dataframe(
                losers[["symbol", "close", "pct_change"]],
                column_config={
                    "symbol": "股票代码",
                    "close": st.column_config.NumberColumn("收盘价", format="%.2f"),
                    "pct_change": "涨跌幅"
                },
                hide_index=True,
                use_container_width=True
            )
    
    # 成交额排行
    st.markdown("---")
    st.subheader("💰 成交额排行 Top 10")
    volume_leaders = ds.get_volume_leaders(limit=10)
    if not volume_leaders.empty:
        volume_leaders["amount_yi"] = volume_leaders["amount"] / 1e8
        st.dataframe(
            volume_leaders[["symbol", "close", "amount_yi"]],
            column_config={
                "symbol": "股票代码",
                "close": st.column_config.NumberColumn("收盘价", format="%.2f"),
                "amount_yi": st.column_config.NumberColumn("成交额(亿)", format="%.2f")
            },
            hide_index=True,
            use_container_width=True
        )


def render_stock_query():
    """个股查询页面"""
    st.header("📊 个股查询")
    
    ds = get_data_service()
    
    # 搜索框
    col1, col2, col3 = st.columns([2, 1, 1])
    
    with col1:
        symbol = st.text_input("输入股票代码", value="000001", max_chars=6)
    
    with col2:
        start_date = st.date_input("开始日期", value=pd.to_datetime("2024-01-01"))
    
    with col3:
        end_date = st.date_input("结束日期", value=pd.to_datetime("today"))
    
    if st.button("🔍 查询", type="primary"):
        if not symbol:
            st.warning("请输入股票代码")
            return
        
        with st.spinner("加载数据中..."):
            df = ds.get_stock_daily(
                symbol=symbol,
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d")
            )
        
        if df.empty:
            st.warning(f"未找到 {symbol} 的数据")
            return
        
        # 最新价格信息
        latest = ds.get_latest_price(symbol)
        if latest:
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("最新价", f"{latest['close']:.2f}")
            with col2:
                st.metric("开盘价", f"{latest['open']:.2f}")
            with col3:
                st.metric("最高价", f"{latest['high']:.2f}")
            with col4:
                st.metric("最低价", f"{latest['low']:.2f}")
        
        # K线图
        st.markdown("---")
        st.subheader(f"📈 {symbol} K线图")
        
        fig = make_subplots(
            rows=2, cols=1,
            shared_xaxes=True,
            vertical_spacing=0.03,
            row_heights=[0.7, 0.3]
        )
        
        # 蜡烛图
        fig.add_trace(
            go.Candlestick(
                x=df["trade_date"],
                open=df["open"],
                high=df["high"],
                low=df["low"],
                close=df["close"],
                name="K线"
            ),
            row=1, col=1
        )
        
        # 成交量
        colors = ["red" if row["close"] >= row["open"] else "green" for _, row in df.iterrows()]
        fig.add_trace(
            go.Bar(
                x=df["trade_date"],
                y=df["volume"],
                marker_color=colors,
                name="成交量"
            ),
            row=2, col=1
        )
        
        fig.update_layout(
            height=600,
            xaxis_rangeslider_visible=False,
            template="plotly_dark",
            showlegend=False
        )
        
        st.plotly_chart(fig, use_container_width=True)
        
        # 数据表格
        st.markdown("---")
        st.subheader("📋 历史数据")
        
        display_df = df.copy()
        display_df["trade_date"] = pd.to_datetime(display_df["trade_date"]).dt.strftime("%Y-%m-%d")
        display_df = display_df.sort_values("trade_date", ascending=False)
        
        st.dataframe(
            display_df,
            column_config={
                "trade_date": "日期",
                "symbol": "代码",
                "open": st.column_config.NumberColumn("开盘", format="%.2f"),
                "high": st.column_config.NumberColumn("最高", format="%.2f"),
                "low": st.column_config.NumberColumn("最低", format="%.2f"),
                "close": st.column_config.NumberColumn("收盘", format="%.2f"),
                "volume": st.column_config.NumberColumn("成交量", format="%d"),
                "amount": st.column_config.NumberColumn("成交额", format="%.0f"),
            },
            hide_index=True,
            use_container_width=True
        )


def render_rankings():
    """行情排行页面"""
    st.header("🔥 行情排行")
    
    ds = get_data_service()
    
    tab1, tab2, tab3 = st.tabs(["涨幅榜", "跌幅榜", "成交额榜"])
    
    with tab1:
        limit = st.slider("显示数量", 10, 50, 20, key="gainers_limit")
        gainers = ds.get_top_gainers(limit=limit)
        if not gainers.empty:
            gainers["pct_change"] = gainers["pct_change"].apply(lambda x: f"+{x}%" if x > 0 else f"{x}%")
            st.dataframe(gainers, hide_index=True, use_container_width=True)
    
    with tab2:
        limit = st.slider("显示数量", 10, 50, 20, key="losers_limit")
        losers = ds.get_top_losers(limit=limit)
        if not losers.empty:
            losers["pct_change"] = losers["pct_change"].apply(lambda x: f"{x}%")
            st.dataframe(losers, hide_index=True, use_container_width=True)
    
    with tab3:
        limit = st.slider("显示数量", 10, 50, 20, key="volume_limit")
        volume_leaders = ds.get_volume_leaders(limit=limit)
        if not volume_leaders.empty:
            volume_leaders["amount_yi"] = volume_leaders["amount"] / 1e8
            st.dataframe(
                volume_leaders[["symbol", "close", "volume", "amount_yi"]],
                column_config={
                    "symbol": "股票代码",
                    "close": st.column_config.NumberColumn("收盘价", format="%.2f"),
                    "volume": st.column_config.NumberColumn("成交量"),
                    "amount_yi": st.column_config.NumberColumn("成交额(亿)", format="%.2f")
                },
                hide_index=True,
                use_container_width=True
            )


def render_etf_query():
    """ETF 查询页面"""
    st.header("💎 ETF 查询")
    
    ds = get_data_service()
    
    # 获取 ETF 列表
    etf_list = ds.get_all_etfs()
    
    if not etf_list:
        st.warning("暂无 ETF 数据，请先运行 `python scripts/update_etf_data.py` 更新数据")
        st.code("""
# 更新 ETF 数据
python scripts/update_etf_data.py
        """, language="bash")
        return
    
    # ETF 选择和日期范围
    col1, col2, col3 = st.columns([2, 1, 1])
    
    with col1:
        # 显示 ETF 列表供选择
        etf_mapping = {
            "159920": "159920 - 恒生ETF",
            "513100": "513100 - 纳指ETF",
            "518880": "518880 - 黄金ETF",
            "159682": "159682 - 科创100ETF",
            "510500": "510500 - 中证500ETF",
        }
        
        display_options = [etf_mapping.get(code, code) for code in etf_list]
        selected_display = st.selectbox("选择 ETF", display_options)
        symbol = selected_display.split(" - ")[0]
    
    with col2:
        start_date = st.date_input("开始日期", value=pd.to_datetime("2024-01-01"))
    
    with col3:
        end_date = st.date_input("结束日期", value=pd.to_datetime("today"))
    
    if st.button("🔍 查询", type="primary"):
        with st.spinner("加载数据中..."):
            df = ds.get_etf_daily(
                symbol=symbol,
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d")
            )
        
        if df.empty:
            st.warning(f"未找到 {symbol} 的数据")
            return
        
        # 最新价格信息
        latest = ds.get_etf_latest_price(symbol)
        if latest:
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("最新价", f"{latest['close']:.3f}")
            with col2:
                st.metric("开盘价", f"{latest['open']:.3f}")
            with col3:
                st.metric("最高价", f"{latest['high']:.3f}")
            with col4:
                st.metric("最低价", f"{latest['low']:.3f}")
        
        # K线图
        st.markdown("---")
        st.subheader(f"📈 {symbol} K线图")
        
        fig = make_subplots(
            rows=2, cols=1,
            shared_xaxes=True,
            vertical_spacing=0.03,
            row_heights=[0.7, 0.3]
        )
        
        # 蜡烛图
        fig.add_trace(
            go.Candlestick(
                x=df["trade_date"],
                open=df["open"],
                high=df["high"],
                low=df["low"],
                close=df["close"],
                name="K线"
            ),
            row=1, col=1
        )
        
        # 成交量
        colors = ["red" if row["close"] >= row["open"] else "green" for _, row in df.iterrows()]
        fig.add_trace(
            go.Bar(
                x=df["trade_date"],
                y=df["volume"],
                marker_color=colors,
                name="成交量"
            ),
            row=2, col=1
        )
        
        fig.update_layout(
            height=600,
            xaxis_rangeslider_visible=False,
            template="plotly_dark",
            showlegend=False
        )
        
        st.plotly_chart(fig, use_container_width=True)
        
        # 数据表格
        st.markdown("---")
        st.subheader("📋 历史数据")
        
        display_df = df.copy()
        display_df["trade_date"] = pd.to_datetime(display_df["trade_date"]).dt.strftime("%Y-%m-%d")
        display_df = display_df.sort_values("trade_date", ascending=False)
        
        st.dataframe(
            display_df,
            column_config={
                "trade_date": "日期",
                "symbol": "代码",
                "open": st.column_config.NumberColumn("开盘", format="%.3f"),
                "high": st.column_config.NumberColumn("最高", format="%.3f"),
                "low": st.column_config.NumberColumn("最低", format="%.3f"),
                "close": st.column_config.NumberColumn("收盘", format="%.3f"),
                "volume": st.column_config.NumberColumn("成交量", format="%d"),
                "amount": st.column_config.NumberColumn("成交额", format="%.0f"),
            },
            hide_index=True,
            use_container_width=True
        )


def render_data_management():
    """数据管理页面"""
    st.header("⚙️ 数据管理")
    
    ds = get_data_service()
    
    # A股数据统计
    st.subheader("📊 A股数据统计")
    stats = ds.get_data_stats()
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("数据起始", stats.get("min_date", "N/A"))
    with col2:
        st.metric("数据截止", stats.get("max_date", "N/A"))
    with col3:
        st.metric("股票数量", f"{stats.get('total_symbols', 0):,}")
    with col4:
        st.metric("总记录数", f"{stats.get('total_rows', 0):,}")
    
    # ETF 数据统计
    st.markdown("---")
    st.subheader("💎 ETF 数据统计")
    etf_stats = ds.get_etf_stats()
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("数据起始", etf_stats.get("min_date", "N/A"))
    with col2:
        st.metric("数据截止", etf_stats.get("max_date", "N/A"))
    with col3:
        st.metric("ETF 数量", f"{etf_stats.get('total_etfs', 0):,}")
    with col4:
        st.metric("总记录数", f"{etf_stats.get('total_rows', 0):,}")
    
    st.markdown("---")
    
    # 数据更新
    st.subheader("🔄 数据更新")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.info("**A股数据更新**（离线数据源）")
        st.code("""
# 增量更新（默认）
python scripts/update_offline_data.py

# 全量更新
python scripts/update_offline_data.py --full
        """, language="bash")
    
    with col2:
        st.info("**ETF 数据更新**（在线数据源）")
        st.code("""
# 更新默认 ETF 列表
python scripts/update_etf_data.py

# 更新指定 ETF
python scripts/update_etf_data.py --etf-codes 159920 513100
        """, language="bash")
    
    st.markdown("---")
    
    # SQL 查询 (高级功能)
    st.subheader("🔧 SQL 查询 (高级)")
    
    with st.expander("展开 SQL 查询"):
        sql = st.text_area(
            "输入 SQL 查询",
            value="SELECT * FROM v_stock_daily WHERE symbol = '000001' LIMIT 10",
            height=100
        )
        
        if st.button("执行查询"):
            try:
                result = ds.storage.query(sql)
                st.dataframe(result, use_container_width=True)
            except Exception as e:
                st.error(f"查询错误: {e}")


def main():
    """主函数"""
    page = render_sidebar()
    
    if page == "🏠 首页":
        render_home()
    elif page == "📊 个股查询":
        render_stock_query()
    elif page == "💎 ETF查询":
        render_etf_query()
    elif page == "🔥 行情排行":
        render_rankings()
    elif page == "⚙️ 数据管理":
        render_data_management()


if __name__ == "__main__":
    main()
