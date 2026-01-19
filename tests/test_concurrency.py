#!/usr/bin/env python3
"""
并发查询测试脚本

验证：
1. 只读模式是否生效
2. 多进程/多线程并发查询
3. Streamlit 运行时的查询
"""
import sys
from pathlib import Path
import time
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
import logging

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("ConcurrencyTest")


def test_readonly_mode():
    """测试1：验证只读模式"""
    logger.info("=" * 60)
    logger.info("测试1：验证只读模式")
    logger.info("=" * 60)
    
    try:
        from client import get_client
        
        client = get_client()
        
        # 检查是否只读
        is_readonly = client.ds.storage.read_only
        logger.info(f"客户端只读模式: {is_readonly}")
        
        if is_readonly:
            logger.info("✓ 只读模式已生效")
        else:
            logger.warning("✗ 只读模式未生效，可能导致锁冲突")
        
        # 测试查询
        df = client.get_price("600839", "20260101", "20260118")
        logger.info(f"✓ 查询成功: {len(df)} 条记录")
        
        return True
        
    except Exception as e:
        logger.error(f"✗ 测试失败: {e}")
        return False


def query_worker(worker_id: int, symbol: str = "600839") -> dict:
    """并发查询工作函数"""
    try:
        from client import get_client
        
        start = time.time()
        client = get_client()
        df = client.get_price(symbol, "20260101", "20260118")
        elapsed = time.time() - start
        
        return {
            "worker_id": worker_id,
            "success": True,
            "rows": len(df),
            "elapsed": elapsed,
            "error": None
        }
    except Exception as e:
        return {
            "worker_id": worker_id,
            "success": False,
            "rows": 0,
            "elapsed": 0,
            "error": str(e)
        }


def test_multithread_query(num_threads: int = 5):
    """测试2：多线程并发查询"""
    logger.info("=" * 60)
    logger.info(f"测试2：多线程并发查询 ({num_threads} 个线程)")
    logger.info("=" * 60)
    
    start = time.time()
    
    with ThreadPoolExecutor(max_workers=num_threads) as executor:
        futures = [executor.submit(query_worker, i) for i in range(num_threads)]
        results = [f.result() for f in futures]
    
    elapsed = time.time() - start
    
    # 统计结果
    success_count = sum(1 for r in results if r["success"])
    total_rows = sum(r["rows"] for r in results)
    avg_time = sum(r["elapsed"] for r in results) / len(results)
    
    logger.info(f"完成: {success_count}/{num_threads} 个线程成功")
    logger.info(f"总记录: {total_rows} 条")
    logger.info(f"平均耗时: {avg_time:.2f}s")
    logger.info(f"总耗时: {elapsed:.2f}s")
    
    # 显示失败的线程
    for result in results:
        if not result["success"]:
            logger.error(f"线程 {result['worker_id']} 失败: {result['error']}")
    
    if success_count == num_threads:
        logger.info("✓ 多线程测试通过")
        return True
    else:
        logger.warning(f"✗ 多线程测试部分失败 ({success_count}/{num_threads})")
        return False


def test_multiprocess_query(num_processes: int = 3):
    """测试3：多进程并发查询"""
    logger.info("=" * 60)
    logger.info(f"测试3：多进程并发查询 ({num_processes} 个进程)")
    logger.info("=" * 60)
    
    start = time.time()
    
    with ProcessPoolExecutor(max_workers=num_processes) as executor:
        futures = [executor.submit(query_worker, i) for i in range(num_processes)]
        results = [f.result() for f in futures]
    
    elapsed = time.time() - start
    
    # 统计结果
    success_count = sum(1 for r in results if r["success"])
    total_rows = sum(r["rows"] for r in results)
    
    logger.info(f"完成: {success_count}/{num_processes} 个进程成功")
    logger.info(f"总记录: {total_rows} 条")
    logger.info(f"总耗时: {elapsed:.2f}s")
    
    # 显示失败的进程
    for result in results:
        if not result["success"]:
            logger.error(f"进程 {result['worker_id']} 失败: {result['error']}")
    
    if success_count == num_processes:
        logger.info("✓ 多进程测试通过")
        return True
    else:
        logger.warning(f"✗ 多进程测试部分失败 ({success_count}/{num_processes})")
        return False


