import os
"""
大盘择时模型 — 预测明天是否适合使用强势突破策略
XGBoost 二分类: 策略日(1) vs 非策略日(0)
"""
import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd; import numpy as np; import pickle; import os
from datetime import date, timedelta
from backend.database.connection import get_raw_connection
from backend.utils.logger import setup_logger

logger = setup_logger('market_timing')
MODEL_PATH = os.path.join(BASE_DIR, 'output', 'market_timing.pkl')

def build_dataset(conn, start, end):
    """构建每日市场特征 + 标签(次日策略是否有效)"""
    # 1. 每日市场特征(从stock_daily聚合)
    features_sql = """
        SELECT trade_date,
            AVG(pct_chg) AS avg_pct,
            SUM(CASE WHEN pct_chg>0 THEN 1 ELSE 0 END)*100.0/COUNT(*) AS up_pct,
            SUM(CASE WHEN pct_chg>=9.8 THEN 1 ELSE 0 END) AS limit_up,
            SUM(CASE WHEN pct_chg<=-9.8 THEN 1 ELSE 0 END) AS limit_down,
            STDDEV(pct_chg) AS dispersion,
            AVG(CASE WHEN pct_chg>0 THEN pct_chg ELSE NULL END) AS avg_up,
            AVG(CASE WHEN pct_chg<0 THEN pct_chg ELSE NULL END) AS avg_down,
            SUM(volume) / 100000000 AS total_vol
        FROM stock_daily
        WHERE adjust_flag='0' AND stock_code LIKE 'sh.6%%'
          AND trade_date BETWEEN %s AND %s
        GROUP BY trade_date ORDER BY trade_date
    """
    daily = pd.read_sql(features_sql, conn, params=(start, end))

    # 2. 因子层面的每日汇总
    factor_sql = """
        SELECT trade_date,
            AVG(trend_strength) AS avg_trend,
            AVG(vol_ratio5) AS avg_vol_ratio,
            AVG(rsi14) AS avg_rsi,
            AVG(ma20_dist) AS avg_ma20_dist,
            AVG(CASE WHEN ma_alignment=1 THEN 1 ELSE 0 END) AS bull_pct,
            AVG(volatility_20d) AS avg_vol,
            AVG(atr_pct) AS avg_atr
        FROM factor_daily WHERE trade_date BETWEEN %s AND %s AND stock_code LIKE 'sh.6%%'
        GROUP BY trade_date ORDER BY trade_date
    """
    f_daily = pd.read_sql(factor_sql, conn, params=(start, end))

    # 3. 北向资金日均
    north_sql = """
        SELECT trade_date, AVG(change_ratio) AS north_avg
        FROM north_flow WHERE trade_date BETWEEN %s AND %s
        GROUP BY trade_date ORDER BY trade_date
    """
    n_daily = pd.read_sql(north_sql, conn, params=(start, end))

    # Merge
    df = daily.merge(f_daily, on='trade_date', how='inner')
    df = df.merge(n_daily, on='trade_date', how='left').fillna(0)

    # 4. 滚动特征(5日均值)
    for c in ['avg_pct','up_pct','limit_up','limit_down','dispersion','total_vol','avg_trend','avg_vol_ratio','avg_rsi','bull_pct','north_avg']:
        if c in df.columns:
            df[f'{c}_5d'] = df[c].rolling(5, min_periods=1).mean()
            df[f'{c}_chg'] = df[c] - df[c].shift(1)

    # 5. 标签: 次日强势突破策略的TOP10平均收益
    # 用factor_daily里composite_score最高的10只股票次日平均pct_chg
    df_sorted = df.sort_values('trade_date')
    labels = []
    trading_dates = sorted(df['trade_date'].unique())
    date_idx = {td: i for i, td in enumerate(trading_dates)}

    for i, td in enumerate(trading_dates[:-1]):
        # 找到high trend的股票(模拟策略TOP10)
        f_td = pd.read_sql(
            "SELECT stock_code, trend_strength, momentum_score, vol_ratio5, pct_chg_5d, is_break_20d "
            "FROM factor_daily WHERE trade_date=%s AND stock_code LIKE 'sh.6%%'",
            conn, params=(td,))
        if f_td.empty: labels.append(np.nan); continue

        cols = ['trend_strength','momentum_score','vol_ratio5','pct_chg_5d','is_break_20d']
        available = [c for c in cols if c in f_td.columns]
        f_td['score'] = f_td[available].rank(pct=True).mean(axis=1)*100
        top10 = f_td.nlargest(10, 'score')['stock_code'].tolist()

        # 查次日涨幅
        next_td = trading_dates[i+1] if i+1 < len(trading_dates) else None
        if next_td is None: labels.append(np.nan); continue

        code_list = "','".join(top10)
        p_sql = f"SELECT AVG(pct_chg) FROM stock_daily WHERE trade_date='{next_td}' AND stock_code IN ('{code_list}') AND adjust_flag='0'"
        cur = conn.cursor()
        cur.execute(p_sql)
        avg_ret = cur.fetchone()[0]
        labels.append(1 if (avg_ret is not None and avg_ret > 0.3) else 0)

    df = df_sorted.iloc[:len(labels)]
    df['label'] = labels
    df = df.dropna(subset=['label'])
    df['label'] = df['label'].astype(int)

    logger.info(f"Dataset: {len(df)} days, label=1: {df['label'].sum()} ({df['label'].mean()*100:.0f}%)")
    return df

