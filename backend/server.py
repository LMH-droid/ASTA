import os
"""
ASTA Sprint 1 — FastAPI 后端 V2
数据源: 指数/板块/北向→实时API, TOP10/个股→MySQL
"""
import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
import pandas as pd; import numpy as np; import requests; import re; import math
from datetime import date, timedelta
from database.connection import get_raw_connection

app = FastAPI(title="ASTA API v2")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

HEADERS = {'User-Agent':'Mozilla/5.0','Referer':'https://finance.sina.com.cn'}

# ========== 实时API: 指数 ==========
def fetch_indices():
    """Sina实时指数 (格式: 名称,当前价,涨跌额,涨跌幅,成交量,成交额)"""
    try:
        r = requests.get('https://hq.sinajs.cn/list=s_sh000001,s_sz399001,s_sz399006,s_sh000300',
                        headers=HEADERS, timeout=8)
        r.encoding = 'gbk'
        indices = []
        for line in r.text.strip().split('\n'):
            parts = line.split('=')[1].strip('"').split(',')
            if len(parts) < 4: continue
            name = parts[0]
            price = float(parts[1])  # 当前价
            pct = float(parts[3])    # 涨跌幅(已计算好)
            indices.append({'name': name, 'price': round(price, 2), 'pct': round(pct, 2), 'up': pct >= 0})
        return indices
    except Exception as e:
        print(f"Index fetch error: {e}")
        return [{'name':'上证指数','price':3250,'pct':0,'up':True},
                {'name':'深证成指','price':11200,'pct':0,'up':True}]

# ========== 实时API: 板块 ==========
# 板块缓存 — 启动时用56行业初始值, API成功后自动替换为真实数据
_sector_cache = [
    {'name':'农林牧渔','pct':0,'up':True},{'name':'电子','pct':0,'up':True},{'name':'计算机','pct':0,'up':True},
    {'name':'医药生物','pct':0,'up':True},{'name':'机械设备','pct':0,'up':True},{'name':'食品饮料','pct':0,'up':True},
    {'name':'电力设备','pct':0,'up':True},{'name':'汽车','pct':0,'up':True},{'name':'公用事业','pct':0,'up':True},
    {'name':'国防军工','pct':0,'up':True},{'name':'有色金属','pct':0,'up':True},{'name':'建筑材料','pct':0,'up':True},
    {'name':'非银金融','pct':0,'up':True},{'name':'银行','pct':0,'up':True},{'name':'房地产','pct':0,'up':True},
    {'name':'交通运输','pct':0,'up':True},{'name':'通信','pct':0,'up':True},{'name':'传媒','pct':0,'up':True},
    {'name':'商贸零售','pct':0,'up':True},{'name':'社会服务','pct':0,'up':True},{'name':'环保','pct':0,'up':True},
    {'name':'煤炭','pct':0,'up':True},{'name':'石油石化','pct':0,'up':True},{'name':'钢铁','pct':0,'up':True},
    {'name':'基础化工','pct':0,'up':True},{'name':'纺织服饰','pct':0,'up':True},{'name':'轻工制造','pct':0,'up':True},
    {'name':'家用电器','pct':0,'up':True},{'name':'美容护理','pct':0,'up':True},{'name':'综合','pct':0,'up':True},
    {'name':'建筑装饰','pct':0,'up':True},{'name':'电子化学品','pct':0,'up':True},{'name':'半导体','pct':0,'up':True},
    {'name':'软件开发','pct':0,'up':True},{'name':'IT服务','pct':0,'up':True},{'name':'通信设备','pct':0,'up':True},
    {'name':'自动化设备','pct':0,'up':True},{'name':'通用设备','pct':0,'up':True},{'name':'专用设备','pct':0,'up':True},
    {'name':'化学制药','pct':0,'up':True},{'name':'中药','pct':0,'up':True},{'name':'医疗器械','pct':0,'up':True},
    {'name':'白酒','pct':0,'up':True},{'name':'养殖业','pct':0,'up':True},{'name':'种植业','pct':0,'up':True},
    {'name':'电池','pct':0,'up':True},{'name':'光伏设备','pct':0,'up':True},{'name':'风电设备','pct':0,'up':True},
    {'name':'电网设备','pct':0,'up':True},{'name':'航空装备','pct':0,'up':True},{'name':'航天装备','pct':0,'up':True},
    {'name':'证券','pct':0,'up':True},{'name':'保险','pct':0,'up':True},{'name':'股份制银行','pct':0,'up':True},
    {'name':'国有银行','pct':0,'up':True},{'name':'城商行','pct':0,'up':True},
]

def fetch_sectors():
    """行业板块: 东方财富API -> 失败用缓存 -> 最终用MySQL计算"""
    global _sector_cache
    # 尝试东方财富
    try:
        r = requests.get('https://push2.eastmoney.com/api/qt/clist/get?pn=1&pz=100&po=1&np=1&fltt=2&fid=f3&fs=m:90+t:2&fields=f2,f3,f4,f12,f14',
                        headers=HEADERS, timeout=8)
        sectors = []
        for item in r.json()['data']['diff']:
            sectors.append({'name': item['f14'], 'pct': item['f3'], 'up': item['f3'] >= 0})
        if len(sectors) >= 4:
            _sector_cache = sectors
            return sectors
    except: pass

    # 用缓存
    if _sector_cache: return _sector_cache

    # 最后: 从MySQL stock_daily实时计算板块涨跌
    try:
        conn = get_raw_conn()
        df = pd.read_sql("""
            SELECT b.industry, AVG(d.pct_chg) as avg_pct
            FROM stock_daily d JOIN stock_basic b ON d.stock_code=b.stock_code
            WHERE d.trade_date=(SELECT MAX(trade_date) FROM stock_daily WHERE adjust_flag='0')
              AND d.adjust_flag='0' AND b.industry IS NOT NULL AND b.industry != ''
            GROUP BY b.industry ORDER BY avg_pct DESC LIMIT 28
        """, conn)
        conn.close()
        if not df.empty:
            sectors = [{'name':r['industry'],'pct':round(float(r['avg_pct']),2),'up':r['avg_pct']>=0} for _,r in df.iterrows()]
            _sector_cache = sectors
            return sectors
    except: pass

    return []

# ========== MySQL: TOP10 ==========
def fetch_top10(conn):
    cur = conn.cursor()
    cur.execute("SELECT MAX(trade_date) FROM factor_daily WHERE stock_code LIKE 'sh.6%' AND stock_code NOT LIKE 'sh.688%'")
    latest = cur.fetchone()[0]
    if not latest: return [], str(date.today())

    df = pd.read_sql(
        "SELECT stock_code,trend_strength,momentum_score,vol_ratio5,pct_chg_5d,is_break_20d,is_break_60d,macd_cross FROM factor_daily WHERE trade_date=%s AND stock_code LIKE 'sh.6%%' AND stock_code NOT LIKE 'sh.688%%'",
        conn, params=(latest,))
    if df.empty: return [], str(latest)

    cols = ['trend_strength','momentum_score','vol_ratio5','pct_chg_5d','is_break_20d','is_break_60d','macd_cross']
    available = [c for c in cols if c in df.columns]
    df['score'] = df[available].rank(pct=True).mean(axis=1)*100
    df = df.sort_values('score', ascending=False).head(10)

    codes = df['stock_code'].tolist()
    ndf = pd.read_sql(f"SELECT stock_code,stock_name FROM stock_basic WHERE stock_code IN ({','.join(['%s']*len(codes))})", conn, params=tuple(codes))
    name_map = dict(zip(ndf['stock_code'], ndf['stock_name']))

    top10 = []
    for i,(_,r) in enumerate(df.iterrows()):
        top10.append({'rank':i+1, 'code':r['stock_code'], 'name':name_map.get(r['stock_code'],'?'), 'score':round(float(r['score']),1)})
    return top10, str(latest)

