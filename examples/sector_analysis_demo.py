#!/usr/bin/env python3
"""
板块信息查询示例

演示如何使用 quant_data 的板块信息功能：
1. 查询股票的板块归属
2. 获取指定板块的成分股
3. 板块分析和筛选
"""
import sys
from pathlib import Path

# 添加项目路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from client import get_client


def example_1_get_symbol_sector_info():
    """示例1: 查询股票的板块信息"""
    print("=" * 60)
    print("示例1: 查询股票的板块信息")
    print("=" * 60)
    
    client = get_client()
    
    # 查询几只股票的板块信息
    test_symbols = ["600839", "000001", "600519", "000858"]
    
    for symbol in test_symbols:
        info = client.get_symbol_info(symbol)
        if info:
            print(f"\n股票: {symbol} - {info['name']}")
            print(f"  市场: {info['market']}")
            print(f"  行业: {info['hy_name']} ({info['hy_code']})")
            print(f"  概念: {info['gn_names']}")
            print(f"  地域: {info['dy_name']} ({info['dy_code']})")
        else:
            print(f"\n股票 {symbol}: 无信息")


def example_2_get_sector_stocks():
    """示例2: 获取指定板块的成分股"""
    print("\n" + "=" * 60)
    print("示例2: 获取指定板块的成分股")
    print("=" * 60)
    
    client = get_client()
    
    # 获取银行行业的股票
    print("\n【行业板块】银行股票:")
    bank_stocks = client.get_symbols_by_industry("银行")
    print(f"共 {len(bank_stocks)} 只: {bank_stocks[:10]}")
    
    # 获取新能源概念的股票
    print("\n【概念板块】新能源概念:")
    new_energy_stocks = client.get_symbols_by_concept("新能源")
    print(f"共 {len(new_energy_stocks)} 只: {new_energy_stocks[:10]}")
    
    # 获取浙江地区的股票
    print("\n【地域板块】浙江板块:")
    zhejiang_stocks = client.get_symbols_by_region("浙江")
    print(f"共 {len(zhejiang_stocks)} 只: {zhejiang_stocks[:10]}")


def example_3_list_all_sectors():
    """示例3: 查看所有板块列表"""
    print("\n" + "=" * 60)
    print("示例3: 查看所有板块列表")
    print("=" * 60)
    
    client = get_client()
    
    # 行业板块
    print("\n【行业板块】Top 10:")
    industries = client.get_all_industries()
    print(industries.head(10).to_string(index=False))
    
    # 概念板块
    print("\n【概念板块】Top 20:")
    concepts = client.get_all_concepts()
    print(concepts.head(20).to_string(index=False))
    
    # 地域板块
    print("\n【地域板块】Top 10:")
    regions = client.get_all_regions()
    print(regions.head(10).to_string(index=False))


def example_4_sector_stock_analysis():
    """示例4: 板块成分股分析"""
    print("\n" + "=" * 60)
    print("示例4: 板块成分股分析 - 银行股最新价格")
    print("=" * 60)
    
    client = get_client()
    
    # 获取银行股
    bank_stocks = client.get_symbols_by_industry("银行")
    
    # 获取每只股票的最新价格
    print("\n银行股最新价格:")
    print(f"{'代码':<10} {'收盘价':<10} {'成交额(亿)':<15}")
    print("-" * 40)
    
    for symbol in bank_stocks[:10]:  # 只显示前10只
        latest = client.get_latest_price(symbol)
        if latest:
            amount_yi = latest / 1e8 if latest else 0
            info = client.get_symbol_info(symbol)
            name = info['name'] if info else symbol
            
            # 获取价格数据
            price_data = client.get_price(symbol, end=None)
            if not price_data.empty:
                close = price_data['close'].iloc[-1]
                amount = price_data['amount'].iloc[-1]
                print(f"{symbol:<10} {close:<10.2f} {amount/1e8:<15.2f}")


def example_5_multi_sector_filter():
    """示例5: 多条件板块筛选"""
    print("\n" + "=" * 60)
    print("示例5: 多条件筛选 - 浙江地区 + 人工智能概念")
    print("=" * 60)
    
    client = get_client()
    
    # 获取浙江地区的股票
    zhejiang_stocks = set(client.get_symbols_by_region("浙江"))
    
    # 获取人工智能概念的股票
    ai_stocks = set(client.get_symbols_by_concept("人工智能"))
    
    # 取交集
    result_stocks = zhejiang_stocks & ai_stocks
    
    print(f"\n浙江地区股票: {len(zhejiang_stocks)} 只")
    print(f"人工智能概念: {len(ai_stocks)} 只")
    print(f"同时满足条件: {len(result_stocks)} 只")
    
    if result_stocks:
        print(f"\n符合条件的股票:")
        for symbol in sorted(result_stocks)[:10]:
            info = client.get_symbol_info(symbol)
            if info:
                print(f"  {symbol} - {info['name']}")


def example_6_sector_custom_query():
    """示例6: 自定义SQL查询板块信息"""
    print("\n" + "=" * 60)
    print("示例6: 自定义SQL查询 - 科技行业 + 高成交额")
    print("=" * 60)
    
    client = get_client()
    
    # 自定义SQL: 查询科技行业中成交额较大的股票
    sql = """
    SELECT 
        s.symbol,
        s.name,
        s.hy_name,
        d.close as latest_close,
        d.amount as latest_amount
    FROM v_symbol_info s
    JOIN v_stock_daily d ON s.symbol = d.symbol
    WHERE s.hy_name LIKE '%计算机%'
      AND d.trade_date = (SELECT MAX(trade_date) FROM v_stock_daily)
      AND d.amount > 1e8
    ORDER BY d.amount DESC
    LIMIT 10
    """
    
    result = client.query(sql)
    if not result.empty:
        print("\n计算机行业高成交额股票:")
        print(result.to_string(index=False))
    else:
        print("\n未找到符合条件的股票")


def main():
    """运行所有示例"""
    print("\n" + "=" * 60)
    print("板块信息查询示例")
    print("=" * 60)
    
    try:
        example_1_get_symbol_sector_info()
        example_2_get_sector_stocks()
        example_3_list_all_sectors()
        example_4_sector_stock_analysis()
        example_5_multi_sector_filter()
        example_6_sector_custom_query()
        
        print("\n" + "=" * 60)
        print("所有示例运行完成")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n错误: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