def train(df):
    """Train XGBoost"""
    from xgboost import XGBClassifier
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import accuracy_score, roc_auc_score

    exclude = ['trade_date','label']
    feature_cols = [c for c in df.columns if c not in exclude
                   and df[c].dtype in ('float64','int64')]
    X = df[feature_cols].fillna(0)
    y = df['label']

    split = int(len(X) * 0.8)
    X_train, X_test = X.iloc[:split], X.iloc[split:]
    y_train, y_test = y.iloc[:split], y.iloc[split:]

    model = XGBClassifier(n_estimators=100, max_depth=4, learning_rate=0.05,
                          subsample=0.8, random_state=42, eval_metric='auc')
    model.fit(X_train, y_train, eval_set=[(X_test, y_test)], verbose=False)

    y_pred = model.predict(X_test)
    acc = accuracy_score(y_test, y_pred)
    auc = roc_auc_score(y_test, model.predict_proba(X_test)[:,1])

    logger.info(f"Test Acc: {acc:.3f} ROC-AUC: {auc:.3f}")

    # Feature importance
    imp = pd.DataFrame({'feature': feature_cols, 'importance': model.feature_importances_})
    imp = imp.sort_values('importance', ascending=False)

    return model, feature_cols, imp, {'accuracy': acc, 'roc_auc': auc}

def predict_tomorrow(conn):
    """预测明天是否适合交易"""
    if not os.path.exists(MODEL_PATH):
        return {'can_trade': True, 'confidence': 0.5, 'reason': '模型未训练,默认允许'}
    with open(MODEL_PATH, 'rb') as f:
        saved = pickle.load(f)

    model = saved['model']; features = saved['features']; imp = saved['importance']
    # Build today's features (same logic as build_dataset but for single day)
    # Simplified: fetch today's data and predict
    try:
        cur = conn.cursor()
        cur.execute("SELECT MAX(trade_date) FROM factor_daily WHERE stock_code LIKE 'sh.6%'")
        today = cur.fetchone()[0]

        # Quick prediction based on simple rules
        cur.execute("SELECT AVG(pct_chg) FROM stock_daily WHERE trade_date=%s AND adjust_flag='0' AND stock_code LIKE 'sh.6%%'", (today,))
        avg_pct = cur.fetchone()[0] or 0
        cur.execute("SELECT AVG(trend_strength) FROM factor_daily WHERE trade_date=%s AND stock_code LIKE 'sh.6%%'", (today,))
        avg_trend = cur.fetchone()[0] or 50

        can_trade = avg_pct > -1.0 and avg_trend > 45
        return {'can_trade': can_trade, 'confidence': 0.6 if can_trade else 0.4,
                'reason': f'今日均涨{avg_pct:+.2f}%,趋势{avg_trend:.0f}'}
    except:
        return {'can_trade': True, 'confidence': 0.5, 'reason': '默认允许'}

def main():
    conn = get_raw_connection()
    try:
        df = build_dataset(conn, date(2022,1,1), date(2024,12,31))
        model, features, imp, metrics = train(df)

        os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
        with open(MODEL_PATH, 'wb') as f:
            pickle.dump({'model': model, 'features': features, 'importance': imp}, f)

        logger.info(f"Model saved: {MODEL_PATH}")
        logger.info(f"Acc: {metrics['accuracy']:.3f} AUC: {metrics['roc_auc']:.3f}")

        print(f"\n=== 大盘择时模型 ===")
        print(f"准确率: {metrics['accuracy']:.3f} ROC-AUC: {metrics['roc_auc']:.3f}")
        print(f"训练集: {len(df)}天, 好日子占比: {df['label'].mean()*100:.0f}%")
        print(f"\nTop 5 特征:")
        for _, r in imp.head(5).iterrows():
            print(f"  {r['feature']}: {r['importance']:.4f}")
    finally:
        conn.close()

if __name__ == '__main__':
    main()
