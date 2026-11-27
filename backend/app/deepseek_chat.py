"""
DeepSeek V4 AI 聊天模块

集成到ASTA桌面应用，支持:
- 股票分析问答
- 行情解读
- 策略咨询
"""
import os
import requests
import json
import threading
from datetime import date

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_API_URL = "https://api.deepseek.com/v1/chat/completions"


class DeepSeekChat:
    """DeepSeek V4 聊天代理"""

    def __init__(self):
        self.api_key = DEEPSEEK_API_KEY
        self.messages = []
        self.system_prompt = """你是ASTA AI交易系统的投资分析师。

背景: 你服务于一个A股短线量化交易系统，用户是个人投资者。

能力:
- 解读技术指标（MA/MACD/RSI/KDJ/BOLL等）
- 分析市场行情和个股走势
- 解答交易策略问题
- 解读系统评分和排名逻辑

原则:
- 不提供具体的买卖建议，只做分析
- 说明风险，提醒止损
- 回答简洁专业，用中文
- 涉及具体数据时提醒用户查看系统实时数据
"""
        self.messages.append({"role": "system", "content": self.system_prompt})

    def send(self, user_message: str, callback=None) -> str:
        """发送消息并获取回复"""
        self.messages.append({"role": "user", "content": user_message})

        # 保持最近20条消息上下文
        if len(self.messages) > 21:  # system + 20 messages
            self.messages = [self.messages[0]] + self.messages[-20:]

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

        payload = {
            "model": "deepseek-chat",
            "messages": self.messages,
            "temperature": 0.7,
            "max_tokens": 2000,
            "stream": False,
        }

        try:
            resp = requests.post(DEEPSEEK_API_URL, headers=headers,
                               json=payload, timeout=30)
            resp.raise_for_status()
            data = resp.json()
            reply = data["choices"][0]["message"]["content"]
            self.messages.append({"role": "assistant", "content": reply})

            if callback:
                callback(reply)
            return reply

        except Exception as e:
            error_msg = f"DeepSeek连接失败: {str(e)[:100]}"
            if callback:
                callback(error_msg)
            return error_msg

    def send_async(self, user_message: str, callback):
        """异步发送消息"""
        thread = threading.Thread(
            target=self.send,
            args=(user_message, callback),
            daemon=True
        )
        thread.start()

    def clear_history(self):
        """清空对话历史"""
        self.messages = [{"role": "system", "content": self.system_prompt}]

    def analyze_stock(self, stock_code: str, stock_name: str = "",
                      score: float = 0, trend_pct: float = 0,
                      breakout_pct: float = 0, volume_pct: float = 0,
                      callback=None) -> str:
        """快速分析股票"""
        prompt = f"""请分析股票 {stock_code} {stock_name}：

系统评分: {score:.0f}/100
趋势: {trend_pct:.0f} | 突破: {breakout_pct:.0f} | 量能: {volume_pct:.0f}

请简要说明:
1. 技术面状态
2. 主要风险
3. 关注要点（100字以内）"""
        return self.send(prompt, callback=callback)


# 全局实例
chat_agent = DeepSeekChat()
