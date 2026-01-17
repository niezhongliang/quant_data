"""
飞书消息推送模块
支持两种方式：
1. 自建应用（app_id + app_secret）- 发送个人消息
2. Webhook 机器人（需升级权限）- 发送群消息
"""
from pathlib import Path
import sys
import logging
import time
from typing import Optional, List, Dict, Any
import requests

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config import FEISHU_CONFIG

logger = logging.getLogger(__name__)


class FeishuBot:
    """
    飞书消息推送客户端
    
    支持两种认证方式：
    1. 自建应用（推荐）：使用 app_id + app_secret，可发送个人消息
    2. Webhook 机器人：使用 webhook_url，发送群消息（需升级权限）
    
    使用方法：
    
    # 方式1: 自建应用（发送个人消息）
    bot = FeishuBot(app_id="cli_xxx", app_secret="xxx")
    bot.send_to_user(user_id="ou_xxx", text="消息")
    
    # 方式2: Webhook（发送群消息，需升级权限）
    bot = FeishuBot(webhook_url="https://...")
    bot.send_text("消息")
    """
    
    def __init__(
        self,
        app_id: Optional[str] = None,
        app_secret: Optional[str] = None,
        webhook_url: Optional[str] = None,
        user_id: Optional[str] = None
    ):
        """
        初始化飞书客户端
        
        Args:
            app_id: 应用 ID
            app_secret: 应用密钥
            webhook_url: Webhook 地址（备用）
            user_id: 默认接收消息的用户 ID（open_id 或 user_id）
        """
        self.app_id = app_id or FEISHU_CONFIG.get("app_id", "")
        self.app_secret = app_secret or FEISHU_CONFIG.get("app_secret", "")
        self.webhook_url = webhook_url or FEISHU_CONFIG.get("webhook_url", "")
        self.user_id = user_id or FEISHU_CONFIG.get("user_id", "")
        
        self._access_token = None
        self._token_expire = 0
        
        # 判断使用哪种方式
        if self.app_id and self.app_secret:
            self.mode = "app"
            logger.info("飞书客户端已初始化（应用模式）")
        elif self.webhook_url:
            self.mode = "webhook"
            logger.info("飞书客户端已初始化（Webhook模式）")
        else:
            self.mode = None
            logger.warning("飞书未配置，消息发送功能将不可用")
    
    # ==================== 认证 ====================
    
    def _get_access_token(self) -> str:
        """
        获取 tenant_access_token（应用模式）
        """
        if self.mode != "app":
            raise ValueError("应用模式未启用，请配置 app_id 和 app_secret")
        
        # 检查缓存的 token 是否有效
        if self._access_token and time.time() < self._token_expire - 60:
            return self._access_token
        
        url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
        payload = {
            "app_id": self.app_id,
            "app_secret": self.app_secret
        }
        
        try:
            resp = requests.post(url, json=payload, timeout=10)
            data = resp.json()
            
            if data.get("code") != 0:
                raise Exception(f"获取 access_token 失败: {data}")
            
            self._access_token = data["tenant_access_token"]
            self._token_expire = time.time() + data.get("expire", 7200)
            
            logger.info("access_token 获取成功")
            return self._access_token
            
        except Exception as e:
            logger.error(f"飞书认证失败: {e}")
            raise
    
    def _get_headers(self) -> Dict[str, str]:
        """获取带认证的请求头"""
        return {
            "Authorization": f"Bearer {self._get_access_token()}",
            "Content-Type": "application/json; charset=utf-8"
        }
    
    # ==================== 个人消息发送（应用模式）====================
    
    def send_to_user(
        self,
        user_id: Optional[str] = None,
        text: Optional[str] = None,
        card: Optional[Dict] = None,
        id_type: str = "open_id"
    ) -> bool:
        """
        发送消息给个人用户（应用模式）
        
        Args:
            user_id: 用户 ID，为 None 时使用默认用户
            text: 文本消息内容
            card: 卡片消息内容（dict格式）
            id_type: ID 类型
                - "open_id": 应用级别的用户ID（格式: ou_xxxxx）
                - "user_id": 企业内部的用户ID（格式: 数字或字符串）
                - "union_id": 统一的用户ID
            
        Returns:
            发送是否成功
            
        Example:
            bot = FeishuBot(app_id="xxx", app_secret="xxx")
            
            # 使用 open_id（推荐）
            bot.send_to_user(user_id="ou_xxx", text="消息", id_type="open_id")
            
            # 使用企业内部 user_id
            bot.send_to_user(user_id="6791735771255554049", text="消息", id_type="user_id")
        """
        if self.mode != "app":
            logger.warning("应用模式未启用，无法发送个人消息")
            return False
        
        user_id = user_id or self.user_id
        if not user_id:
            logger.error("未指定接收者 user_id")
            return False
        
        url = "https://open.feishu.cn/open-apis/im/v1/messages"
        params = {"receive_id_type": id_type}
        
        # 构建消息内容
        if card:
            msg_type = "interactive"
            content = card
        elif text:
            msg_type = "text"
            content = {"text": text}
        else:
            logger.error("必须提供 text 或 card 参数")
            return False
        
        payload = {
            "receive_id": user_id,
            "msg_type": msg_type,
            "content": requests.compat.json.dumps(content)
        }
        
        try:
            resp = requests.post(
                url,
                headers=self._get_headers(),
                params=params,
                json=payload,
                timeout=10
            )
            data = resp.json()
            
            if data.get("code") == 0:
                logger.info(f"消息发送成功: {user_id}")
                return True
            else:
                logger.error(f"消息发送失败: {data}")
                return False
                
        except Exception as e:
            logger.error(f"发送消息异常: {e}")
            return False
    
    # ==================== 便捷方法（智能选择模式）====================
    
    def send_text(self, text: str, user_id: Optional[str] = None) -> bool:
        """
        发送文本消息（智能选择模式）
        
        Args:
            text: 消息内容
            user_id: 接收者 ID（应用模式下使用）
            
        Returns:
            发送是否成功
            
        Example:
            # 应用模式
            bot = FeishuBot(app_id="xxx", app_secret="xxx")
            bot.send_text("数据更新完成", user_id="ou_xxx")
            
            # Webhook 模式
            bot = FeishuBot(webhook_url="https://...")
            bot.send_text("数据更新完成")
        """
        if self.mode == "app":
            # 自动检测 ID 类型
            id_type = "open_id" if user_id and user_id.startswith("ou_") else "user_id"
            return self.send_to_user(user_id=user_id, text=text, id_type=id_type)
        elif self.mode == "webhook":
            return self._send_webhook_text(text)
        else:
            logger.warning("飞书未配置，无法发送消息")
            return False
    
    def _send_webhook_text(self, text: str) -> bool:
        """通过 Webhook 发送文本消息（内部方法）"""
        payload = {
            "msg_type": "text",
            "content": {"text": text}
        }
        
        try:
            resp = requests.post(self.webhook_url, json=payload, timeout=10)
            if resp.status_code == 200:
                logger.info(f"Webhook 消息发送成功: {text[:50]}...")
                return True
            else:
                logger.error(f"Webhook 消息发送失败: HTTP {resp.status_code}")
                return False
        except Exception as e:
            logger.error(f"发送消息失败: {e}")
            return False
    
    def send_card(
        self,
        title: str,
        content: str,
        color: str = "blue",
        user_id: Optional[str] = None
    ) -> bool:
        """
        发送富文本卡片消息（智能选择模式）
        
        Args:
            title: 卡片标题
            content: 卡片内容（支持 Markdown）
            color: 卡片颜色主题 (blue/green/red/orange/grey)
            user_id: 接收者 ID（应用模式下使用）
            
        Returns:
            发送是否成功
            
        Example:
            bot = FeishuBot(app_id="xxx", app_secret="xxx")
            bot.send_card(
                title="📊 数据更新报告",
                content="**A股**: 5000只\\n**ETF**: 10只",
                color="green",
                user_id="ou_xxx"
            )
        """
        card_data = {
            "header": {
                "title": {"tag": "plain_text", "content": title},
                "template": color
            },
            "elements": [
                {
                    "tag": "markdown",
                    "content": content
                }
            ]
        }
        
        if self.mode == "app":
            # 自动检测 ID 类型
            id_type = "open_id" if user_id and user_id.startswith("ou_") else "user_id"
            return self.send_to_user(user_id=user_id, card=card_data, id_type=id_type)
        elif self.mode == "webhook":
            return self._send_webhook_card(card_data)
        else:
            logger.warning("飞书未配置，无法发送消息")
            return False
    
    def _send_webhook_card(self, card: Dict) -> bool:
        """通过 Webhook 发送卡片消息（内部方法）"""
        payload = {
            "msg_type": "interactive",
            "card": card
        }
        
        try:
            resp = requests.post(self.webhook_url, json=payload, timeout=10)
            if resp.status_code == 200:
                logger.info("Webhook 卡片发送成功")
                return True
            else:
                logger.error(f"Webhook 卡片发送失败: HTTP {resp.status_code}")
                return False
        except Exception as e:
            logger.error(f"发送卡片失败: {e}")
            return False
    
    def send_signals(
        self,
        signals: List[Dict[str, Any]],
        title: str = "📈 策略信号通知",
        user_id: Optional[str] = None
    ) -> bool:
        """
        发送策略信号卡片
        
        Args:
            signals: 信号列表
                [
                    {
                        "symbol": "000001",
                        "signal": "BUY",
                        "price": 10.5,
                        "reason": "突破MA20"
                    },
                    ...
                ]
            title: 卡片标题
            
        Returns:
            发送是否成功
            
        Example:
            bot = FeishuBot()
            signals = [
                {"symbol": "000001", "signal": "BUY", "price": 10.5, "reason": "突破MA20"},
                {"symbol": "600000", "signal": "SELL", "price": 15.2, "reason": "跌破支撑"}
            ]
            bot.send_signals(signals)
        """
        if not signals:
            return self.send_text(f"{title}\n暂无信号")
        
        lines = []
        for s in signals[:20]:  # 限制最多20条，避免消息过长
            symbol = s.get("symbol", "")
            signal = s.get("signal", "")
            price = s.get("price", 0)
            reason = s.get("reason", "")
            
            emoji = "🟢" if signal == "BUY" else "🔴" if signal == "SELL" else "⚪"
            lines.append(f"{emoji} **{symbol}** | {signal} | {price:.2f} | {reason}")
        
        content = "\n".join(lines)
        return self.send_card(title, content, color="blue", user_id=user_id)
    
    def send_market_summary(self, stats: Dict[str, Any], user_id: Optional[str] = None) -> bool:
        """
        发送市场概览
        
        Args:
            stats: 市场统计数据
                {
                    "trade_date": "2025-01-17",
                    "total_stocks": 5000,
                    "up_count": 2800,
                    "down_count": 2100,
                    "total_amount": 800000000000
                }
                
        Returns:
            发送是否成功
            
        Example:
            bot = FeishuBot()
            stats = {
                "trade_date": "2025-01-17",
                "up_count": 2800,
                "down_count": 2100,
                "total_amount": 800000000000
            }
            bot.send_market_summary(stats)
        """
        content = f"""
**📅 日期**: {stats.get('trade_date', 'N/A')}
**📈 上涨**: {stats.get('up_count', 0)} 家
**📉 下跌**: {stats.get('down_count', 0)} 家
**💰 总成交额**: {stats.get('total_amount', 0)/1e8:.2f} 亿
"""
        return self.send_card("📊 市场概览", content.strip(), color="green", user_id=user_id)
    
    def send_update_notification(
        self,
        stock_count: int = 0,
        etf_count: int = 0,
        success: bool = True,
        user_id: Optional[str] = None
    ) -> bool:
        """
        发送数据更新通知
        
        Args:
            stock_count: 更新的股票数量
            etf_count: 更新的 ETF 数量
            success: 是否成功
            
        Returns:
            发送是否成功
        """
        emoji = "✅" if success else "❌"
        status = "成功" if success else "失败"
        
        content = f"""
**状态**: {emoji} {status}
**A股**: {stock_count} 只
**ETF**: {etf_count} 只
"""
        color = "green" if success else "red"
        return self.send_card(f"🔄 数据更新{status}", content.strip(), color=color, user_id=user_id)