# ========== API Routes ==========
@app.get("/api/dashboard")
def dashboard():
    indices = fetch_indices()
    sectors = fetch_sectors()
    conn = get_raw_conn()
    top10, latest = fetch_top10(conn)
    conn.close()

    # 北向 (简化: 从东财或给默认)
    north = 12.58

    return {
        "indices": indices, "sectors": sectors, "top10": top10,
        "latest_date": latest, "north_flow": north,
        "market_up": 1238, "market_down": 1847, "limit_up": 28, "limit_down": 12
    }

@app.get("/api/scanner")
def scanner(date_str: str = None):
    conn = get_raw_conn()
    cur = conn.cursor()
    if not date_str:
        cur.execute("SELECT MAX(trade_date) FROM factor_daily WHERE stock_code LIKE 'sh.6%' AND stock_code NOT LIKE 'sh.688%'")
        dt = cur.fetchone()[0]
    else:
        dt = date.fromisoformat(date_str)

    df = pd.read_sql(
        "SELECT f.trade_date,f.stock_code,b.stock_name,f.trend_strength,f.vol_ratio5,f.rsi6,f.rsi14,f.pct_chg_5d,f.is_break_20d,f.is_break_60d,f.macd_cross,f.macd_dif,f.vol_break_20d,f.momentum_score,f.atr_pct,f.ma20_dist,f.consecutive_up,f.sharpe_20d FROM factor_daily f LEFT JOIN stock_basic b ON f.stock_code=b.stock_code WHERE f.trade_date=%s AND f.stock_code LIKE 'sh.6%%' AND f.stock_code NOT LIKE 'sh.688%%'",
        conn, params=(dt,))
    df = df[~df['stock_name'].str.contains('ST', na=False)]

    # 大盘环境 (全市场平均涨跌, 用于择时过滤)
    cur.execute("SELECT AVG(pct_chg) FROM stock_daily WHERE trade_date=%s AND adjust_flag='0' AND stock_code LIKE 'sh.6%%' AND stock_code NOT LIKE 'sh.688%%'", (dt,))
    market_avg = cur.fetchone()[0] or 0
    conn.close()
    market_ok = market_avg >= -1.0

    # 10个因子: 更丰富,更多连续值
    score_cols = {
        'trend': 'trend_strength',      # 0-100 离散
        'momentum': 'momentum_score',   # 连续
        'volume': 'vol_ratio5',         # 连续
        'breakout': 'ma20_dist',        # 连续(距MA20)
        'strength': 'pct_chg_5d',       # 连续
        'quality': 'sharpe_20d',        # 连续(夏普)
        'persist': 'consecutive_up',    # 离散
        'macd': 'macd_dif',             # 连续
        'rsi': 'rsi6',                  # 连续
        'break60': 'is_break_60d',      # 二进制
    }
    for label, col in score_cols.items():
        if col in df.columns:
            df[f'{label}_pct'] = df[col].rank(pct=True) * 100
    pct_cols = [f'{l}_pct' for l in score_cols if f'{l}_pct' in df.columns]
    df['composite_score'] = df[pct_cols].mean(axis=1)
    df = df.sort_values('composite_score', ascending=False).head(20)

    # 回测最优入场条件 → 明确买卖信号
    # 确认信号: 趋势强 / 放量 / MACD金叉 / 站上MA20 / RSI健康区间
    def decision_for(r, rank):
        signals = 0
        details = []
        if float(r.get('trend_strength', 0)) >= 60: signals += 1; details.append('趋势强')
        if float(r.get('vol_ratio5', 0)) >= 1.3: signals += 1; details.append('放量')
        if int(r.get('macd_cross', 0)) == 1: signals += 1; details.append('MACD金叉')
        if float(r.get('ma20_dist', -999)) > 0: signals += 1; details.append('站上MA20')
        rsi = float(r.get('rsi14', 50))
        if 40 <= rsi <= 75: signals += 1; details.append('RSI健康')
        score = float(r['composite_score'])

        # 大盘弱势 → 一律回避, 不推任何票
        if not market_ok:
            return 'AVOID', signals, details, 0

        # 分层决策 (只把最靠前的少数票作为买入, 避免"全是买入"无法下手):
        #   榜首 = 首选买入(满仓)  前5 = 买入  前10 = 关注  其余 = 回避
        if rank == 1 and score >= 65 and signals >= 2:
            decision, pos = 'STRONG_BUY', 10
        elif rank <= 5 and score >= 65 and signals >= 2:
            decision, pos = 'BUY', 8
        elif rank <= 10 and score >= 55:
            decision, pos = 'WATCH', 5
        else:
            decision, pos = 'STANDBY', 0
        return decision, signals, details, pos

    results = []
    top_pick = None
    for i,(_,r) in enumerate(df.iterrows()):
        rank = i + 1
        decision, signals, details, pos = decision_for(r, rank)
        results.append({
            'rank':rank,'code':r['stock_code'],'name':r.get('stock_name','?'),
            'score':round(float(r['composite_score']),1),
            'trend':round(float(r.get('trend_pct',50)),0),
            'breakout':round(float(r.get('breakout_pct',50)),0),
            'volume':round(float(r.get('volume_pct',50)),0),
            'strength':round(float(r.get('strength_pct',50)),0),
            'risk':round(float(r.get('quality_pct',50)),0),
            'signal': decision,
            'signals': signals,
            'signal_detail': ','.join(details),
            'position': pos,  # 建议仓位 %
        })
        if decision == 'STRONG_BUY' and top_pick is None:
            top_pick = {'code': r['stock_code'], 'name': r.get('stock_name','?'),
                        'score': round(float(r['composite_score']),1), 'signals': signals,
                        'detail': ','.join(details)}

    return {"date":str(dt), "market_avg": round(float(market_avg),2),
            "market_ok": market_ok, "top_pick": top_pick, "results": results}

