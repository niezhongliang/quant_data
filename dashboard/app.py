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
from core.indicators import (
    calculate_atr, 
    calculate_adx, 
    calculate_stop_loss_lines,
    calculate_ma
)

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
        ["🏠 首页", "📊 个股查询", "💎 ETF查询", "🔥 行情排行", "🎯 板块排名", "⚙️ 数据管理"]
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
    
    # 搜索框和参数设置
    col1, col2, col3 = st.columns([2, 1, 1])
    
    with col1:
        symbol = st.text_input("输入股票代码", value="000001", max_chars=6)
    
    with col2:
        start_date = st.date_input("开始日期", value=pd.to_datetime("2024-01-01"))
    
    with col3:
        end_date = st.date_input("结束日期", value=pd.to_datetime("today"))
    
    # 技术指标参数设置
    with st.expander("⚙️ 技术指标参数", expanded=False):
        col1, col2, col3, col4, col5 = st.columns(5)
        
        with col1:
            atr_period = st.number_input("ATR 周期", min_value=5, max_value=50, value=14, step=1)
        
        with col2:
            adx_period = st.number_input("ADX 周期", min_value=5, max_value=50, value=14, step=1)
        
        with col3:
            atr_multiplier = st.number_input("止损线倍数 (k)", min_value=0.5, max_value=5.0, value=2.0, step=0.5,
                                            help="止损线 = 买入价 ± k × ATR")
        
        with col4:
            indicator_lookback = st.number_input("指标历史天数", min_value=60, max_value=730, value=365, step=30,
                                                help="ATR/ADX计算所需的历史数据天数")
        
        with col5:
            show_stop_loss = st.checkbox("显示止损线", value=True)
    
    # 买入点设置（用于止盈止损计算）
    with st.expander("🎯 买入点设置（可选）", expanded=False):
        st.markdown("**设置买入价后，止损线将基于买入价而非动态收盘价计算**")
        col1, col2 = st.columns(2)
        
        with col1:
            use_entry_price = st.checkbox("使用固定买入价", value=False)
        
        with col2:
            entry_price = st.number_input("买入价格", min_value=0.0, value=10.0, step=0.01, 
                                         disabled=not use_entry_price) if use_entry_price else None
    
    if st.button("🔍 查询", type="primary"):
        if not symbol:
            st.warning("请输入股票代码")
            return
        
        with st.spinner("加载数据中..."):
            # 计算需要获取的历史数据起始日期
            from datetime import timedelta
            history_start = (start_date - timedelta(days=indicator_lookback)).strftime("%Y-%m-%d")
            
            # 获取完整历史数据（用于准确计算指标）
            df_full = ds.get_stock_daily(
                symbol=symbol,
                start_date=history_start,
                end_date=end_date.strftime("%Y-%m-%d")
            )
            
            # 获取显示区间数据
            df = ds.get_stock_daily(
                symbol=symbol,
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d")
            )
        
        if df.empty:
            st.warning(f"未找到 {symbol} 的数据")
            return
        
        if df_full.empty:
            st.warning(f"历史数据不足，无法准确计算指标")
            df_full = df  # 降级使用显示区间数据
        
        # 计算技术指标（使用完整历史数据）
        # 先用完整数据计算，再提取显示区间
        atr_full = calculate_atr(df_full, period=atr_period)
        adx_full, plus_di_full, minus_di_full = calculate_adx(df_full, period=adx_period)
        
        # 将完整计算结果映射到显示区间
        df['atr'] = df['trade_date'].map(
            dict(zip(df_full['trade_date'], atr_full))
        )
        df['adx'] = df['trade_date'].map(
            dict(zip(df_full['trade_date'], adx_full))
        )
        df['plus_di'] = df['trade_date'].map(
            dict(zip(df_full['trade_date'], plus_di_full))
        )
        df['minus_di'] = df['trade_date'].map(
            dict(zip(df_full['trade_date'], minus_di_full))
        )
        
        # 数据质量检查
        price_jump_pct = df['close'].pct_change().abs().max()
        if price_jump_pct > 0.5:
            st.warning(f"⚠️ 检测到异常价格跳跃 ({price_jump_pct:.1%})，可能是数据混合问题。"
                      f"ATR/ADX 指标仅使用最近的连续数据计算。建议运行数据清理脚本。")
        
        # 计算止损线（支持买入价）
        actual_entry_price = entry_price if use_entry_price else None
        upper_stop, lower_stop = calculate_stop_loss_lines(
            df, atr_multiplier=atr_multiplier, atr_period=atr_period, entry_price=actual_entry_price
        )
        df['upper_stop'] = upper_stop
        df['lower_stop'] = lower_stop
        
        # 最新价格和指标信息
        latest = ds.get_latest_price(symbol)
        if latest:
            col1, col2, col3, col4, col5, col6 = st.columns(6)
            with col1:
                st.metric("最新价", f"{latest['close']:.2f}")
            with col2:
                st.metric("开盘价", f"{latest['open']:.2f}")
            with col3:
                st.metric("最高价", f"{latest['high']:.2f}")
            with col4:
                st.metric("最低价", f"{latest['low']:.2f}")
            with col5:
                latest_atr = df['atr'].iloc[-1] if not df['atr'].isna().all() else 0
                st.metric("ATR", f"{latest_atr:.2f}", help=f"周期: {atr_period}")
            with col6:
                latest_adx = df['adx'].iloc[-1] if not df['adx'].isna().all() else 0
                st.metric("ADX", f"{latest_adx:.1f}", help=f"周期: {adx_period}")
        
        # 显示最新止损线位置
        if show_stop_loss and not df.empty:
            latest_close = df['close'].iloc[-1]
            latest_upper_stop = df['upper_stop'].iloc[-1]
            latest_lower_stop = df['lower_stop'].iloc[-1]
            latest_atr_value = df['atr'].iloc[-1]
            
            if use_entry_price and entry_price:
                # 基于买入价的止损线
                st.info(f"""
                **🎯 基于买入价的止损线 (k={atr_multiplier})**  
                - 买入价: {entry_price:.2f}  
                - 当前ATR: {latest_atr_value:.2f}  
                - 做多止损: {latest_lower_stop:.2f} (距离买入价 {abs(entry_price - latest_lower_stop):.2f}, {abs(entry_price - latest_lower_stop)/entry_price*100:.2f}%)  
                - 做多止盈: {latest_upper_stop:.2f} (距离买入价 {abs(latest_upper_stop - entry_price):.2f}, {abs(latest_upper_stop - entry_price)/entry_price*100:.2f}%)  
                - 当前收盘: {latest_close:.2f} (盈亏 {((latest_close - entry_price)/entry_price*100):+.2f}%)
                """)
            else:
                # 基于收盘价的动态止损线
                st.info(f"""
                **🎯 当前止损线参考 (k={atr_multiplier})**  
                - 做多止损: {latest_lower_stop:.2f} (距离收盘价 {abs(latest_close - latest_lower_stop):.2f}, {abs(latest_close - latest_lower_stop)/latest_close*100:.2f}%)  
                - 做空止损: {latest_upper_stop:.2f} (距离收盘价 {abs(latest_upper_stop - latest_close):.2f}, {abs(latest_upper_stop - latest_close)/latest_close*100:.2f}%)
                """)
        
        # K线图
        st.markdown("---")
        st.subheader(f"📈 {symbol} K线图 + 止损线")
        
        fig = make_subplots(
            rows=3, cols=1,
            shared_xaxes=True,
            vertical_spacing=0.03,
            row_heights=[0.5, 0.25, 0.25],
            subplot_titles=("K线 + 止损线", "ATR", "ADX")
        )
        
        # 蜡烛图
        fig.add_trace(
            go.Candlestick(
                x=df["trade_date"],
                open=df["open"],
                high=df["high"],
                low=df["low"],
                close=df["close"],
                name="K线",
                increasing_line_color='#ef5350',
                decreasing_line_color='#26a69a'
            ),
            row=1, col=1
        )
        
        # 止损线
        if show_stop_loss:
            # 买入价线（如果设置了）
            try:
                if use_entry_price and entry_price:
                    fig.add_trace(
                        go.Scatter(
                            x=df["trade_date"],
                            y=[entry_price] * len(df),
                            mode='lines',
                            name=f'买入价: {entry_price:.2f}',
                            line=dict(color='#ffd700', width=2, dash='solid'),
                            opacity=0.8
                        ),
                        row=1, col=1
                    )
            except NameError:
                pass  # ETF页面可能没有use_entry_price变量
            
            # 下止损线（做多止损）
            fig.add_trace(
                go.Scatter(
                    x=df["trade_date"],
                    y=df["lower_stop"],
                    mode='lines',
                    name=f'做多止损 (k={atr_multiplier})',
                    line=dict(color='#ff6b6b', width=1, dash='dot'),
                    opacity=0.7
                ),
                row=1, col=1
            )
            
            # 上止损线（做空止损）
            fig.add_trace(
                go.Scatter(
                    x=df["trade_date"],
                    y=df["upper_stop"],
                    mode='lines',
                    name=f'做空止损 (k={atr_multiplier})',
                    line=dict(color='#4ecdc4', width=1, dash='dot'),
                    opacity=0.7
                ),
                row=1, col=1
            )
        
        # ATR 指标
        fig.add_trace(
            go.Scatter(
                x=df["trade_date"],
                y=df["atr"],
                mode='lines',
                name=f'ATR({atr_period})',
                line=dict(color='#ffa726', width=2)
            ),
            row=2, col=1
        )
        
        # ADX 指标
        fig.add_trace(
            go.Scatter(
                x=df["trade_date"],
                y=df["adx"],
                mode='lines',
                name=f'ADX({adx_period})',
                line=dict(color='#ab47bc', width=2)
            ),
            row=3, col=1
        )
        
        fig.add_trace(
            go.Scatter(
                x=df["trade_date"],
                y=df["plus_di"],
                mode='lines',
                name='+DI',
                line=dict(color='#66bb6a', width=1),
                opacity=0.6
            ),
            row=3, col=1
        )
        
        fig.add_trace(
            go.Scatter(
                x=df["trade_date"],
                y=df["minus_di"],
                mode='lines',
                name='-DI',
                line=dict(color='#ef5350', width=1),
                opacity=0.6
            ),
            row=3, col=1
        )
        
        # 添加 ADX 阈值线
        fig.add_hline(y=25, line_dash="dash", line_color="gray", opacity=0.5, row=3, col=1)
        
        fig.update_layout(
            height=900,
            xaxis_rangeslider_visible=False,
            template="plotly_dark",
            showlegend=True,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1
            )
        )
        
        # 更新 y 轴标签
        fig.update_yaxes(title_text="价格", row=1, col=1)
        fig.update_yaxes(title_text="ATR", row=2, col=1)
        fig.update_yaxes(title_text="ADX/DI", row=3, col=1)
        
        st.plotly_chart(fig, use_container_width=True)
        
        # 指标说明
        with st.expander("📚 指标说明"):
            st.markdown("""
            **ATR (平均真实波幅)**
            - 衡量市场波动性的指标
            - ATR 越大，波动性越强；ATR 越小，波动性越弱
            - 常用于设置止损位：止损距离 = k × ATR
            
            **ADX (平均趋向指标)**
            - 衡量趋势强度的指标（不区分上涨/下跌）
            - ADX < 20: 无趋势或弱趋势
            - ADX 20-40: 趋势形成
            - ADX > 40: 强趋势
            - ADX > 50: 极强趋势
            
            **+DI / -DI (方向指标)**
            - +DI > -DI: 上涨力量占优
            - -DI > +DI: 下跌力量占优
            - 交叉可能预示趋势转变
            
            **止损线设置**
            - **动态模式**（未设置买入价）:
              - 做多止损线 = 收盘价 - k × ATR（红色虚线）
              - 做空止损线 = 收盘价 + k × ATR（青色虚线）
            - **固定模式**（设置买入价后）:
              - 止损线 = 买入价 - k × ATR（红色虚线）
              - 止盈线 = 买入价 + k × ATR（青色虚线）
              - 买入价用金色实线标识
            - k 值越大，止损距离越远，越不容易被扫
            - k 值越小，止损距离越近，风险控制越严格
            - 常用 k 值：1.5-3.0
            
            **指标计算说明**
            - ATR/ADX使用独立的历史数据计算（默认365天）
            - 确保指标准确性，不受查询时间范围限制
            """)
        
        # 数据表格
        st.markdown("---")
        st.subheader("📋 历史数据 + 技术指标")
        
        display_df = df.copy()
        display_df["trade_date"] = pd.to_datetime(display_df["trade_date"]).dt.strftime("%Y-%m-%d")
        display_df = display_df.sort_values("trade_date", ascending=False)
        
        st.dataframe(
            display_df[[
                "trade_date", "symbol", "open", "high", "low", "close", 
                "volume", "amount", "atr", "adx", "lower_stop", "upper_stop"
            ]],
            column_config={
                "trade_date": "日期",
                "symbol": "代码",
                "open": st.column_config.NumberColumn("开盘", format="%.2f"),
                "high": st.column_config.NumberColumn("最高", format="%.2f"),
                "low": st.column_config.NumberColumn("最低", format="%.2f"),
                "close": st.column_config.NumberColumn("收盘", format="%.2f"),
                "volume": st.column_config.NumberColumn("成交量", format="%d"),
                "amount": st.column_config.NumberColumn("成交额", format="%.0f"),
                "atr": st.column_config.NumberColumn("ATR", format="%.2f"),
                "adx": st.column_config.NumberColumn("ADX", format="%.1f"),
                "lower_stop": st.column_config.NumberColumn("做多止损", format="%.2f"),
                "upper_stop": st.column_config.NumberColumn("做空止损", format="%.2f"),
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
        start_date = st.date_input("开始日期", value=pd.to_datetime("2024-01-01"), key="etf_start")
    
    with col3:
        end_date = st.date_input("结束日期", value=pd.to_datetime("today"), key="etf_end")
    
    # 技术指标参数设置
    with st.expander("⚙️ 技术指标参数", expanded=False):
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            atr_period = st.number_input("ATR 周期", min_value=5, max_value=50, value=14, step=1, key="etf_atr_period")
        
        with col2:
            adx_period = st.number_input("ADX 周期", min_value=5, max_value=50, value=14, step=1, key="etf_adx_period")
        
        with col3:
            atr_multiplier = st.number_input("止损线倍数 (k)", min_value=0.5, max_value=5.0, value=2.0, step=0.5,
                                            help="止损线 = 收盘价 ± k × ATR", key="etf_atr_mult")
        
        with col4:
            show_stop_loss = st.checkbox("显示止损线", value=True, key="etf_show_stop")
    
    if st.button("🔍 查询", type="primary", key="etf_query"):
        with st.spinner("加载数据中..."):
            df = ds.get_etf_daily(
                symbol=symbol,
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d")
            )
        
        if df.empty:
            st.warning(f"未找到 {symbol} 的数据")
            return
        
        # 计算技术指标
        df['atr'] = calculate_atr(df, period=atr_period)
        df['adx'], df['plus_di'], df['minus_di'] = calculate_adx(df, period=adx_period)
        
        # 数据质量检查
        price_jump_pct = df['close'].pct_change().abs().max()
        if price_jump_pct > 0.5:
            st.warning(f"⚠️ 检测到异常价格跳跃 ({price_jump_pct:.1%})，可能是数据混合问题。"
                      f"ATR/ADX 指标仅使用最近的连续数据计算。")
        
        # 计算止损线
        upper_stop, lower_stop = calculate_stop_loss_lines(df, atr_multiplier=atr_multiplier, atr_period=atr_period)
        df['upper_stop'] = upper_stop
        df['lower_stop'] = lower_stop
        
        # 最新价格信息
        latest = ds.get_etf_latest_price(symbol)
        if latest:
            col1, col2, col3, col4, col5, col6 = st.columns(6)
            with col1:
                st.metric("最新价", f"{latest['close']:.3f}")
            with col2:
                st.metric("开盘价", f"{latest['open']:.3f}")
            with col3:
                st.metric("最高价", f"{latest['high']:.3f}")
            with col4:
                st.metric("最低价", f"{latest['low']:.3f}")
            with col5:
                latest_atr = df['atr'].iloc[-1] if not df['atr'].isna().all() else 0
                st.metric("ATR", f"{latest_atr:.3f}", help=f"周期: {atr_period}")
            with col6:
                latest_adx = df['adx'].iloc[-1] if not df['adx'].isna().all() else 0
                st.metric("ADX", f"{latest_adx:.1f}", help=f"周期: {adx_period}")
        
        # 显示最新止损线位置
        if show_stop_loss and not df.empty:
            latest_close = df['close'].iloc[-1]
            latest_upper_stop = df['upper_stop'].iloc[-1]
            latest_lower_stop = df['lower_stop'].iloc[-1]
            
            st.info(f"""
            **🎯 当前止损线参考 (k={atr_multiplier})**  
            - 做多止损: {latest_lower_stop:.3f} (距离收盘价 {abs(latest_close - latest_lower_stop):.3f}, {abs(latest_close - latest_lower_stop)/latest_close*100:.2f}%)  
            - 做空止损: {latest_upper_stop:.3f} (距离收盘价 {abs(latest_upper_stop - latest_close):.3f}, {abs(latest_upper_stop - latest_close)/latest_close*100:.2f}%)
            """)
        
        # K线图
        st.markdown("---")
        st.subheader(f"📈 {symbol} K线图 + 止损线")
        
        fig = make_subplots(
            rows=3, cols=1,
            shared_xaxes=True,
            vertical_spacing=0.03,
            row_heights=[0.5, 0.25, 0.25],
            subplot_titles=("K线 + 止损线", "ATR", "ADX")
        )
        
        # 蜡烛图
        fig.add_trace(
            go.Candlestick(
                x=df["trade_date"],
                open=df["open"],
                high=df["high"],
                low=df["low"],
                close=df["close"],
                name="K线",
                increasing_line_color='#ef5350',
                decreasing_line_color='#26a69a'
            ),
            row=1, col=1
        )
        
        # 止损线
        if show_stop_loss:
            # 买入价线（如果设置了）
            try:
                if use_entry_price and entry_price:
                    fig.add_trace(
                        go.Scatter(
                            x=df["trade_date"],
                            y=[entry_price] * len(df),
                            mode='lines',
                            name=f'买入价: {entry_price:.2f}',
                            line=dict(color='#ffd700', width=2, dash='solid'),
                            opacity=0.8
                        ),
                        row=1, col=1
                    )
            except NameError:
                pass  # ETF页面可能没有use_entry_price变量
            
            # 下止损线（做多止损）
            fig.add_trace(
                go.Scatter(
                    x=df["trade_date"],
                    y=df["lower_stop"],
                    mode='lines',
                    name=f'做多止损 (k={atr_multiplier})',
                    line=dict(color='#ff6b6b', width=1, dash='dot'),
                    opacity=0.7
                ),
                row=1, col=1
            )
            
            # 上止损线（做空止损）
            fig.add_trace(
                go.Scatter(
                    x=df["trade_date"],
                    y=df["upper_stop"],
                    mode='lines',
                    name=f'做空止损 (k={atr_multiplier})',
                    line=dict(color='#4ecdc4', width=1, dash='dot'),
                    opacity=0.7
                ),
                row=1, col=1
            )
        
        # ATR 指标
        fig.add_trace(
            go.Scatter(
                x=df["trade_date"],
                y=df["atr"],
                mode='lines',
                name=f'ATR({atr_period})',
                line=dict(color='#ffa726', width=2)
            ),
            row=2, col=1
        )
        
        # ADX 指标
        fig.add_trace(
            go.Scatter(
                x=df["trade_date"],
                y=df["adx"],
                mode='lines',
                name=f'ADX({adx_period})',
                line=dict(color='#ab47bc', width=2)
            ),
            row=3, col=1
        )
        
        fig.add_trace(
            go.Scatter(
                x=df["trade_date"],
                y=df["plus_di"],
                mode='lines',
                name='+DI',
                line=dict(color='#66bb6a', width=1),
                opacity=0.6
            ),
            row=3, col=1
        )
        
        fig.add_trace(
            go.Scatter(
                x=df["trade_date"],
                y=df["minus_di"],
                mode='lines',
                name='-DI',
                line=dict(color='#ef5350', width=1),
                opacity=0.6
            ),
            row=3, col=1
        )
        
        # 添加 ADX 阈值线
        fig.add_hline(y=25, line_dash="dash", line_color="gray", opacity=0.5, row=3, col=1)
        
        fig.update_layout(
            height=900,
            xaxis_rangeslider_visible=False,
            template="plotly_dark",
            showlegend=True,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1
            )
        )
        
        # 更新 y 轴标签
        fig.update_yaxes(title_text="价格", row=1, col=1)
        fig.update_yaxes(title_text="ATR", row=2, col=1)
        fig.update_yaxes(title_text="ADX/DI", row=3, col=1)
        
        st.plotly_chart(fig, use_container_width=True)
        
        # 数据表格
        st.markdown("---")
        st.subheader("📋 历史数据 + 技术指标")
        
        display_df = df.copy()
        display_df["trade_date"] = pd.to_datetime(display_df["trade_date"]).dt.strftime("%Y-%m-%d")
        display_df = display_df.sort_values("trade_date", ascending=False)
        
        st.dataframe(
            display_df[[
                "trade_date", "symbol", "open", "high", "low", "close", 
                "volume", "amount", "atr", "adx", "lower_stop", "upper_stop"
            ]],
            column_config={
                "trade_date": "日期",
                "symbol": "代码",
                "open": st.column_config.NumberColumn("开盘", format="%.3f"),
                "high": st.column_config.NumberColumn("最高", format="%.3f"),
                "low": st.column_config.NumberColumn("最低", format="%.3f"),
                "close": st.column_config.NumberColumn("收盘", format="%.3f"),
                "volume": st.column_config.NumberColumn("成交量", format="%d"),
                "amount": st.column_config.NumberColumn("成交额", format="%.0f"),
                "atr": st.column_config.NumberColumn("ATR", format="%.3f"),
                "adx": st.column_config.NumberColumn("ADX", format="%.1f"),
                "lower_stop": st.column_config.NumberColumn("做多止损", format="%.3f"),
                "upper_stop": st.column_config.NumberColumn("做空止损", format="%.3f"),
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


def render_sector_ranking():
    """板块排名页面"""
    st.header("🎯 板块排名统计")
    
    ds = get_data_service()
    
    # 参数设置
    with st.expander("⚙️ 参数设置", expanded=True):
        col1, col2, col3 = st.columns(3)
        
        with col1:
            days = st.slider("统计天数", min_value=3, max_value=20, value=5, step=1,
                           help="统计最近N日的平均收益率")
        
        with col2:
            adx_threshold = st.slider("ADX阈值", min_value=15.0, max_value=40.0, value=25.0, step=5.0,
                                     help="ADX>阈值才被认为是强趋势股")
        
        with col3:
            min_stocks = st.slider("最少股票数", min_value=5, max_value=30, value=10, step=5,
                                  help="过滤股票数量太少的板块")
    
    # 选择板块类型
    sector_type = st.radio(
        "选择板块类型",
        ["📈 行业板块", "🔥 概念板块", "📍 地域板块"],
        horizontal=True
    )
    
    # 生成按钮
    if st.button("🚀 生成排名", type="primary"):
        with st.spinner("计算板块排名中...（概念板块可能需要2-5分钟）"):
            try:
                if sector_type == "📈 行业板块":
                    ranking = ds.get_industry_ranking(days=days, min_stocks=min(min_stocks, 5), 
                                                     adx_threshold=adx_threshold)
                    sector_col = "hy_name"
                    sector_label = "行业"
                elif sector_type == "🔥 概念板块":
                    ranking = ds.get_concept_ranking(days=days, min_stocks=min_stocks, 
                                                    adx_threshold=adx_threshold)
                    sector_col = "concept_name"
                    sector_label = "概念"
                else:  # 地域板块
                    ranking = ds.get_region_ranking(days=days, min_stocks=min(min_stocks, 5), 
                                                   adx_threshold=adx_threshold)
                    sector_col = "dy_name"
                    sector_label = "地域"
                
                if ranking.empty:
                    st.warning("未获取到排名数据，请先更新板块信息")
                    st.code("python scripts/update_symbol_info.py", language="bash")
                    return
                
                # 存储到 session_state
                st.session_state['ranking'] = ranking
                st.session_state['sector_col'] = sector_col
                st.session_state['sector_label'] = sector_label
                st.session_state['days'] = days
                st.session_state['adx_threshold'] = adx_threshold
                
                st.success(f"✅ 排名生成完成！共 {len(ranking)} 个{sector_label}板块")
                
            except Exception as e:
                st.error(f"生成失败: {e}")
                import traceback
                st.code(traceback.format_exc())
                return
    
    # 显示结果
    if 'ranking' in st.session_state and not st.session_state['ranking'].empty:
        ranking = st.session_state['ranking']
        sector_col = st.session_state['sector_col']
        sector_label = st.session_state['sector_label']
        days = st.session_state['days']
        adx_threshold = st.session_state['adx_threshold']
        
        st.markdown("---")
        
        # 总览指标
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric(
                "板块总数",
                f"{len(ranking)}"
            )
        
        with col2:
            avg_return = ranking['avg_return'].mean()
            st.metric(
                "平均收益率",
                f"{avg_return:.2f}%",
                delta=None
            )
        
        with col3:
            total_strong = ranking['strong_trend_count'].sum()
            st.metric(
                "强趋势股总数",
                f"{total_strong}"
            )
        
        with col4:
            strong_sectors = (ranking['strong_trend_count'] > 0).sum()
            st.metric(
                "有强趋势股的板块",
                f"{strong_sectors}"
            )
        
        # Tab 页面
        tab1, tab2, tab3 = st.tabs(["📊 排名榜单", "📈 可视化分析", "🎯 强趋势股详情"])
        
        with tab1:
            st.subheader(f"Top 20 {sector_label}板块排名")
            
            # 显示排名表格
            display_df = ranking.head(20).copy()
            display_df = display_df.drop(columns=['strong_stocks'])  # 移除详细列表
            
            st.dataframe(
                display_df,
                column_config={
                    "rank": "排名",
                    sector_col: f"{sector_label}名称",
                    "stock_count": "股票数",
                    "avg_return": st.column_config.NumberColumn("平均收益(%)", format="%.2f"),
                    "strong_trend_count": f"强趋势股数(ADX>{adx_threshold})"
                },
                hide_index=True,
                use_container_width=True
            )
            
            # 下载按钮
            csv = display_df.to_csv(index=False, encoding='utf-8-sig')
            st.download_button(
                label="📥 下载排名数据 (CSV)",
                data=csv,
                file_name=f"{sector_label}_ranking_{days}days.csv",
                mime="text/csv"
            )
        
        with tab2:
            st.subheader("可视化分析")
            
            # 收益率分布图
            fig_return = go.Figure()
            
            top_n = min(20, len(ranking))
            plot_data = ranking.head(top_n)
            
            colors = ['#ff6b6b' if x > 0 else '#4ecdc4' for x in plot_data['avg_return']]
            
            fig_return.add_trace(go.Bar(
                x=plot_data[sector_col],
                y=plot_data['avg_return'],
                marker_color=colors,
                text=plot_data['avg_return'].apply(lambda x: f'{x:.2f}%'),
                textposition='outside',
                name='平均收益率'
            ))
            
            fig_return.update_layout(
                title=f"Top {top_n} {sector_label}板块收益率",
                xaxis_title=sector_label,
                yaxis_title="平均收益率 (%)",
                template="plotly_dark",
                height=500,
                showlegend=False
            )
            
            st.plotly_chart(fig_return, use_container_width=True)
            
            # 强趋势股分布图
            st.markdown("---")
            
            fig_strong = go.Figure()
            
            plot_data_strong = ranking[ranking['strong_trend_count'] > 0].head(15)
            
            if not plot_data_strong.empty:
                fig_strong.add_trace(go.Bar(
                    x=plot_data_strong[sector_col],
                    y=plot_data_strong['strong_trend_count'],
                    marker_color='#ab47bc',
                    text=plot_data_strong['strong_trend_count'],
                    textposition='outside',
                    name='强趋势股数量'
                ))
                
                fig_strong.update_layout(
                    title=f"各{sector_label}强趋势股数量分布 (Top 15)",
                    xaxis_title=sector_label,
                    yaxis_title=f"强趋势股数量 (ADX>{adx_threshold})",
                    template="plotly_dark",
                    height=500,
                    showlegend=False
                )
                
                st.plotly_chart(fig_strong, use_container_width=True)
            else:
                st.info(f"当前参数下暂无强趋势股，可以降低 ADX 阈值")
        
        with tab3:
            st.subheader("强趋势股详情")
            
            # 选择板块
            sector_options = ranking[ranking['strong_trend_count'] > 0][sector_col].tolist()
            
            if not sector_options:
                st.warning(f"当前参数下暂无强趋势股，请降低 ADX 阈值")
                return
            
            selected_sector = st.selectbox(
                f"选择{sector_label}板块",
                sector_options,
                index=0
            )
            
            # 获取该板块的数据
            sector_data = ranking[ranking[sector_col] == selected_sector].iloc[0]
            
            # 显示板块信息
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.metric("排名", f"#{sector_data['rank']}")
            
            with col2:
                st.metric("平均收益率", f"{sector_data['avg_return']:.2f}%")
            
            with col3:
                st.metric("强趋势股数量", sector_data['strong_trend_count'])
            
            # 显示强趋势股列表
            st.markdown("---")
            st.markdown(f"### 🎯 {selected_sector} - 强趋势股列表")
            
            if sector_data['strong_stocks']:
                strong_stocks_df = pd.DataFrame(sector_data['strong_stocks'])
                
                # 添加股票名称
                strong_stocks_df['name'] = strong_stocks_df['symbol'].apply(
                    lambda x: ds.get_symbol_info(x).get('name', x) if ds.get_symbol_info(x) else x
                )
                
                # 重新排列列顺序
                strong_stocks_df = strong_stocks_df[['symbol', 'name', 'return', 'adx']]
                
                st.dataframe(
                    strong_stocks_df,
                    column_config={
                        "symbol": "股票代码",
                        "name": "股票名称",
                        "return": st.column_config.NumberColumn("收益率(%)", format="%.2f"),
                        "adx": st.column_config.NumberColumn("ADX", format="%.2f")
                    },
                    hide_index=True,
                    use_container_width=True
                )
                
                # 可视化
                fig_stocks = go.Figure()
                
                fig_stocks.add_trace(go.Scatter(
                    x=strong_stocks_df['adx'],
                    y=strong_stocks_df['return'],
                    mode='markers+text',
                    marker=dict(
                        size=12,
                        color=strong_stocks_df['return'],
                        colorscale='RdYlGn',
                        showscale=True,
                        colorbar=dict(title="收益率(%)")
                    ),
                    text=strong_stocks_df['symbol'],
                    textposition='top center',
                    name='强趋势股'
                ))
                
                fig_stocks.update_layout(
                    title=f"{selected_sector} 强趋势股分布图",
                    xaxis_title="ADX",
                    yaxis_title="收益率 (%)",
                    template="plotly_dark",
                    height=500
                )
                
                # 添加参考线
                fig_stocks.add_vline(x=adx_threshold, line_dash="dash", 
                                   line_color="gray", opacity=0.5)
                fig_stocks.add_hline(y=0, line_dash="dash", 
                                   line_color="gray", opacity=0.5)
                
                st.plotly_chart(fig_stocks, use_container_width=True)
            else:
                st.info("该板块暂无强趋势股")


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
    elif page == "🎯 板块排名":
        render_sector_ranking()
    elif page == "⚙️ 数据管理":
        render_data_management()


if __name__ == "__main__":
    main()
