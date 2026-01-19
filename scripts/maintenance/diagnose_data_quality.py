#!/usr/bin/env python3
"""
快速数据质量诊断脚本

在重建数据库之前，快速诊断当前数据的质量问题
"""
import sys
from pathlib import Path
import pandas as pd

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config import WAREHOUSE_DIR


def diagnose_data_quality():
    """诊断数据质量"""
    print("=" * 70)
    print("数据质量快速诊断")
    print("=" * 70)
    
    stock_daily_dir = WAREHOUSE_DIR / "stock_daily"
    
    if not stock_daily_dir.exists():
        print("✗ 未找到 stock_daily 数据目录")
        return
    
    # 统计信息
    total_symbols = 0
    total_records = 0
    issues = {
        'price_jump': [],  # 价格跳跃
        'duplicates': [],  # 重复数据
        'missing': [],     # 缺失值
        'logic_error': []  # 价格逻辑错误
    }
    
    # 扫描所有年份
    for year_dir in sorted(stock_daily_dir.iterdir()):
        if not year_dir.is_dir():
            continue
        
        year = year_dir.name.split('=')[1]
        print(f"\n检查 {year} 年数据...")
        
        parquet_file = year_dir / "data.parquet"
        if not parquet_file.exists():
            continue
        
        df = pd.read_parquet(parquet_file)
        print(f"  记录数: {len(df):,}")
        
        total_records += len(df)
        symbols = df['symbol'].unique()
        total_symbols += len(symbols)
        print(f"  股票数: {len(symbols):,}")
        
        # 按股票检查
        for symbol in symbols:
            df_symbol = df[df['symbol'] == symbol].copy()
            df_symbol = df_symbol.sort_values('trade_date')
            
            # 1. 检查价格跳跃
            price_change = df_symbol['close'].pct_change().abs()
            max_jump = price_change.max()
            
            if max_jump > 0.30:
                jump_idx = price_change.idxmax()
                jump_date = df_symbol.loc[jump_idx, 'trade_date']
                issues['price_jump'].append({
                    'symbol': symbol,
                    'date': jump_date,
                    'jump': max_jump,
                    'year': year
                })
            
            # 2. 检查重复
            dup_count = df_symbol.duplicated(subset=['trade_date']).sum()
            if dup_count > 0:
                issues['duplicates'].append({
                    'symbol': symbol,
                    'count': dup_count,
                    'year': year
                })
            
            # 3. 检查缺失值
            null_counts = df_symbol[['open', 'high', 'low', 'close']].isna().sum()
            if null_counts.sum() > 0:
                issues['missing'].append({
                    'symbol': symbol,
                    'nulls': null_counts.to_dict(),
                    'year': year
                })
            
            # 4. 检查价格逻辑
            if (df_symbol['high'] < df_symbol['low']).any():
                issues['logic_error'].append({
                    'symbol': symbol,
                    'error': 'high < low',
                    'year': year
                })
            
            if ((df_symbol['close'] > df_symbol['high']) | 
                (df_symbol['close'] < df_symbol['low'])).any():
                issues['logic_error'].append({
                    'symbol': symbol,
                    'error': 'close out of [low, high]',
                    'year': year
                })
    
    # 汇总报告
    print("\n" + "=" * 70)
    print("诊断报告")
    print("=" * 70)
    
    print(f"\n总体统计:")
    print(f"  总记录数: {total_records:,}")
    print(f"  总股票数: {total_symbols:,}")
    
    # 价格跳跃
    print(f"\n1. 价格跳跃检查 (>30%):")
    if issues['price_jump']:
        print(f"  ✗ 发现 {len(issues['price_jump'])} 只股票存在价格跳跃")
        print(f"\n  最严重的10只:")
        sorted_jumps = sorted(issues['price_jump'], key=lambda x: x['jump'], reverse=True)
        for item in sorted_jumps[:10]:
            print(f"    {item['symbol']} @ {item['date']}: 跳跃 {item['jump']:.1%}")
    else:
        print("  ✓ 未发现价格跳跃")
    
    # 重复数据
    print(f"\n2. 重复数据检查:")
    if issues['duplicates']:
        print(f"  ✗ 发现 {len(issues['duplicates'])} 只股票存在重复数据")
        print(f"\n  示例:")
        for item in issues['duplicates'][:5]:
            print(f"    {item['symbol']}: {item['count']} 条重复")
    else:
        print("  ✓ 未发现重复数据")
    
    # 缺失值
    print(f"\n3. 缺失值检查:")
    if issues['missing']:
        print(f"  ✗ 发现 {len(issues['missing'])} 只股票存在缺失值")
        print(f"\n  示例:")
        for item in issues['missing'][:5]:
            print(f"    {item['symbol']}: {item['nulls']}")
    else:
        print("  ✓ 未发现缺失值")
    
    # 价格逻辑错误
    print(f"\n4. 价格逻辑检查:")
    if issues['logic_error']:
        print(f"  ✗ 发现 {len(issues['logic_error'])} 只股票存在价格逻辑错误")
        print(f"\n  示例:")
        for item in issues['logic_error'][:5]:
            print(f"    {item['symbol']}: {item['error']}")
    else:
        print("  ✓ 未发现价格逻辑错误")
    
    # 总结
    print("\n" + "=" * 70)
    total_issues = sum(len(v) for v in issues.values())
    
    if total_issues == 0:
        print("✓ 数据质量良好，可以正常使用")
    else:
        print(f"✗ 发现 {total_issues} 个数据质量问题")
        print("\n建议操作:")
        print("  1. 运行数据库重建脚本（严格模式）:")
        print("     python scripts/rebuild_database.py")
        print("\n  2. 或查看详细诊断报告:")
        print("     详见 docs/rebuild_database_guide.md")
    
    print("=" * 70)
    
    return issues


if __name__ == "__main__":
    diagnose_data_quality()