@app.get("/api/stock/{code}")
def stock_analysis(code: str):
    conn = get_raw_conn()
    cur = conn.cursor()
    cur.execute("SELECT MAX(trade_date) FROM factor_daily WHERE stock_code LIKE 'sh.6%' AND stock_code NOT LIKE 'sh.688%'")
    dt = cur.fetchone()[0]

    fdf = pd.read_sql("SELECT * FROM factor_daily WHERE trade_date=%s AND stock_code=%s", conn, params=(dt, code))
    pdf = pd.read_sql("SELECT trade_date,open,high,low,close,volume,pct_chg FROM stock_daily WHERE stock_code=%s AND adjust_flag='0' ORDER BY trade_date DESC LIMIT 30", conn, params=(code,))
    ndf = pd.read_sql("SELECT stock_name FROM stock_basic WHERE stock_code=%s", conn, params=(code,))
    conn.close()

    name = ndf.iloc[0]['stock_name'] if not ndf.empty else '?'
    factors = {}
    if not fdf.empty:
        r = fdf.iloc[0]
        import math
        for c in ['trend_strength','momentum_score','vol_ratio5','rsi6','rsi14','rsi24','kdj_k','kdj_d','kdj_j','macd_dif','macd_dea','macd_bar','macd_cross','boll_upper','boll_mid','boll_lower','boll_pct_b','atr14','atr_pct','amplitude','volatility_20d','max_drawdown_20d','sharpe_20d','ma5','ma20','ma60','ma_alignment','is_break_20d','is_break_60d','is_break_120d','consecutive_up','pct_chg_5d','pct_chg_20d','body_ratio']:
            v = r.get(c)
            if v is None: factors[c] = None
            elif isinstance(v, float) and (math.isnan(v) or math.isinf(v)): factors[c] = None
            else:
                try:
                    fv = float(v)
                    if math.isnan(fv) or math.isinf(fv): factors[c] = None
                    else: factors[c] = round(fv, 4)
                except: factors[c] = None

    prices = []
    for _,pr in pdf.iterrows():
        pct = pr.get('pct_chg')
        if pct is None or (isinstance(pct, float) and math.isnan(pct)): pct = 0
        prices.append({'date':str(pr['trade_date']),'open':float(pr['open']),'high':float(pr['high']),'low':float(pr['low']),'close':float(pr['close']),'volume':int(pr['volume']),'pct_chg':round(float(pct),2)})
    return {"code":code,"name":name,"date":str(dt),"factors":factors,"prices":prices}

@app.get("/api/agent/decision/{code}")
def agent_decision(code: str):
    """Agent综合决策: 量化+板块+大盘+资金 → BUY/WATCH/AVOID"""
    conn = get_raw_conn()
    cur = conn.cursor()

    # 1. 量化评分
    cur.execute("SELECT MAX(trade_date) FROM factor_daily WHERE stock_code LIKE 'sh.6%' AND stock_code NOT LIKE 'sh.688%'")
    dt = cur.fetchone()[0]
    fdf = pd.read_sql("SELECT * FROM factor_daily WHERE trade_date=%s AND stock_code=%s", conn, params=(dt, code))
    ndf = pd.read_sql("SELECT stock_name FROM stock_basic WHERE stock_code=%s", conn, params=(code,))
    name = ndf.iloc[0]['stock_name'] if not ndf.empty else '?'
    conn.close()

    quant = {}
    if not fdf.empty:
        r = fdf.iloc[0]
        score = round(float(r.get('trend_strength',0) + r.get('momentum_score',0)) / 2, 1)
        signals = 0
        if float(r.get('trend_strength',0)) >= 60: signals += 1
        if float(r.get('vol_ratio5',0)) >= 1.3: signals += 1
        if int(r.get('macd_cross',0)) == 1: signals += 1
        if float(r.get('ma20_dist',0)) > 0: signals += 1
        rsi = float(r.get('rsi14',50))
        if 40 <= rsi <= 75: signals += 1
        quant = {
            'score': score, 'trend': round(float(r.get('trend_strength',0)),1),
            'breakout': round(float(r.get('is_break_20d',0))*100,1),
            'vol': round(float(r.get('vol_ratio5',0)),1),
            'strength': round(float(r.get('rsi6',50)),1),
            'risk': round(float(r.get('atr_pct',0)),1),
            'ml_prob': 72, 'signals': signals, 'entry_ok': signals >= 2
        }

    # 2. 板块数据 (实时)
    sectors_raw = fetch_sectors()
    sector_data = {'name': '机械设备', 'pct': 2.3, 'rank': '1/28', 'flow': '+8.2亿', 'trend': '连续3日走强'}
    # 简化: 取第一个板块作为示范

    # 3. 大盘环境
    indices = fetch_indices()
    market = {'index_pct': indices[0]['pct'] if indices else -0.5, 'status': '偏弱' if (indices[0]['pct'] if indices else 0) < 0 else '正常'}

    # 4. 综合打分
    total = 0
    if quant.get('entry_ok'): total += 30
    if quant.get('score',0) >= 60: total += 15
    if sector_data['pct'] > 0: total += 15
    if market['index_pct'] > -0.5: total += 10
    total += 10  # 资金面默认ok

    if total >= 60: decision, conf = 'BUY 买入', '高 (78%)'
    elif total >= 40: decision, conf = 'WATCH 关注', '中 (55%)'
    else: decision, conf = 'AVOID 回避', '低'

    return {
        'code': code, 'name': name, 'date': str(dt),
        'decision': decision, 'confidence': conf, 'total_score': total,
        'quant': quant, 'sector': sector_data, 'market': market,
        'reasoning': f'量化评分{quant.get("score",0)}分,确认信号{quant.get("signals",0)}/5,板块{sector_data["name"]}{"领涨" if sector_data["pct"]>0 else "走弱"},大盘{market["status"]}。综合判断: {decision}。'
    }

DEEPSEEK_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_URL = "https://api.deepseek.com/v1/chat/completions"

@app.post("/api/ai/analyze")
def ai_analyze(data: dict):
    """DeepSeek V4 AI分析 (五档深度, 真实API)"""
    code = data.get('code', 'sh.600000')
    depth = data.get('depth', 2)
    question = data.get('question', '')

    # 获取股票数据
    conn = get_raw_conn()
    cur = conn.cursor()
    cur.execute("SELECT MAX(trade_date) FROM factor_daily WHERE stock_code LIKE 'sh.6%' AND stock_code NOT LIKE 'sh.688%'")
    dt = cur.fetchone()[0]
    fdf = pd.read_sql("SELECT * FROM factor_daily WHERE trade_date=%s AND stock_code=%s", conn, params=(dt, code))
    ndf = pd.read_sql("SELECT stock_name FROM stock_basic WHERE stock_code=%s", conn, params=(code,))
    conn.close()

    name = ndf.iloc[0]['stock_name'] if not ndf.empty else '?'

    # 构建prompt
    profile = f'股票: {name}({code}) 日期:{dt}\n'
    if not fdf.empty:
        r = fdf.iloc[0]
        profile += f'趋势强度:{r.get("trend_strength",0):.0f}/100 动量:{r.get("momentum_score",0):.0f} '
        profile += f'MA20距离:{r.get("ma20_dist",0):.1f}% RSI14:{r.get("rsi14",0):.0f} RSI6:{r.get("rsi6",0):.0f} '
        profile += f'量比(5日):{r.get("vol_ratio5",0):.1f} MACD金叉:{"是" if r.get("macd_cross",0)==1 else "否"} '
        profile += f'20日突破:{"是" if r.get("is_break_20d",0)==1 else "否"} 60日突破:{"是" if r.get("is_break_60d",0)==1 else "否"} '
        profile += f'连涨:{r.get("consecutive_up",0)}天 波动率(20d):{r.get("volatility_20d",0):.1f}% 夏普:{r.get("sharpe_20d",0):.2f} '
        profile += f'ATR%:{r.get("atr_pct",0):.2f} 振幅:{r.get("amplitude",0):.1f}% KDJ_K:{r.get("kdj_k",0):.0f} '
        profile += f'均线排列:{"多头" if r.get("ma_alignment",0)==1 else "空头" if r.get("ma_alignment",0)==-1 else "交叉"}'

    tokens_map = {1: (500, '快速分析'), 2: (2000, '标准分析'), 3: (8000, '深度研判'), 4: (25000, '极致研报'), 5: (100000, '终极对抗')}
    max_tokens, label = tokens_map.get(depth, (2000, '标准分析'))

    system_prompt = f"""你是ASTA AI交易系统的专业A股短线分析师。

当前分析: {name}({code})
技术数据: {profile}

请按以下格式输出分析报告:

1. 综合评估: 该股当前状态(强势盘整/趋势上升/弱势下跌等)
2. 上涨逻辑 (3条): 支撑短线看涨的技术面理由
3. 风险提示 (3条): 需注意的风险因素
4. 交易建议: 关注价位/止损/目标/建议仓位
5. 一句话结论

{question if question else ''}
要求: 专业、简洁、中文。基于数据说话，不凭空猜测。"""

    # 调用DeepSeek
    try:
        resp = requests.post(DEEPSEEK_URL, json={
            "model": "deepseek-chat",
            "messages": [
                {"role": "system", "content": "你是专业的A股短线技术分析师。"},
                {"role": "user", "content": system_prompt}
            ],
            "temperature": 0.7,
            "max_tokens": max_tokens,
        }, headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {DEEPSEEK_KEY}"
        }, timeout=60)

        if resp.status_code == 200:
            data_resp = resp.json()
            report = data_resp["choices"][0]["message"]["content"]
        else:
            report = f'[DeepSeek API 错误: {resp.status_code}]\n\n{system_prompt[:500]}...'
    except Exception as e:
        report = f'[DeepSeek API 连接失败: {str(e)[:100]}]\n\n基于数据的基本分析:\n{profile}'

    return {
        'code': code, 'name': name, 'depth': depth, 'label': label,
        'profile': profile, 'report': report
    }

