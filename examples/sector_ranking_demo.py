#!/usr/bin/env python3
"""
板块排名统计示例

展示如何使用板块排名功能：
1. 行业板块排名
2. 概念板块排名
3. 地域板块排名
4. 每个板块内的ADX强趋势股
"""
import sys
from pathlib import Path

# 添加项目路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from client import get_client
import pandas as pd

# 设置pandas显示选项
pd.set_option('display.max_columns', None)
pd.set_option('display.width', 200)
pd.set_option('display.max_colwidth', 50)


def example_1_industry_ranking():
    """示例1: 行业板块排名"""
    print("=" * 80)
    print("示例1: 行业板块排名（最近5日）")
    print("=" * 80)
    
    client = get_client()
    
    # 获取行业板块排名
    ranking = client.get_industry_ranking(days=5, min_stocks=5, adx_threshold=25.0)
    
    if not ranking.empty:
        print(f"\n共 {len(ranking)} 个行业板块")
        print("\nTop 10 强势行业:")
        
        # 显示前10名（不含强趋势股列表）
        display_cols = ['rank', 'hy_name', 'stock_count', 'avg_return', 'strong_trend_count']
        print(ranking[display_cols].head(10).to_string(index=False))
        
        # 详细展示第1名
        if len(ranking) > 0:
            top = ranking.iloc[0]
            print(f"\n{'='*80}")
            print(f"第1名详情: {top['hy_name']}")
            print(f"{'='*80}")
            print(f"股票数量: {top['stock_count']}")
            print(f"平均收益: {top['avg_return']:.2f}%")
            print(f"强趋势股数量: {top['strong_trend_count']}")
            
            if top['strong_stocks']:
                print(f"\n强趋势股（ADX>25）:")
                print(f"{'代码':<10} {'收益率':<10} {'ADX':<10}")
                print("-" * 35)
                for stock in top['strong_stocks'][:5]:
                    print(f"{stock['symbol']:<10} {stock['return']:>8.2f}% {stock['adx']:>8.2f}")
    else:
        print("\n未获取到排名数据")


def example_2_concept_ranking():
    """示例2: 概念板块排名"""
    print("\n" + "=" * 80)
    print("示例2: 概念板块排名（最近3日）")
    print("=" * 80)
    
    client = get_client()
    
    # 获取概念板块排名（最近3日，至少20只股票）
    ranking = client.get_concept_ranking(days=3, min_stocks=20, adx_threshold=25.0)
    
    if not ranking.empty:
        print(f"\n共 {len(ranking)} 个概念板块")
        print("\nTop 20 热门概念:")
        
        # 显示前20名
        display_cols = ['rank', 'concept_name', 'stock_count', 'avg_return', 'strong_trend_count']
        print(ranking[display_cols].head(20).to_string(index=False))
        
        # 显示涨幅最大的概念
        if len(ranking) > 0:
            top = ranking.iloc[0]
            print(f"\n{'='*80}")
            print(f"涨幅最大概念: {top['concept_name']}")
            print(f"{'='*80}")
            print(f"平均收益: {top['avg_return']:.2f}%")
            print(f"强趋势股: {top['strong_trend_count']} 只")
    else:
        print("\n未获取到排名数据")


def example_3_region_ranking():
    """示例3: 地域板块排名"""
    print("\n" + "=" * 80)
    print("示例3: 地域板块排名（最近5日）")
    print("=" * 80)
    
    client = get_client()
    
    # 获取地域板块排名
    ranking = client.get_region_ranking(days=5, min_stocks=10, adx_threshold=25.0)
    
    if not ranking.empty:
        print(f"\n共 {len(ranking)} 个地域板块")
        print("\nTop 10 强势地域:")
        
        # 显示前10名
        display_cols = ['rank', 'dy_name', 'stock_count', 'avg_return', 'strong_trend_count']
        print(ranking[display_cols].head(10).to_string(index=False))
        
        # 对比头部和尾部
        if len(ranking) >= 3:
            print(f"\n{'='*80}")
            print("最强地域 vs 最弱地域")
            print(f"{'='*80}")
            
            strongest = ranking.iloc[0]
            weakest = ranking.iloc[-1]
            
            print(f"\n最强: {strongest['dy_name']}")
            print(f"  平均收益: {strongest['avg_return']:.2f}%")
            print(f"  强趋势股: {strongest['strong_trend_count']} 只")
            
            print(f"\n最弱: {weakest['dy_name']}")
            print(f"  平均收益: {weakest['avg_return']:.2f}%")
            print(f"  强趋势股: {weakest['strong_trend_count']} 只")
    else:
        print("\n未获取到排名数据")


