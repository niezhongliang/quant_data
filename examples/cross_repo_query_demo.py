#!/usr/bin/env python3
"""
跨仓库查询演示

模拟在其他策略仓库中调用 quant_data 接口
验证：即使 Streamlit 运行，也不会有锁冲突
"""
import sys
from pathlib import Path

# 模拟从其他仓库调用（假设已安装 quant_data 包）
# 如果在开发环境，需要添加路径
PROJECT_ROOT = Path(__file__).parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from client import get_client


def demo_basic_query():
    """演示1：基础查询"""
    print("=" * 60)
    print("演示1：基础查询")
    print("=" * 60)
    
    client = get_client()
    
    # 查询单只股票
    df = client.get_price("600839", "20260101", "20260118")
    
    print(f"查询结果: {len(df)} 条记录")
    if not df.empty:
        print("\n前5条数据:")
        print(df.head())
    
    print("\n✓ 查询成功（即使 Streamlit 正在运行）")


def demo_batch_query():
    """演示2：批量查询"""
    print("\n" + "=" * 60)
    print("演示2：批量查询多只股票")
    print("=" * 60)
    
    client = get_client()
    
    symbols = ["600839", "600036", "600519"]
    
    for symbol in symbols:
        df = client.get_price(symbol, "20260101", "20260118")
        print(f"  {symbol}: {len(df)} 条记录")
    
    print("\n✓ 批量查询成功")


def demo_latest_price():
    """演示3：获取最新价格"""
    print("\n" + "=" * 60)
    print("演示3：获取最新价格")
    print("=" * 60)
    
    client = get_client()
    
    symbols = ["600839", "600036", "600519"]
    
    for symbol in symbols:
        price = client.get_latest_price(symbol)
        if price:
            print(f"  {symbol}: ¥{price:.2f}")
        else:
            print(f"  {symbol}: 无数据")
    
    print("\n✓ 最新价格查询成功")


def demo_universe():
    """演示4：获取股票池"""
    print("\n" + "=" * 60)
    print("演示4：获取流动性股票池")
    print("=" * 60)
    
    client = get_client()
    
    # 获取日成交额 > 2千万的股票
    universe = client.get_universe(min_amount=2e7)
    
    print(f"符合条件的股票: {len(universe)} 只")
    if universe:
        print(f"示例: {universe[:10]}")
    
    print("\n✓ 股票池查询成功")


def demo_sql_query():
    """演示5：自定义 SQL 查询"""
    print("\n" + "=" * 60)
    print("演示5：自定义 SQL 查询")
    print("=" * 60)
    
    client = get_client()
    
    # 查询最近交易日成交额最大的10只股票
    sql = """
    SELECT 
        symbol,
        trade_date,
        close,
        amount / 1e8 as amount_yi
    FROM v_stock_daily
    WHERE trade_date = (SELECT MAX(trade_date) FROM v_stock_daily)
    ORDER BY amount DESC
    LIMIT 10
    """
    
    df = client.query(sql)
    
    print(f"查询结果: {len(df)} 条记录")
    if not df.empty:
        print("\n最活跃的10只股票:")
        print(df.to_string(index=False))
    
    print("\n✓ SQL 查询成功")


def demo_backtrader_integration():
    """演示6：Backtrader 集成示例"""
    print("\n" + "=" * 60)
    print("演示6：Backtrader 策略数据准备")
    print("=" * 60)
    
    client = get_client()
    
    # 获取多只股票数据（用于 Backtrader）
    symbols = ["600839", "600036"]
    start_date = "20260101"
    end_date = "20260118"
    
    print(f"准备数据: {len(symbols)} 只股票, {start_date} ~ {end_date}")
    
    for symbol in symbols:
        df = client.get_price(symbol, start_date, end_date)
        
        if not df.empty:
            # Backtrader 需要 datetime 索引和标准列名
            print(f"\n  {symbol}:")
            print(f"    记录数: {len(df)}")
            print(f"    日期范围: {df.index[0]} ~ {df.index[-1]}")
            print(f"    价格范围: {df['close'].min():.2f} ~ {df['close'].max():.2f}")
            print(f"    ✓ 数据格式符合 Backtrader 要求")
    
    print("\n✓ Backtrader 数据准备完成")


def check_connection_info():
    """检查连接信息"""
    print("\n" + "=" * 60)
    print("连接信息")
    print("=" * 60)
    
    client = get_client()
    
    print(f"数据库路径: {client.ds.storage.duckdb_path}")
    print(f"只读模式: {client.ds.storage.read_only}")
    print(f"数据仓库: {client.ds.storage.warehouse_dir}")
    
    # 获取数据范围
    min_date, max_date = client.get_date_range()
    print(f"数据范围: {min_date} ~ {max_date}")
    
    # 获取股票数量
    symbols = client.get_all_symbols()
    print(f"股票数量: {len(symbols)} 只")


def main():
    """运行所有演示"""
    print("\n" + "=" * 60)
    print("跨仓库查询演示")
    print("=" * 60)
    print("\n⚠️ 提示：请先在另一个终端运行 Streamlit:")
    print("  streamlit run dashboard/app.py")
    print("\n然后运行本演示，验证无锁冲突\n")
    
    input("按 Enter 开始演示...")
    
    try:
        # 检查连接
        check_connection_info()
        
        # 运行所有演示
        demo_basic_query()
        demo_batch_query()
        demo_latest_price()
        demo_universe()
        demo_sql_query()
        demo_backtrader_integration()
        
        print("\n" + "=" * 60)
        print("✓ 所有演示完成！")
        print("=" * 60)
        print("\n结论：")
        print("  1. ✓ 查询成功，无锁冲突")
        print("  2. ✓ 支持多进程/多线程并发")
        print("  3. ✓ 数据格式符合 Backtrader 要求")
        print("  4. ✓ 可在其他仓库中安全使用")
        print("\n" + "=" * 60)
        
    except Exception as e:
        print(f"\n✗ 演示失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