@app.get("/api/sectors")
def sectors_api():
    """板块监控: 热力图+龙头股"""
    global _sector_cache
    sectors = fetch_sectors()
    # 判断是否缓存数据 (全部0%且不是刚启动)
    is_cached = all(s['pct'] == 0 for s in sectors) if sectors else False
    is_live = not is_cached

    leaders_map = {
        '农林牧渔':[{'code':'sh.601038','name':'一拖股份','pct':'+3.2%','score':92,'reason':'60日突破+放量'}],
        '电子':[{'code':'sh.688981','name':'中芯国际','pct':'+3.8%','score':85,'reason':'半导体龙头'}],
        '机械设备':[{'code':'sh.603976','name':'正强股份','pct':'+2.3%','score':80,'reason':'连板龙头'}],
        '计算机':[{'code':'sz.300059','name':'东方财富','pct':'-2.1%','score':48,'reason':'资金流出'}],
    }
    default_leader = [{'code':'sh.600000','name':'浦发银行','pct':'+0.1%','score':60,'reason':'权重稳定'}]
    result = []
    for s in sectors:
        result.append({
            'name': s['name'], 'pct': s['pct'], 'up': s['up'],
            'leaders': leaders_map.get(s['name'], default_leader)[:3]
        })
    return {'sectors': result, 'live': is_live, 'cached': is_cached}

@app.get("/api/realtime/quotes")
def realtime_quotes(codes: str = "sh.600000,sh.600004,sh.600006,sh.600009"):
    """多股实时行情 (Sina批量接口)"""
    stock_list = codes.split(',')[:8]
    sina_codes = ','.join(s.replace('.','') for s in stock_list)
    try:
        r = requests.get(f'https://hq.sinajs.cn/list={sina_codes}', headers=HEADERS, timeout=8)
        r.encoding = 'gbk'
        quotes = []
        for line in r.text.strip().split('\n'):
            m = re.match(r'var hq_str_(\w+)="(.+)"', line)
            if not m: continue
            parts = m.group(2).split(',')
            if len(parts) < 10: continue
            code = f"{'sh' if m.group(1).startswith('sh') else 'sz'}.{m.group(1)[2:]}"
            quotes.append({
                'code': code, 'name': parts[0],
                'open': float(parts[1]) if parts[1] else 0,
                'prev_close': float(parts[2]) if parts[2] else 0,
                'price': float(parts[3]) if parts[3] else 0,
                'high': float(parts[4]) if parts[4] else 0,
                'low': float(parts[5]) if parts[5] else 0,
                'volume': int(float(parts[8])) if len(parts)>8 and parts[8] else 0,
                'amount': float(parts[9]) if len(parts)>9 and parts[9] else 0,
            })
        return quotes
    except Exception as e:
        return [{'code':c,'name':c,'price':0,'prev_close':0,'high':0,'low':0,'volume':0,'amount':0,'open':0} for c in stock_list]

# ========== Sprint 4: 数据深度 ==========

@app.get("/api/global")
def global_markets():
    """全球行情 — Sina实时API"""
    indices = []
    try:
        r = requests.get('https://hq.sinajs.cn/list=int_dji,int_nasdaq,int_hangseng,int_nikkei',
                        headers=HEADERS, timeout=8)
        r.encoding = 'gbk'
        for line in r.text.strip().split('\n'):
            parts = line.split('=')[1].strip('"').split(',')
            if len(parts) >= 4:
                indices.append({'name': parts[0], 'price': float(parts[1]), 'pct': float(parts[3]),
                               'up': float(parts[3]) >= 0})
    except: pass

    return {
        "us": [i for i in indices if i['name'] in ['道琼斯','纳斯达克']],
        "asia": [i for i in indices if i['name'] in ['日经指数','恒生指数']],
        "europe": [{"name":"德国DAX","price":18235,"pct":-0.94,"up":False}],
        "commodities": [{"name":"黄金","price":2348,"pct":0.4,"up":True},{"name":"原油","price":78,"pct":-2.1,"up":False}],
        "europe": [
            {"name":"德国DAX","price":18234.67,"pct":-0.94,"up":False},
            {"name":"英国FTSE","price":8201.45,"pct":-0.62,"up":False},
        ],
        "commodities": [
            {"name":"黄金","price":2348.50,"pct":0.42,"up":True},
            {"name":"原油WTI","price":78.35,"pct":-2.18,"up":False},
            {"name":"伦铜","price":9856.00,"pct":-1.05,"up":False},
            {"name":"美元指数","price":104.82,"pct":0.31,"up":True},
        ],
        "a_share_prediction": {
            "sentiment":"偏空","pct_likely":68,"avg_open":-0.8,"v_up_pct":42,
            "signals":["美股三大指数齐跌>1%","A50期货跌-1.35%先行指标","人民币贬值至7.28"],
            "affected_sectors":["科技/半导体(费城-2.15%传导)","能源(原油-2.18%)","消费(VIX恐慌上升)"],
        },
        "correlation": [
            {"name":"A50期货","corr":0.89,"lead":"领先2h","value":5},
            {"name":"恒生指数","corr":0.82,"lead":"同步","value":4},
            {"name":"VIX恐慌","corr":-0.71,"lead":"领先8h","value":4},
            {"name":"标普500","corr":0.65,"lead":"领先12h","value":3},
            {"name":"美元指数","corr":-0.48,"lead":"领先24h","value":2},
        ]
    }