def example_4_compare_sectors():
    """示例4: 对比不同周期的板块表现"""
    print("\n" + "=" * 80)
    print("示例4: 对比不同周期的行业板块表现")
    print("=" * 80)
    
    client = get_client()
    
    # 获取不同周期的排名
    periods = [3, 5, 10]
    results = {}
    
    for days in periods:
        ranking = client.get_industry_ranking(days=days, min_stocks=5)
        if not ranking.empty:
            results[f'{days}日'] = ranking
    
    if results:
        print("\n各周期Top 5行业对比:")
        print(f"{'排名':<6}", end='')
        for period in results.keys():
            print(f"{period:<25}", end='')
        print()
        print("-" * 80)
        
        for i in range(5):
            print(f"{i+1:<6}", end='')
            for period, df in results.items():
                if i < len(df):
                    row = df.iloc[i]
                    print(f"{row['hy_name'][:10]:<15}({row['avg_return']:>5.1f}%)", end='')
                else:
                    print(f"{'':25}", end='')
            print()


def example_5_strong_trend_analysis():
    """示例5: 强趋势股分析"""
    print("\n" + "=" * 80)
    print("示例5: 各板块强趋势股统计")
    print("=" * 80)
    
    client = get_client()
    
    # 获取行业排名
    ranking = client.get_industry_ranking(days=5, min_stocks=5, adx_threshold=25.0)
    
    if not ranking.empty:
        # 统计强趋势股数量
        total_strong = ranking['strong_trend_count'].sum()
        sectors_with_strong = (ranking['strong_trend_count'] > 0).sum()
        
        print(f"\n总览:")
        print(f"  总行业数: {len(ranking)}")
        print(f"  有强趋势股的行业: {sectors_with_strong}")
        print(f"  强趋势股总数: {total_strong}")
        
        # 显示强趋势股最多的行业
        print(f"\n强趋势股最多的行业 Top 5:")
        top_strong = ranking.nlargest(5, 'strong_trend_count')
        
        for _, row in top_strong.iterrows():
            if row['strong_trend_count'] > 0:
                print(f"\n{row['hy_name']} - {row['strong_trend_count']}只强趋势股")
                print(f"  平均收益: {row['avg_return']:.2f}%")
                
                # 显示该行业的强趋势股
                if row['strong_stocks']:
                    print(f"  {'代码':<10} {'收益':<10} {'ADX':<10}")
                    for stock in row['strong_stocks'][:3]:
                        print(f"  {stock['symbol']:<10} {stock['return']:>7.2f}% {stock['adx']:>7.2f}")


def example_6_trading_signals():
    """示例6: 基于板块排名的交易信号"""
    print("\n" + "=" * 80)
    print("示例6: 交易信号生成")
    print("=" * 80)
    
    client = get_client()
    
    # 获取行业排名
    ranking = client.get_industry_ranking(days=5, min_stocks=5, adx_threshold=25.0)
    
    if not ranking.empty:
        print("\n【做多信号】选择条件:")
        print("  1. 行业平均收益 > 3%")
        print("  2. 至少有2只强趋势股")
        print("  3. 股票ADX > 25")
        
        # 筛选做多信号
        long_sectors = ranking[
            (ranking['avg_return'] > 3) & 
            (ranking['strong_trend_count'] >= 2)
        ]
        
        if not long_sectors.empty:
            print(f"\n符合条件的行业: {len(long_sectors)} 个")
            
            for _, sector in long_sectors.head(3).iterrows():
                print(f"\n【{sector['hy_name']}】")
                print(f"  排名: {sector['rank']}")
                print(f"  平均收益: {sector['avg_return']:.2f}%")
                print(f"  推荐股票:")
                
                if sector['strong_stocks']:
                    for stock in sector['strong_stocks'][:3]:
                        info = client.get_symbol_info(stock['symbol'])
                        name = info['name'] if info else stock['symbol']
                        print(f"    {stock['symbol']} {name:10s} - 收益:{stock['return']:>6.2f}% ADX:{stock['adx']:>6.2f}")
        else:
            print("\n暂无符合条件的做多信号")


def main():
    """运行所有示例"""
    print("\n" + "=" * 80)
    print("板块排名统计示例")
    print("=" * 80)
    
    try:
        example_1_industry_ranking()
        example_2_concept_ranking()
        example_3_region_ranking()
        example_4_compare_sectors()
        example_5_strong_trend_analysis()
        example_6_trading_signals()
        
        print("\n" + "=" * 80)
        print("所有示例运行完成")
        print("=" * 80)
        print("\n提示:")
        print("  - 板块排名基于最近N日的平均收益率")
        print("  - 强趋势股指ADX>25的股票")
        print("  - 可以调整参数以适应不同的交易策略")
        
    except Exception as e:
        print(f"\n错误: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
