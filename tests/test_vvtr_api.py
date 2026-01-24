#!/usr/bin/env python3
"""
测试 VVTR API 获取板块信息

快速测试脚本，验证 API 是否正常工作
"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.fetcher import DataFetcher
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

def test_vvtr_api():
    """测试 VVTR API"""
    print("=" * 60)
    print("测试 VVTR API 获取板块信息")
    print("=" * 60)
    
    fetcher = DataFetcher()
    
    # 测试1: 获取少量股票信息
    print("\n【测试1】获取前5只股票信息")
    test_symbols = ["000001", "000002", "600000", "600036", "600839"]
    df = fetcher.get_stock_basic_info_vvtr(symbols=test_symbols)
    
    if not df.empty:
        print(f"✓ 成功获取 {len(df)} 只股票信息")
        print("\n示例数据:")
        cols = ['symbol', 'name', 'exchange', 'bk', 'hy', 'dy']
        print(df[cols].to_string(index=False))
        
        # 显示概念信息（可能较长）
        print(f"\n{df.iloc[0]['symbol']} 的概念板块:")
        print(df.iloc[0]['gn'])
    else:
        print("✗ 未获取到数据")
        return False
    
    # 测试2: 获取全部股票信息（可选，会比较慢）
    print("\n" + "=" * 60)
    print("【测试2】是否测试获取全部股票信息？")
    print("注意：这可能需要1-2分钟")
    choice = input("输入 y 继续，其他键跳过: ").strip().lower()
    
    if choice == 'y':
        print("\n开始获取全部股票信息...")
        df_all = fetcher.get_all_symbol_info()
        
        if not df_all.empty:
            print(f"✓ 成功获取 {len(df_all)} 只股票信息")
            
            # 统计信息
            print("\n统计信息:")
            print(f"  上海证券: {(df_all['market'] == 'SH').sum()}")
            print(f"  深圳证券: {(df_all['market'] == 'SZ').sum()}")
            print(f"  北京证券: {(df_all['market'] == 'BJ').sum()}")
            print(f"  有行业信息: {df_all['hy'].notna().sum()}")
            print(f"  有概念信息: {df_all['gn'].notna().sum()}")
            print(f"  有地域信息: {df_all['dy'].notna().sum()}")
            
            print("\n示例数据（前5只）:")
            print(df_all[cols].head().to_string(index=False))
        else:
            print("✗ 未获取到数据")
            return False
    
    print("\n" + "=" * 60)
    print("✓ 测试完成")
    print("=" * 60)
    return True


if __name__ == "__main__":
    try:
        success = test_vvtr_api()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