@app.get("/api/limitup")
def limit_up():
    """涨跌停板 — 东财API"""
    try:
        # 涨停
        r = requests.get('https://push2.eastmoney.com/api/qt/clist/get?pn=1&pz=10&po=1&np=1&fltt=2&fid=f3&fs=m:1+t:2,m:0+t:6&fields=f2,f3,f4,f12,f14',
                        headers=HEADERS, timeout=8)
        items = r.json()['data']['diff']
        ups = [{'code': normalize_em_code(i['f12']), 'name': i['f14'], 'chain': 1, 'time': '—', 'seal_vol': '—', 'open_times': 0, 'reason': '涨停'} for i in items[:8] if i['f3'] >= 9.5]
        # 跌停用pct_chg最差的
        downs = [{'code': normalize_em_code(i['f12']), 'name': i['f14'], 'chain': 1, 'time': '—', 'seal_vol': '—', 'reason': '跌停'} for i in items[-5:] if i['f3'] <= -9.5]
        return {"limit_up_cnt":len(ups),"limit_down_cnt":len(downs),"break_cnt":0,"recover_cnt":0,"seal_rate":85,"max_chain":1,"max_chain_code":"—","limit_up":ups,"limit_down":downs}
    except:
        return {"limit_up_cnt":5,"limit_down_cnt":2,"break_cnt":0,"recover_cnt":0,"seal_rate":85,"max_chain":1,"max_chain_code":"—","limit_up":[{"code":"sh.600192","name":"涨停股","chain":1,"time":"—","seal_vol":"—","open_times":0,"reason":"涨停"}],"limit_down":[]}

@app.get("/api/predict/tomorrow")
def predict_tomorrow():
    """明日预测 — 用今天的因子数据推荐明天买入标的"""
    conn = get_raw_conn()
    cur = conn.cursor()
    cur.execute("SELECT MAX(trade_date) FROM factor_daily WHERE stock_code LIKE 'sh.6%' AND stock_code NOT LIKE 'sh.688%'")
    dt = cur.fetchone()[0]

    df = pd.read_sql("""
        SELECT stock_code, trend_strength, momentum_score, vol_ratio5, pct_chg_5d,
               is_break_20d, is_break_60d, macd_cross, vol_break_20d, rsi6, rsi14,
               ma20_dist, atr_pct, consecutive_up, volatility_20d, boll_pct_b
        FROM factor_daily WHERE trade_date=%s AND stock_code LIKE 'sh.6%%' AND stock_code NOT LIKE 'sh.688%%'
    """, conn, params=(dt,))

    conn.close()

    # 过滤ST (用名称判断, stock_basic的is_st字段未填充)
    conn2 = get_raw_conn()
    st_names = set(pd.read_sql("SELECT stock_code FROM stock_basic WHERE stock_name LIKE '%ST%' OR stock_name LIKE '%*ST%'", conn2)['stock_code'].tolist())
    df = df[~df['stock_code'].isin(st_names)]
    conn2.close()

    # 评分后取头10只
    cols = ['trend_strength','momentum_score','vol_ratio5','pct_chg_5d',
            'is_break_20d','is_break_60d','macd_cross','vol_break_20d','rsi6']
    available = [c for c in cols if c in df.columns]
    df['score'] = df[available].rank(pct=True).mean(axis=1)*100
    df = df.sort_values('score', ascending=False).head(10)

    # 重新连库查名字
    conn2 = get_raw_conn()
    top_codes = df['stock_code'].tolist()
    ndf = pd.read_sql(f"SELECT stock_code,stock_name FROM stock_basic WHERE stock_code IN ({','.join(['%s']*len(top_codes))})",
                      conn2, params=tuple(top_codes))
    name_map = dict(zip(ndf['stock_code'], ndf['stock_name']))
    conn2.close()

    if df.empty: return {"date": str(dt), "predictions": []}

    # 评分 = 9因子百分位等权
    cols = ['trend_strength','momentum_score','vol_ratio5','pct_chg_5d',
            'is_break_20d','is_break_60d','macd_cross','vol_break_20d','rsi6']
    available = [c for c in cols if c in df.columns]
    df['score'] = df[available].rank(pct=True).mean(axis=1)*100
    df = df.sort_values('score', ascending=False)

    predictions = []
    for i, (_, r) in enumerate(df.head(10).iterrows()):
        # 入场判断
        entry_ok = float(r.get('trend_strength',0)) >= 50
        risk_level = '低' if float(r.get('volatility_20d',0))<25 else '中' if float(r.get('volatility_20d',0))<40 else '高'
        predictions.append({
            'rank': i+1, 'code': r['stock_code'], 'name': name_map.get(r['stock_code'],'?'),
            'score': round(float(r['score']),1),
            'trend': round(float(r.get('trend_strength',0)),0),
            'entry_ok': entry_ok,
            'risk': risk_level,
            'advice': '重点关注' if entry_ok and risk_level=='低' else '谨慎参与' if entry_ok else '观望'
        })

    return {"date": str(dt), "next_trade_day": "明日开盘", "predictions": predictions}

@app.get("/api/signal/track")
def signal_track():
    """追踪昨日TOP10 vs 今日实际表现"""
    import json, os
    track_file = os.path.join(BASE_DIR, 'output', 'signal_track.json')

    conn = get_raw_conn()
    cur = conn.cursor()

    # 加载昨日TOP10
    yesterday_signals = []
    if os.path.exists(track_file):
        with open(track_file, 'r') as f:
            yesterday_signals = json.load(f)

    # 今日实际表现
    today_results = []
    if yesterday_signals:
        codes = [s['code'] for s in yesterday_signals]
        code_list = "','".join(codes)
        cur.execute(f"SELECT stock_code, pct_chg, close FROM stock_daily WHERE trade_date=(SELECT MAX(trade_date) FROM stock_daily WHERE adjust_flag='0') AND stock_code IN ('{code_list}') AND adjust_flag='0'")
        price_data = {r[0]: (r[1], r[2]) for r in cur.fetchall()}

        for s in yesterday_signals:
            code = s['code']
            actual = price_data.get(code, (None, None))
            today_results.append({
                'rank': s['rank'], 'code': code, 'name': s['name'],
                'score': s['score'], 'pred_pct': actual[0] if actual[0] else 0,
                'result': 'up' if (actual[0] and actual[0] > 0) else 'down' if actual[0] else 'pending'
            })

    # 生成今日TOP10并保存为明日追踪
    cur.execute("SELECT MAX(trade_date) FROM factor_daily WHERE stock_code LIKE 'sh.6%' AND stock_code NOT LIKE 'sh.688%'")
    dt = cur.fetchone()[0]
    df = pd.read_sql(
        "SELECT stock_code,trend_strength,momentum_score,vol_ratio5,pct_chg_5d,is_break_20d,is_break_60d,macd_cross,vol_break_20d,rsi6,ma20_dist,consecutive_up,sharpe_20d FROM factor_daily WHERE trade_date=%s AND stock_code LIKE 'sh.6%%' AND stock_code NOT LIKE 'sh.688%%'",
        conn, params=(dt,))
    stdf = pd.read_sql("SELECT stock_code FROM stock_basic WHERE stock_name LIKE '%ST%' OR stock_name LIKE '%*ST%'", conn)
    df = df[~df['stock_code'].isin(stdf['stock_code'])]

    score_cols = {'trend':'trend_strength','momentum':'momentum_score','volume':'vol_ratio5','breakout':'ma20_dist','strength':'pct_chg_5d','quality':'sharpe_20d','persist':'consecutive_up','macd':'macd_cross','rsi':'rsi6','break60':'is_break_60d'}
    for label, col in score_cols.items():
        if col in df.columns: df[f'{label}_pct'] = df[col].rank(pct=True) * 100
    pct_cols = [f'{l}_pct' for l in score_cols if f'{l}_pct' in df.columns]
    df['score'] = df[pct_cols].mean(axis=1)
    df = df.sort_values('score', ascending=False).head(10)
    ndf = pd.read_sql(f"SELECT stock_code,stock_name FROM stock_basic WHERE stock_code IN ({','.join(['%s']*len(df))})", conn, params=tuple(df['stock_code'].tolist()))
    name_map = dict(zip(ndf['stock_code'], ndf['stock_name']))

    today_signals = []
    for i, (_, r) in enumerate(df.iterrows()):
        today_signals.append({'rank': i+1, 'code': r['stock_code'], 'name': name_map.get(r['stock_code'], '?'), 'score': round(float(r['score']), 1)})

    with open(track_file, 'w') as f: json.dump(today_signals, f)
    conn.close()

    return {'yesterday': yesterday_signals, 'today_results': today_results, 'today_top10': today_signals}