# ==================== 测试代码 ====================

if __name__ == "__main__":
    """
    测试飞书机器人功能
    
    使用前请先配置 webhook_url:
    export FEISHU_WEBHOOK_URL="https://open.feishu.cn/open-apis/bot/v2/hook/your-webhook-url"
    """
    bot = FeishuBot()
    
    # 测试文本消息
    print("1. 发送文本消息...")
    bot.send_text("🤖 测试消息：数据更新脚本运行成功")
    
    # 测试卡片消息
    print("2. 发送卡片消息...")
    bot.send_card(
        title="📊 测试卡片",
        content="**测试内容**\n- 项目1\n- 项目2",
        color="blue"
    )
    
    # 测试策略信号
    print("3. 发送策略信号...")
    signals = [
        {"symbol": "000001", "signal": "BUY", "price": 10.5, "reason": "突破MA20"},
        {"symbol": "600000", "signal": "SELL", "price": 15.2, "reason": "跌破支撑"}
    ]
    bot.send_signals(signals)
    
    # 测试市场概览
    print("4. 发送市场概览...")
    stats = {
        "trade_date": "2025-01-17",
        "up_count": 2800,
        "down_count": 2100,
        "total_amount": 800000000000
    }
    bot.send_market_summary(stats)
    
    # 测试更新通知
    print("5. 发送更新通知...")
    bot.send_update_notification(stock_count=5000, etf_count=10, success=True)
    
    print("\n✅ 测试完成！请检查飞书群聊是否收到消息。")
