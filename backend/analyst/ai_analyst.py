import os
"""
ASTA Phase 6 — Claude AI 投资分析员

功能:
1. 编译股票完整数据画像
2. 生成结构化分析报告
3. 输出: 综合评分 / 上涨逻辑 / 风险 / 交易建议

使用方式:
  python ai_analyst.py sh.600036 2026-07-23
"""
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import numpy as np
from datetime import date, timedelta
from typing import Optional, Dict, List

from backend.database.connection import get_raw_connection
from backend.utils.logger import setup_logger

logger = setup_logger('ai_analyst')


class AIAnalyst:
    """AI投资分析员"""

    def __init__(self):
        self.conn = None

    def get_stock_profile(self, stock_code: str, trade_date: date) -> Dict:
        """获取单只股票的完整数据画像"""
        conn = self.conn

        # 1. 基础信息
        basic_sql = """
            SELECT stock_name, market, industry, ipo_date, is_st
            FROM stock_basic WHERE stock_code = %s
        """
        basic = pd.read_sql(basic_sql, conn, params=(stock_code,))

        # 2. 因子数据
        factor_sql = """
            SELECT * FROM factor_daily
            WHERE stock_code = %s AND trade_date = %s
        """
        factor = pd.read_sql(factor_sql, conn, params=(stock_code, trade_date))

        # 3. 评分数据
        score_sql = """
            SELECT * FROM stock_score_daily
            WHERE stock_code = %s AND trade_date = %s
        """
        score = pd.read_sql(score_sql, conn, params=(stock_code, trade_date))

        # 4. 近期价格走势
        price_sql = """
            SELECT trade_date, open, high, low, close, volume, pct_chg
            FROM stock_daily
            WHERE stock_code = %s AND adjust_flag = '0'
            ORDER BY trade_date DESC LIMIT 30
        """
        prices = pd.read_sql(price_sql, conn, params=(stock_code,))

        # 5. 同行业对比
        if not basic.empty and basic.iloc[0].get('industry'):
            industry = basic.iloc[0]['industry']
            peer_sql = """
                SELECT f.stock_code, b.stock_name, f.composite_score, f.score_rank
                FROM stock_score_daily f
                JOIN stock_basic b ON f.stock_code = b.stock_code
                WHERE f.trade_date = %s AND b.industry = %s
                ORDER BY f.composite_score DESC LIMIT 5
            """
            peers = pd.read_sql(peer_sql, conn, params=(trade_date, industry))
        else:
            peers = pd.DataFrame()

        return {
            'basic': basic,
            'factor': factor,
            'score': score,
            'prices': prices,
            'peers': peers,
        }

    def compile_prompt(self, stock_code: str, trade_date: date) -> str:
        """将数据画像编译为分析prompt"""
        profile = self.get_stock_profile(stock_code, trade_date)

        if profile['factor'].empty:
            return f"无{stock_code}在{trade_date}的数据"

        f = profile['factor'].iloc[0]
        s = profile['score'].iloc[0] if not profile['score'].empty else {}
        b = profile['basic'].iloc[0] if not profile['basic'].empty else {}
        prices = profile['prices']

        # 近期走势
        if not prices.empty:
            recent = prices.head(5)
            trend_desc = f"近5日: {'涨' if len(prices)>1 and prices.iloc[0].close > prices.iloc[4].close else '跌'}"
            pct_5d = prices['pct_chg'].head(5).sum() if 'pct_chg' in prices.columns else 0
        else:
            trend_desc = "无数据"
            pct_5d = 0

        prompt = f"""## 股票分析: {b.get('stock_name', stock_code)} ({stock_code})

**分析日期**: {trade_date}
**行业**: {b.get('industry', '未知')} | **上市**: {b.get('ipo_date', '未知')}

### 价格与走势
- 最新价: {f.get('ma5'):.2f} (MA5附近)
- {trend_desc}, 近5日累计涨跌: {pct_5d:.2f}%  (实际数据)
- 20日涨跌: {f.get('pct_chg_20d', 0):.2f}%  (实际数据)

### 量化评分 (百分位排名制)
| 维度 | 得分 |
|------|------|
| 趋势 | {s.get('trend_pct', 0):.0f}/100 |
| 突破 | {s.get('breakout_pct', 0):.0f}/100 |
| 量能 | {s.get('volume_pct', 0):.0f}/100 |
| 强度 | {s.get('strength_pct', 0):.0f}/100 |
| 风险 | {s.get('risk_pct', 0):.0f}/100 |
| **综合** | **{s.get('composite_score', 0):.0f}/100** |
| 排名 | #{s.get('score_rank', '?')} |

### 技术指标
| 指标 | 数值 | 含义 |
|------|------|------|
| MA5/MA20/MA60 | {f.get('ma5',0):.2f}/{f.get('ma20',0):.2f}/{f.get('ma60',0):.2f} | |
| 均线排列 | {'多头' if f.get('ma_alignment',0)==1 else '空头' if f.get('ma_alignment',0)==-1 else '交叉'} | |
| RSI(6/14) | {f.get('rsi6',0):.0f}/{f.get('rsi14',0):.0f} | |
| MACD | DIF={f.get('macd_dif',0):.3f} DEA={f.get('macd_dea',0):.3f} | {'金叉' if f.get('macd_cross',0)==1 else '死叉' if f.get('macd_cross',0)==-1 else '—'} |
| 成交量比(5日) | {f.get('vol_ratio5',0):.1f}x | |
| 20日突破 | {'是' if f.get('is_break_20d',0)==1 else '否'} | |
| 60日突破 | {'是' if f.get('is_break_60d',0)==1 else '否'} | |
| 连涨天数 | {f.get('consecutive_up',0)}天 | |
| ATR% | {f.get('atr_pct',0):.2f}% | |
| 20日波动率 | {f.get('volatility_20d',0):.1f}% | |
| 20日最大回撤 | {f.get('max_drawdown_20d',0):.2f}% | |
| 夏普比率 | {f.get('sharpe_20d',0):.3f} | |
| 趋势强度 | {f.get('trend_strength',0):.0f}/100 | |
"""

        # 同行对比
        peers = profile['peers']
        if not peers.empty:
            prompt += "\n### 同行业对比\n"
            for _, p in peers.iterrows():
                prompt += f"- {p['stock_name']}({p['stock_code']}): {p['composite_score']:.0f}分 #{p['score_rank']}\n"

        prompt += """
---
请作为专业A股短线分析师，基于以上数据输出结构化投资报告:

1. **综合评估**: 该股当前处于什么状态(强势/弱势/盘整)?
2. **上涨逻辑** (3条): 支撑短线看涨的技术面理由
3. **风险提示** (3条): 需要注意的风险因素
4. **交易建议**:
   - 关注价位(入场区间)
   - 止损价位
   - 目标价位
   - 建议仓位(轻/中/重)
5. **一句话结论**
"""
        return prompt

    def analyze(self, stock_code: str, trade_date: date) -> Dict:
        """生成完整分析报告"""
        self.conn = get_raw_connection()
        try:
            prompt = self.compile_prompt(stock_code, trade_date)
            profile = self.get_stock_profile(stock_code, trade_date)

            return {
                'stock_code': stock_code,
                'trade_date': trade_date,
                'prompt': prompt,
                'profile': profile,
            }
        finally:
            if self.conn:
                self.conn.close()
                self.conn = None

    def batch_analyze_top(self, trade_date: date, top_n: int = 5) -> List[Dict]:
        """批量分析TOP N股票"""
        conn = get_raw_connection()
        try:
            self.conn = conn
            # 获取TOP N
            sql = """
                SELECT stock_code, composite_score, score_rank
                FROM stock_score_daily
                WHERE trade_date = %s
                ORDER BY score_rank LIMIT %s
            """
            df = pd.read_sql(sql, conn, params=(trade_date, top_n))

            results = []
            for _, row in df.iterrows():
                code = row['stock_code']
                logger.info(f"分析 {code}...")
                result = self.analyze(code, trade_date)
                results.append(result)

            return results
        finally:
            self.conn = None
            conn.close()


def main():
    import sys
    conn = get_raw_connection()

    # 获取最新交易日
    cur = conn.cursor()
    cur.execute("SELECT MAX(trade_date) FROM factor_daily WHERE stock_code LIKE 'sh.6%' AND stock_code NOT LIKE 'sh.688%'")
    latest = cur.fetchone()[0]

    # 默认分析今日TOP1
    code = sys.argv[1] if len(sys.argv) > 1 else None
    dt = date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else latest

    analyst = AIAnalyst()

    if code:
        result = analyst.analyze(code, dt)
        print(result['prompt'])
    else:
        # 分析TOP3
        results = analyst.batch_analyze_top(dt, top_n=3)
        for i, r in enumerate(results):
            print(f"\n{'='*60}")
            print(f"  TOP {i+1}")
            print(f"{'='*60}")
            print(r['prompt'][:1500])
            print("...")

    conn.close()


if __name__ == '__main__':
    main()