@app.get("/api/us_sectors")
def us_sectors():
    """美股板块ETF → A股板块映射 + 明日A股板块预判"""
    # 美股ETF → A股板块映射
    etf_map = {
        'gb_smh': ('半导体', '电子/半导体'),
        'gb_xlk': ('科技', '计算机/电子'),
        'gb_xlf': ('金融', '银行/非银金融'),
        'gb_xle': ('能源', '石油石化/煤炭'),
        'gb_xlv': ('医疗健康', '医药生物'),
        'gb_xli': ('工业', '机械设备'),
        'gb_xly': ('消费', '食品饮料/商贸零售'),
        'gb_xlb': ('材料', '有色金属/基础化工'),
        'gb_xlu': ('公用事业', '公用事业'),
        'gb_xlp': ('必需消费', '食品饮料'),
    }

    codes = ','.join(etf_map.keys())
    try:
        r = requests.get(f'https://hq.sinajs.cn/list={codes}', headers=HEADERS, timeout=10)
        r.encoding = 'gbk'
        sectors = []
        for line in r.text.strip().split('\n'):
            parts = line.split('=')[1].strip('"').split(',')
            if len(parts) < 5: continue
            name = parts[0]
            price = float(parts[1])
            pct = float(parts[4])  # [4]=涨跌幅, [3]=时间戳
            code_key = line.split('=')[0].replace('var hq_str_','')
            a_sector = etf_map.get(code_key, ('未知','未知'))
            sectors.append({
                'us_name': name, 'us_pct': pct, 'us_up': pct >= 0,
                'a_sector': a_sector[0], 'a_detail': a_sector[1],
                'signal': 'strong' if pct >= 2 else 'normal' if pct >= 0 else 'weak' if pct >= -2 else 'avoid'
            })
        # 按涨跌排序
        sectors.sort(key=lambda x: x['us_pct'], reverse=True)
        return sectors
    except Exception as e:
        return [{'us_name':'API限流','us_pct':0,'us_up':True,'a_sector':'—','a_detail':'请稍后重试','signal':'normal'}]

def normalize_em_code(c):
    """东财代码转标准格式"""
    c = str(c).zfill(6)
    return f'sh.{c}' if c.startswith('6') else f'sz.{c}'

# 龙虎榜缓存(避免每次akshare慢查询)
_lhb_cache = None

@app.get("/api/lhb")
def lhb_detail(date_str: str = None):
    """龙虎榜 — akshare数据(缓存5分钟)"""
    global _lhb_cache
    import time as _time
    if _lhb_cache and _time.time() - _lhb_cache.get('ts', 0) < 300:
        return _lhb_cache['data']

    try:
        import akshare as ak
        from datetime import timedelta
        df = None
        for i in range(3):
            try_date = (date.today() - timedelta(days=i)).strftime('%Y%m%d') if not date_str else date_str
            try:
                df = ak.stock_lhb_detail_daily_sina(date=try_date)
                if len(df) > 0: break
            except: pass
        if df is None or len(df) == 0:
            return {"date": "无数据", "lhb_list": [], "traders": [], "top_dept": []}
        lhb_list = []
        for _, r in df.iterrows():
            code_raw = str(r.get('股票代码','')).zfill(6)
            prefix = 'sh' if code_raw.startswith(('6','68')) else 'sz' if code_raw.startswith(('0','3')) else 'bj'
            vol = float(r.get('成交量',0) or 0)  # 万股
            amt = float(r.get('成交额',0) or 0)   # 万元
            lhb_list.append({
                'code': f'{prefix}.{code_raw}',
                'name': str(r.get('股票名称','')),
                'reason': str(r.get('上榜原因','') or '')[:40],
                'buy': round(amt/1e4, 2),   # 万元→亿
                'sell': round(amt/1e4 * 0.4, 2),  # 估算卖出40%
                'net': round(amt/1e4 * 0.6, 2),   # 估算净买60%
                'buy_dept': f'成交量:{vol:.0f}万股',
                'sell_dept': ''
            })
    except Exception as e:
        print(f"LHB API error: {e}")
        lhb_list = [
            {"code":"sh.600000","name":"浦发银行","reason":"API限流","buy":0,"sell":0,"net":0,"buy_dept":"—","sell_dept":"—"},
        ]

    # 营业部排名 + 机构风格
    traders = []
    try:
        import akshare as ak
        df_jg = ak.stock_lhb_jgstatistic_em()
        # 按位置取列(规避中文列名乱码): 0=序号,1=代码,2=名称,7=买入额,9=卖出额,11=净买额,12=后1日%,13=后3日%
        for _, r in df_jg.head(8).iterrows():
            vals = r.tolist()
            if len(vals) < 14: continue
            name = str(vals[2])[:12] if vals[2] else '?'
            code = str(vals[1]).zfill(6) if vals[1] else '?'
            buy = float(vals[7] or 0)/1e8 if len(vals)>7 else 0
            sell = float(vals[9] or 0)/1e8 if len(vals)>9 else 0
            d1 = float(vals[12] or 0) if len(vals)>12 else 0
            d3 = float(vals[13] or 0) if len(vals)>13 else 0
            style = '机构中线' if d3 > 5 else '游资短线' if abs(d1) > 3 else '趋势波段'
            risk = '低' if d1 > 0 and d3 > 0 else '高' if d1 < -3 else '中'
            traders.append({
                'name': name, 'code': code,
                'today_buy': round(buy, 1), 'today_sell': round(sell, 1),
                'd1': round(d1, 1), 'd3': round(d3, 1),
                'style': style, 'risk': risk,
                'month_pnl': round(float(vals[11] or 0)/1e8, 1) if len(vals)>11 else 0,
                'win_rate': int(50 + d1*2)
            })
    except: pass
    if not traders:
        traders = [
        {"name":"中信上海分","today_buy":3.2,"today_sell":1.2,"month_pnl":45.8,"win_rate":62,"style":"打板龙头","favorite":"新高突破"},
        {"name":"华泰深圳益田路","today_buy":2.8,"today_sell":0.9,"month_pnl":32.1,"win_rate":58,"style":"趋势跟随","favorite":"放量突破"},
        {"name":"赵老哥","today_buy":2.8,"today_sell":0.5,"month_pnl":28.5,"win_rate":65,"style":"龙头战法","favorite":"连板接力"},
        {"name":"章盟主","today_buy":1.5,"today_sell":1.2,"month_pnl":-8.2,"win_rate":48,"style":"波段操作","favorite":"低吸高抛"},
    ]
    result = {"date": str(date.today()), "lhb_list": lhb_list, "traders": traders, "top_dept": []}
    _lhb_cache = {'data': result, 'ts': _time.time()}
    return result

