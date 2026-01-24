#!/usr/bin/env python3
"""
板块排名报告生成脚本

功能：
- 生成行业、概念、地域板块排名
- 输出强趋势股列表
- 支持导出为CSV或Markdown格式
- 可发送飞书通知
"""
import sys
from pathlib import Path
from datetime import datetime
import logging
import argparse

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from client import get_client
import pandas as pd

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("SectorReport")


def generate_report(
    days: int = 5,
    adx_threshold: float = 25.0,
    adx_period: int = 14,
    adx_lookback_days: int = 365,
    output_dir: Path = None,
    format: str = 'markdown'
):
    """
    生成板块排名报告
    
    Args:
        days: 收益率统计天数
        adx_threshold: ADX阈值
        adx_period: ADX计算周期
        adx_lookback_days: ADX计算所需历史数据天数
        output_dir: 输出目录
        format: 输出格式 ('markdown' 或 'csv')
    """
    if output_dir is None:
        output_dir = PROJECT_ROOT / "reports"
    
    output_dir.mkdir(parents=True, exist_ok=True)
    
    client = get_client()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    logger.info(f"开始生成板块排名报告（最近{days}日收益率，ADX周期{adx_period}，历史数据{adx_lookback_days}天）")
    
    # 1. 行业板块排名
    logger.info("获取行业板块排名...")
    industry_ranking = client.get_industry_ranking(
        days=days, min_stocks=5, adx_threshold=adx_threshold,
        adx_period=adx_period, adx_lookback_days=adx_lookback_days
    )
    
    # 2. 概念板块排名
    logger.info("获取概念板块排名...")
    concept_ranking = client.get_concept_ranking(
        days=days, min_stocks=10, adx_threshold=adx_threshold,
        adx_period=adx_period, adx_lookback_days=adx_lookback_days
    )
    
    # 过滤掉"昨日"相关概念
    exclude_concepts = ['昨日连板', '昨日连板_含一字', '昨日涨停', '昨日涨停_含一字', '昨日触板']
    if not concept_ranking.empty:
        concept_ranking = concept_ranking[~concept_ranking['concept_name'].isin(exclude_concepts)].reset_index(drop=True)
        # 重新调整排名
        concept_ranking['rank'] = range(1, len(concept_ranking) + 1)
    
    # 3. 地域板块排名
    logger.info("获取地域板块排名...")
    region_ranking = client.get_region_ranking(
        days=days, min_stocks=5, adx_threshold=adx_threshold,
        adx_period=adx_period, adx_lookback_days=adx_lookback_days
    )
    
    # 生成报告
    if format == 'markdown':
        report_path = output_dir / f"sector_report_{timestamp}.md"
        generate_markdown_report(
            report_path, days, industry_ranking, concept_ranking, region_ranking, 
            adx_threshold, adx_period, adx_lookback_days
        )
    else:
        # 导出CSV
        if not industry_ranking.empty:
            csv_path = output_dir / f"industry_ranking_{timestamp}.csv"
            # 移除 strong_stocks 列（不适合CSV）
            export_df = industry_ranking.drop(columns=['strong_stocks'])
            export_df.to_csv(csv_path, index=False, encoding='utf-8-sig')
            logger.info(f"行业排名已导出: {csv_path}")
        
        if not concept_ranking.empty:
            csv_path = output_dir / f"concept_ranking_{timestamp}.csv"
            export_df = concept_ranking.drop(columns=['strong_stocks'])
            export_df.to_csv(csv_path, index=False, encoding='utf-8-sig')
            logger.info(f"概念排名已导出: {csv_path}")
        
        if not region_ranking.empty:
            csv_path = output_dir / f"region_ranking_{timestamp}.csv"
            export_df = region_ranking.drop(columns=['strong_stocks'])
            export_df.to_csv(csv_path, index=False, encoding='utf-8-sig')
            logger.info(f"地域排名已导出: {csv_path}")
    
    return {
        'industry': industry_ranking,
        'concept': concept_ranking,
        'region': region_ranking
    }