def test_batch_symbols(symbols: list = None):
    """测试4：批量查询不同股票"""
    if symbols is None:
        symbols = ["600839", "600036", "600519", "000001", "000002"]
    
    logger.info("=" * 60)
    logger.info(f"测试4：批量查询 {len(symbols)} 只股票")
    logger.info("=" * 60)
    
    start = time.time()
    
    with ThreadPoolExecutor(max_workers=len(symbols)) as executor:
        futures = {
            executor.submit(query_worker, i, sym): sym 
            for i, sym in enumerate(symbols)
        }
        results = {futures[f]: f.result() for f in futures}
    
    elapsed = time.time() - start
    
    # 显示结果
    for symbol, result in results.items():
        if result["success"]:
            logger.info(f"  {symbol}: {result['rows']} 条, 耗时 {result['elapsed']:.2f}s")
        else:
            logger.error(f"  {symbol}: 失败 - {result['error']}")
    
    success_count = sum(1 for r in results.values() if r["success"])
    logger.info(f"完成: {success_count}/{len(symbols)} 只股票")
    logger.info(f"总耗时: {elapsed:.2f}s")
    
    if success_count == len(symbols):
        logger.info("✓ 批量查询测试通过")
        return True
    else:
        logger.warning(f"✗ 批量查询测试部分失败 ({success_count}/{len(symbols)})")
        return False


def test_lock_detection():
    """测试5：检测数据库锁状态"""
    logger.info("=" * 60)
    logger.info("测试5：检测数据库锁状态")
    logger.info("=" * 60)
    
    try:
        import psutil
        from config import DUCKDB_PATH
        
        db_path = str(DUCKDB_PATH)
        lock_count = 0
        
        for proc in psutil.process_iter(['pid', 'name', 'open_files']):
            try:
                for file in proc.info['open_files'] or []:
                    if db_path in file.path:
                        logger.info(f"进程 {proc.info['pid']} ({proc.info['name']}) 持有连接")
                        lock_count += 1
            except:
                pass
        
        if lock_count == 0:
            logger.info("✓ 当前无进程持有数据库锁")
        else:
            logger.info(f"当前有 {lock_count} 个进程持有连接")
        
        return True
        
    except ImportError:
        logger.warning("psutil 未安装，跳过锁检测（pip install psutil）")
        return True
    except Exception as e:
        logger.error(f"锁检测失败: {e}")
        return False


def main():
    """运行所有测试"""
    import argparse
    
    parser = argparse.ArgumentParser(description="并发查询测试")
    parser.add_argument("--test", choices=["all", "readonly", "multithread", "multiprocess", "batch", "lock"],
                       default="all", help="测试类型")
    parser.add_argument("--threads", type=int, default=5, help="线程数")
    parser.add_argument("--processes", type=int, default=3, help="进程数")
    
    args = parser.parse_args()
    
    results = {}
    
    if args.test in ["all", "readonly"]:
        results["readonly"] = test_readonly_mode()
    
    if args.test in ["all", "multithread"]:
        results["multithread"] = test_multithread_query(args.threads)
    
    if args.test in ["all", "multiprocess"]:
        results["multiprocess"] = test_multiprocess_query(args.processes)
    
    if args.test in ["all", "batch"]:
        results["batch"] = test_batch_symbols()
    
    if args.test in ["all", "lock"]:
        results["lock"] = test_lock_detection()
    
    # 总结
    logger.info("=" * 60)
    logger.info("测试总结")
    logger.info("=" * 60)
    
    for test_name, passed in results.items():
        status = "✓ 通过" if passed else "✗ 失败"
        logger.info(f"  {test_name}: {status}")
    
    all_passed = all(results.values())
    if all_passed:
        logger.info("\n✓ 所有测试通过！")
    else:
        logger.warning("\n✗ 部分测试失败，请检查配置")
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