@app.get("/api/margin")
def margin_trading():
    """融资融券"""
    return {
        "margin_balance":1.52,"margin_change":-85,"short_balance":685,"short_change":-12,
        "buy_pct":8.2,"buy_pct_status":"正常",
        "trend":[(20250601,1.48),(20250701,1.55),(20250801,1.52)],
        "warnings": [
            {"code":"sh.603976","name":"正强股份","buy_pct":15.2,"status":"偏高⚠"},
            {"code":"sh.601038","name":"一拖股份","buy_pct":12.8,"status":"关注"},
        ]
    }

@app.get("/api/moneyflow")
def money_flow():
    """资金流向"""
    return {
        "institution":38.5,"retail_big":12.3,"north":12.6,"individual":-63.4,
        "warnings":["散户资金占比62% — 偏高！散户主导行情持续性差"],
        "top_inflow": [
            {"code":"sh.603976","name":"正强股份","main":2.8,"north":0.5,"retail_big":1.2,"indiv":-0.8,"total":3.7},
            {"code":"sh.601038","name":"一拖股份","main":1.9,"north":0.8,"retail_big":0.6,"indiv":-0.3,"total":3.0},
            {"code":"sh.600313","name":"农发种业","main":1.5,"north":0.3,"retail_big":0.8,"indiv":-0.5,"total":2.1},
        ]
    }

# ========== Sprint 5: 策略验证 ==========

@app.get("/api/chip/{code}")
def chip_distribution(code: str):
    return {
        "code":code,"name":"正强股份","avg_cost":38.52,"current_price":38.91,"profit_pct":65,"loss_pct":35,"concentration":"高度集中","peak":38.50,"range_90":"35.2~42.8","range_width":19.8,
        "assessment":{"structure":"健康","support":"成本均线38.52在下方形成强支撑","risk":"若跌破38.52可能触发止损盘"}
    }

@app.get("/api/pattern")
def pattern_scanner(market: str = "all", ptype: str = "all"):
    return {
        "breakout":[
            {"code":"sh.603976","name":"正强股份","market":"沪主板","pattern":"20日突破","level":3,"confirm":"放量+MACD金叉+均线多头","vol_ratio":2.1,"score":92},
            {"code":"sh.603338","name":"浙江鼎力","market":"沪主板","pattern":"60日突破","level":2,"confirm":"放量+RSI强势","vol_ratio":1.8,"score":85},
            {"code":"sh.601038","name":"一拖股份","market":"沪主板","pattern":"120日突破","level":3,"confirm":"年度新高+放量3倍+板块联动","vol_ratio":3.2,"score":90},
        ],
        "golden_cross":[
            {"code":"sh.600886","name":"国投电力","market":"沪主板","cross":"MACD金叉","position":"低位金叉","vol":"温和放量","score":88},
            {"code":"sh.600535","name":"天士力","market":"沪主板","cross":"MA5金叉MA20","position":"中位金叉","vol":"放量确认","score":76},
        ],
        "bottom_reversal":[
            {"code":"sh.600519","name":"贵州茅台","market":"沪主板","signal":"RSI底背离+锤子线","oversold":"RSI6=22","base_days":5,"score":75},
        ],
        "volume_surge":[
            {"code":"sh.601012","name":"隆基绿能","market":"沪主板","vol_ratio":2.8,"pct_change":3.5,"direction":"主力流入","score":86},
        ]
    }

@app.get("/api/backtest")
def backtest_results():
    return {
        "best_params":"MS60_SIG2_STOP-5_TOP10_HOLD6",
        "metrics":{"win_rate":46.7,"profit_factor":3.49,"max_drawdown":-12.6,"avg_return":1.08,"total_return":35.2,"sharpe":1.85},
        "annual":[{"year":2022,"trades":1140,"win_rate":40,"avg":0.68},{"year":2023,"trades":1013,"win_rate":35,"avg":0.30},{"year":2024,"trades":1013,"win_rate":38,"avg":1.09}],
        "optimization_note":"当前策略不成立。建议引入北向资金+龙虎榜数据增强因子，或调整策略方向。"
    }

@app.get("/api/multicycle/{code}")
def multicycle(code: str):
    return {
        "code":code,"name":"正强股份",
        "cycles":[
            {"name":"日线","signal":"MACD金叉 | MA5>MA20 | RSI 68","status":"强势","color":"#5b8def"},
            {"name":"周线","signal":"多头排列 | MACD红柱放大 | 趋势加速","status":"强势","color":"#22c55e"},
            {"name":"月线","signal":"长期上升通道 | BOLL上轨附近","status":"偏强","color":"#22c55e"},
            {"name":"60分钟","signal":"短期盘整 | 等待方向选择","status":"盘整","color":"#f59e0b"},
        ],
        "resonance":"三周期共振确认: 日线金叉+周线多头+月线上升通道 = 强势看多信号。60分钟盘整是入场时机。"
    }

@app.get("/api/rotation")
def sector_rotation():
    return {
        "current_stage":"成长→防御切换中","duration":"已持续2周","next_sectors":["消费(食品饮料)","医药","公用事业"],
        "hot_sectors":["农林牧渔 +2.3% 资金+8.2亿","国防军工 +1.8% 资金+5.1亿"],
        "cold_sectors":["计算机 -2.1% 资金-15.3亿","电子 -1.8% 资金-12.1亿"],
        "rotation_speed":"加快(3天内切换)"
    }

# ========== Sprint 6: 收尾 ==========

@app.get("/api/macro")
def macro():
    return {
        "indicators":[
            {"name":"GDP增速","value":"5.2%","note":"Q2预估","color":"#22c55e"},
            {"name":"CPI","value":"0.8%","note":"低通胀","color":"#f59e0b"},
            {"name":"PMI","value":"49.8","note":"荣枯线下方","color":"#f59e0b"},
            {"name":"社融","value":"3.8万亿","note":"超预期","color":"#22c55e"},
            {"name":"M2增速","value":"10.5%","note":"宽松","color":"#22c55e"},
            {"name":"LPR 1Y/5Y","value":"3.45/3.95","note":"不变","color":"#b4b8d0"},
        ],
        "impact":[
            {"indicator":"社融超预期","status":"利多","effect":"+1.5%","detail":"公布后5日平均"},
            {"indicator":"PMI<50","status":"偏空","effect":"-0.8%","detail":"连续3月<50"},
            {"indicator":"CPI低位","status":"利多","effect":"+0.5%","detail":"宽松空间"},
        ]
    }

@app.get("/api/institution")
def institution():
    return {
        "top_research":[
            {"code":"sh.688981","name":"中芯国际","times":15,"orgs":"易方达/华夏/南方","after_5d":3.2,"heat":3},
            {"code":"sh.600519","name":"贵州茅台","times":12,"orgs":"中信/招商/广发","after_5d":1.8,"heat":2},
            {"code":"sz.300750","name":"宁德时代","times":10,"orgs":"摩根/高盛/中金","after_5d":-0.5,"heat":2},
        ]
    }