def generate_markdown_report(
    report_path: Path,
    days: int,
    industry_ranking: pd.DataFrame,
    concept_ranking: pd.DataFrame,
    region_ranking: pd.DataFrame,
    adx_threshold: float,
    adx_period: int,
    adx_lookback_days: int
):
    """生成Markdown格式报告"""
    
    with open(report_path, 'w', encoding='utf-8') as f:
        # 标题
        f.write(f"# 板块排名报告\n\n")
        f.write(f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write(f"**统计周期**: 最近 {days} 日\n\n")
        f.write(f"**ADX阈值**: {adx_threshold}\n\n")
        f.write(f"**ADX周期**: {adx_period}\n\n")
        f.write(f"**ADX历史数据**: {adx_lookback_days} 天\n\n")
        f.write("---\n\n")
        
        # 行业板块排名
        f.write("## 一、行业板块排名\n\n")
        if not industry_ranking.empty:
            f.write(f"共 {len(industry_ranking)} 个行业板块\n\n")
            f.write("### Top 10 强势行业\n\n")
            f.write("| 排名 | 行业 | 股票数 | 平均收益(%) | 强趋势股数 |\n")
            f.write("|------|------|--------|------------|------------|\n")
            
            for _, row in industry_ranking.head(10).iterrows():
                f.write(f"| {row['rank']} | {row['hy_name']} | {row['stock_count']} | "
                       f"{row['avg_return']:.2f} | {row['strong_trend_count']} |\n")
            
            # 详细展示前3名的强趋势股
            f.write("\n### 强势行业详情\n\n")
            for _, row in industry_ranking.head(3).iterrows():
                if row['strong_trend_count'] > 0:
                    f.write(f"#### {row['rank']}. {row['hy_name']}\n\n")
                    f.write(f"- **平均收益**: {row['avg_return']:.2f}%\n")
                    f.write(f"- **强趋势股数量**: {row['strong_trend_count']}\n\n")
                    
                    if row['strong_stocks']:
                        f.write("**强趋势股列表**:\n\n")
                        f.write("| 代码 | 收益率(%) | ADX |\n")
                        f.write("|------|----------|-----|\n")
                        for stock in row['strong_stocks'][:5]:
                            f.write(f"| {stock['symbol']} | {stock['return']:.2f} | {stock['adx']:.2f} |\n")
                        f.write("\n")
        else:
            f.write("暂无数据\n\n")
        
        # 概念板块排名
        f.write("---\n\n")
        f.write("## 二、概念板块排名\n\n")
        if not concept_ranking.empty:
            f.write(f"共 {len(concept_ranking)} 个概念板块\n\n")
            f.write("### Top 20 热门概念\n\n")
            f.write("| 排名 | 概念 | 股票数 | 平均收益(%) | 强趋势股数 |\n")
            f.write("|------|------|--------|------------|------------|\n")
            
            for _, row in concept_ranking.head(20).iterrows():
                f.write(f"| {row['rank']} | {row['concept_name']} | {row['stock_count']} | "
                       f"{row['avg_return']:.2f} | {row['strong_trend_count']} |\n")
            
            f.write("\n")
        else:
            f.write("暂无数据\n\n")
        
        # 地域板块排名
        f.write("---\n\n")
        f.write("## 三、地域板块排名\n\n")
        if not region_ranking.empty:
            f.write(f"共 {len(region_ranking)} 个地域板块\n\n")
            f.write("### Top 10 强势地域\n\n")
            f.write("| 排名 | 地域 | 股票数 | 平均收益(%) | 强趋势股数 |\n")
            f.write("|------|------|--------|------------|------------|\n")
            
            for _, row in region_ranking.head(10).iterrows():
                f.write(f"| {row['rank']} | {row['dy_name']} | {row['stock_count']} | "
                       f"{row['avg_return']:.2f} | {row['strong_trend_count']} |\n")
            
            f.write("\n")
        else:
            f.write("暂无数据\n\n")
        
        # 总结
        f.write("---\n\n")
        f.write("## 四、市场总结\n\n")
        
        if not industry_ranking.empty:
            strongest = industry_ranking.iloc[0]
            f.write(f"- **最强行业**: {strongest['hy_name']} ({strongest['avg_return']:.2f}%)\n")
        
        if not concept_ranking.empty:
            hottest = concept_ranking.iloc[0]
            f.write(f"- **最热概念**: {hottest['concept_name']} ({hottest['avg_return']:.2f}%)\n")
        
        if not region_ranking.empty:
            strongest_region = region_ranking.iloc[0]
            f.write(f"- **最强地域**: {strongest_region['dy_name']} ({strongest_region['avg_return']:.2f}%)\n")
        
        # 统计强趋势股
        if not industry_ranking.empty:
            total_strong = industry_ranking['strong_trend_count'].sum()
            f.write(f"- **行业强趋势股总数**: {total_strong}\n")
        
        f.write("\n---\n\n")
        f.write("*本报告由 quant_data 自动生成*\n")
    
    logger.info(f"报告已生成: {report_path}")


def send_feishu_notification(report_data: dict, days: int):
    """发送飞书通知"""
    try:
        from services.feishu_sync import FeishuBot
        
        bot = FeishuBot()
        
        # 构建消息
        message = f"📊 板块排名报告（最近{days}日）\n\n"
        
        # 行业板块
        if not report_data['industry'].empty:
            top_industry = report_data['industry'].iloc[0]
            message += f"🏆 最强行业: {top_industry['hy_name']}\n"
            message += f"   平均收益: {top_industry['avg_return']:.2f}%\n"
            message += f"   强趋势股: {top_industry['strong_trend_count']} 只\n\n"
        
        # 概念板块
        if not report_data['concept'].empty:
            top_concept = report_data['concept'].iloc[0]
            message += f"🔥 最热概念: {top_concept['concept_name']}\n"
            message += f"   平均收益: {top_concept['avg_return']:.2f}%\n"
            message += f"   强趋势股: {top_concept['strong_trend_count']} 只\n\n"
        
        # 地域板块
        if not report_data['region'].empty:
            top_region = report_data['region'].iloc[0]
            message += f"📍 最强地域: {top_region['dy_name']}\n"
            message += f"   平均收益: {top_region['avg_return']:.2f}%\n"
        
        bot.send_message(message)
        logger.info("飞书通知已发送")
        
    except Exception as e:
        logger.warning(f"飞书通知发送失败: {e}")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="生成板块排名报告")
    parser.add_argument("--days", type=int, default=5, help="收益率统计天数（默认5）")
    parser.add_argument("--adx", type=float, default=25.0, help="ADX阈值（默认25）")
    parser.add_argument("--adx-period", type=int, default=14, help="ADX计算周期（默认14）")
    parser.add_argument("--adx-lookback", type=int, default=365, help="ADX历史数据天数（默认365）")
    parser.add_argument("--format", choices=['markdown', 'csv'], default='markdown', 
                       help="输出格式（默认markdown）")
    parser.add_argument("--output", type=str, help="输出目录")
    parser.add_argument("--notify", action="store_true", help="发送飞书通知")
    
    args = parser.parse_args()
    
    try:
        logger.info("=" * 60)
        logger.info("板块排名报告生成")
        logger.info("=" * 60)
        
        # 生成报告
        output_dir = Path(args.output) if args.output else None
        report_data = generate_report(
            days=args.days,
            adx_threshold=args.adx,
            adx_period=args.adx_period,
            adx_lookback_days=args.adx_lookback,
            output_dir=output_dir,
            format=args.format
        )
        
        # 发送通知
        if args.notify:
            send_feishu_notification(report_data, args.days)
        
        logger.info("=" * 60)
        logger.info("✓ 报告生成完成")
        logger.info("=" * 60)
        
    except Exception as e:
        logger.error(f"报告生成失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