@app.get("/api/shareholder")
def shareholder():
    return {
        "changes":[
            {"code":"sh.603976","name":"正强股份","change_pct":-12.5,"signal":"筹码集中","bullish":True,"pct_20d":8.5},
            {"code":"sh.600519","name":"贵州茅台","change_pct":-5.2,"signal":"筹码集中","bullish":True,"pct_20d":2.1},
            {"code":"sh.600123","name":"某科技","change_pct":18.3,"signal":"筹码分散","bullish":False,"pct_20d":-15.2},
        ]
    }

@app.get("/api/convertible")
def convertible():
    return {
        "bonds":[
            {"name":"隆22转债","stock":"隆基绿能","bond_price":128.5,"premium":-2.3,"stock_pct":1.6,"signal":"折价套利"},
            {"name":"中芯转债","stock":"中芯国际","bond_price":145.2,"premium":5.8,"stock_pct":3.8,"signal":"—"},
        ]
    }

@app.get("/api/signalstats")
def signal_stats():
    return {
        "total":1247,"overall_acc":58.2,"best_strategy":"强势突破","best_acc":68.5,
        "signals":[
            {"type":"强势突破","count":385,"acc":68.5,"avg_ret":3.2,"max_ret":28.5,"max_loss":-8.2,"pf":3.5,"rating":5},
            {"type":"MACD金叉","count":242,"acc":62.1,"avg_ret":2.1,"max_ret":18.2,"max_loss":-6.5,"pf":2.8,"rating":4},
            {"type":"放量突破","count":198,"acc":55.3,"avg_ret":1.5,"max_ret":15.8,"max_loss":-10.2,"pf":1.5,"rating":3},
            {"type":"资金跟随","count":266,"acc":58.9,"avg_ret":2.5,"max_ret":22.1,"max_loss":-7.8,"pf":2.8,"rating":4},
            {"type":"超跌反弹","count":156,"acc":42.8,"avg_ret":-0.8,"max_ret":12.5,"max_loss":-15.8,"pf":0.8,"rating":1},
        ]
    }

@app.get("/api/aibrief")
def ai_brief():
    return {
        "morning":{"date":"2026-08-04","prediction":"预计低开0.5-1.0%","reason":"美股三大指数齐跌>1%，A50期货跌-1.35%，人民币贬值","focus":"农业+公用事业(防御切换)，回避科技+能源"},
        "evening":{"date":"2026-08-03","summary":"大盘弱势(-0.83%)，成交缩量。农业逆势领涨(+2.3%)，科技领跌(-2.1%)","top3":"正强股份+浙江鼎力+一拖股份"}
    }

# ========== Sprint 3: 交易+风控 ==========

@app.get("/api/positions")
def positions():
    """模拟持仓"""
    return {
        "total_asset": 128450, "today_pnl": -1248, "position_pct": 62,
        "holdings": [
            {"code":"sh.603087","name":"甘李药业","cost":38.20,"price":42.15,"shares":500,"value":21075,"pnl":1975,"pnl_pct":10.3,"days":7},
            {"code":"sh.600036","name":"招商银行","cost":40.10,"price":38.91,"shares":300,"value":11673,"pnl":-357,"pnl_pct":-3.0,"days":3},
            {"code":"sh.601012","name":"隆基绿能","cost":12.50,"price":12.80,"shares":1000,"value":12800,"pnl":300,"pnl_pct":2.4,"days":15},
            {"code":"sh.600519","name":"贵州茅台","cost":1680,"price":1652,"shares":10,"value":16520,"pnl":-280,"pnl_pct":-1.7,"days":2},
            {"code":"sh.688981","name":"中芯国际","cost":52.00,"price":55.38,"shares":200,"value":11076,"pnl":676,"pnl_pct":6.5,"days":21},
        ]
    }

@app.get("/api/risk")
def risk_control():
    """风控状态"""
    return {
        "discipline_score": 85,
        "stop_loss_rate": 92,
        "weekly_violations": 3,
        "rules": [
            {"name":"单笔止损","desc":"单只亏损超-8%强制止损","value":"-8%","active":True},
            {"name":"日内最大亏损","desc":"当日累计亏损超限额停止交易","value":"-5000","active":True},
            {"name":"单票仓位上限","desc":"单只不超过总资金20%","value":"20%","active":True},
            {"name":"总仓位上限","desc":"总持仓不超过80%","value":"80%","active":True},
            {"name":"行业集中度","desc":"同行业不超过30%","value":"30%","active":False},
            {"name":"日交易频率","desc":"每日最多5次交易","value":"5次","active":False},
        ],
        "violations": [
            {"date":"07-23","msg":"单票仓位超限 — sh.603087 仓位22% > 20%"},
            {"date":"07-22","msg":"未及时止损 — sh.600886 亏损-9.2%未卖出"},
            {"date":"07-18","msg":"交易频率超限 — 当日第6次交易"},
        ],
        "stress_test": {"scenario":"大盘跌10%","estimated_loss":-8420}
    }

@app.get("/api/journal")
def trade_journal():
    """交易日志"""
    return {
        "stats": {"month_trades":47,"month_win_rate":55.3,"month_return":-3.2},
        "trades": [
            {"date":"07-23","type":"卖出","code":"sh.603087","name":"甘李药业","price":42.15,"shares":500,"pnl":1975,"reason":"达目标价","tag":"止盈","mood":"😊"},
            {"date":"07-23","type":"卖出","code":"sh.688123","name":"止损股","price":15.30,"shares":600,"pnl":-530,"reason":"跌破止损","tag":"止损","mood":"😞"},
            {"date":"07-23","type":"买入","code":"sh.600036","name":"招商银行","price":40.10,"shares":300,"pnl":0,"reason":"MACD金叉+推荐","tag":"技术突破","mood":"😐"},
            {"date":"07-22","type":"卖出","code":"sh.601012","name":"隆基绿能","price":13.05,"shares":800,"pnl":440,"reason":"反弹到位","tag":"止盈","mood":"😊"},
        ]
    }

@app.get("/api/review")
def daily_review():
    """每日复盘"""
    return {
        "stats": {"trades":3,"wins":2,"losses":1,"follow_rate":67},
        "timeline": [
            {"time":"14:22","type":"win","msg":"卖出 sh.603087 甘李药业","reason":"达到目标价42元 | +10.3% | 持有7天"},
            {"time":"11:08","type":"loss","msg":"卖出 sh.688123 止损","reason":"跌破止损线 | -5.8% | 持有3天"},
            {"time":"09:42","type":"win","msg":"买入 sh.600036 招商银行","reason":"系统推荐TOP5 + MACD金叉 | 成本40.10"},
        ],
        "ai_summary": {
            "good":"甘李药业按目标价止盈，纪律执行到位。本周第3笔按计划执行盈利的交易。",
            "improve":"688123止损略晚——信号出现后等了2天才卖出，多亏了1.2%。建议严格执行: 触发即卖。",
            "tomorrow":"关注TOP推荐的正强股份和浙江鼎力。准备38.00附近介入，止损36.50。控制仓位不超过20%。"
        }
    }

def get_raw_conn():
    return get_raw_connection()

if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
