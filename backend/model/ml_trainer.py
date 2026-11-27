"""
ASTA Phase 5 - XGBoost 机器学习模型

目标: 预测股票未来5交易日上涨概率

训练数据: factor_daily (94因子) → label (未来5日涨跌)
模型: XGBoost 分类器
输出: 每只股票每日的上涨概率 (0-100)
"""
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import numpy as np
import pickle
import os
from datetime import date, timedelta
from typing import Tuple, Optional

from backend.database.connection import get_raw_connection
from backend.utils.logger import setup_logger

logger = setup_logger('ml_trainer')

# 模型保存路径
MODEL_DIR = os.path.join(os.path.dirname(__file__), '..', '..', 'output')
MODEL_PATH = os.path.join(MODEL_DIR, 'xgboost_v1.pkl')
ENCODER_PATH = os.path.join(MODEL_DIR, 'scaler_v1.pkl')

# 特征列（排除非因子列）
EXCLUDE_COLS = ['trade_date', 'stock_code', 'created_at', 'updated_at',
                'limit_up_type', 'is_limit_up', 'is_limit_down',
                'yesterday_close', 'amount']


class MLTrainer:
    """XGBoost 训练器"""

    def __init__(self):
        self.model = None
        self.scaler = None
        self.feature_cols = None
        self.feature_importance = None

    def build_dataset(self, conn, start_date: date, end_date: date,
                      forward_days: int = 5) -> Tuple[pd.DataFrame, pd.Series]:
        """
        构建训练数据集 (pandas groupby.shift 向量化，秒级完成)
        """
        logger.info(f"构建数据集: {start_date} ~ {end_date}, forward={forward_days}天")

        # 加载因子
        # 采样500K条避免内存溢出 (2.94M全量太大)
        fsql = """
            SELECT * FROM factor_daily
            WHERE trade_date BETWEEN %s AND %s AND stock_code LIKE 'sh.6%%'
              AND RAND() < 0.17
            LIMIT 500000
        """
        df = pd.read_sql(fsql, conn, params=(start_date, end_date))
        logger.info(f"因子(采样): {len(df)} 条")

        # 只加载采样因子中涉及的股票和日期范围的收盘价
        end_ext = end_date + timedelta(days=forward_days + 30)
        sample_codes = df['stock_code'].unique().tolist()
        code_list = "','".join(sample_codes[:500])  # 取前500只
        psql = f"""
            SELECT trade_date, stock_code, close FROM stock_daily
            WHERE trade_date BETWEEN %s AND %s
              AND stock_code IN ('{code_list}')
              AND adjust_flag='2'
            ORDER BY stock_code, trade_date
        """
        prices = pd.read_sql(psql, conn, params=(start_date, end_ext))

        # 合并当日收盘价
        df = df.merge(prices, on=['trade_date', 'stock_code'], how='inner', suffixes=('', '_current'))

        # 按股票分组，shift得到forward_days日后的收盘价
        prices_sorted = prices.sort_values(['stock_code', 'trade_date'])
        prices_sorted['future_close'] = prices_sorted.groupby('stock_code')['close'].shift(-forward_days)

        # 合并future close
        df = df.merge(
            prices_sorted[['trade_date', 'stock_code', 'future_close']],
            on=['trade_date', 'stock_code'], how='inner'
        )

        # 标签: 1 if future_close > close, else 0
        df['label'] = (df['future_close'] > df['close']).astype(int)
        df = df.dropna(subset=['label'])

        # 特征列
        feature_cols = [c for c in df.columns
                       if c not in EXCLUDE_COLS
                       and c != 'label' and c != 'future_close'
                       and df[c].dtype in ('float64', 'int64', 'float32', 'int32')
                       and not c.startswith('_')]
        self.feature_cols = feature_cols

        X = df[feature_cols].copy()
        y = df['label'].copy()

        logger.info(f"特征: {len(feature_cols)}个, 样本: {len(X)}, 正例: {y.sum()} ({y.mean()*100:.1f}%)")
        return X, y

    def train(self, X: pd.DataFrame, y: pd.Series,
              test_size: float = 0.2) -> dict:
        """训练XGBoost模型"""
        from xgboost import XGBClassifier
        from sklearn.preprocessing import StandardScaler
        from sklearn.model_selection import train_test_split
        from sklearn.metrics import (accuracy_score, precision_score,
                                      recall_score, roc_auc_score, f1_score)

        # 按时间分割（后20%作为测试集）
        split_idx = int(len(X) * (1 - test_size))
        X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
        y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]

        logger.info(f"训练集: {len(X_train)}, 测试集: {len(X_test)}")

        # 标准化
        self.scaler = StandardScaler()
        X_train_scaled = self.scaler.fit_transform(X_train.fillna(0))
        X_test_scaled = self.scaler.transform(X_test.fillna(0))

        # 训练XGBoost
        self.model = XGBClassifier(
            n_estimators=200,
            max_depth=6,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            min_child_weight=3,
            gamma=0.1,
            reg_alpha=0.1,
            reg_lambda=1.0,
            scale_pos_weight=(len(y_train) - y_train.sum()) / max(y_train.sum(), 1),
            random_state=42,
            n_jobs=-1,
            eval_metric='auc',
        )

        self.model.fit(
            X_train_scaled, y_train,
            eval_set=[(X_test_scaled, y_test)],
            verbose=False,
        )

        # 预测
        y_pred = self.model.predict(X_test_scaled)
        y_prob = self.model.predict_proba(X_test_scaled)[:, 1]

        # 评估
        metrics = {
            'accuracy': accuracy_score(y_test, y_pred),
            'precision': precision_score(y_test, y_pred),
            'recall': recall_score(y_test, y_pred),
            'f1': f1_score(y_test, y_pred),
            'roc_auc': roc_auc_score(y_test, y_prob),
            'train_samples': len(X_train),
            'test_samples': len(X_test),
            'positive_rate': y_test.mean(),
        }

        # 特征重要性
        importance = pd.DataFrame({
            'feature': self.feature_cols,
            'importance': self.model.feature_importances_
        }).sort_values('importance', ascending=False)
        self.feature_importance = importance

        for k, v in metrics.items():
            logger.info(f"  {k}: {v}")

        return metrics

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        """预测上涨概率"""
        if self.model is None or self.scaler is None:
            raise RuntimeError("模型未训练")
        X_scaled = self.scaler.transform(X[self.feature_cols].fillna(0))
        return self.model.predict_proba(X_scaled)[:, 1]

    def save(self):
        """保存模型"""
        os.makedirs(MODEL_DIR, exist_ok=True)
        with open(MODEL_PATH, 'wb') as f:
            pickle.dump({
                'model': self.model,
                'scaler': self.scaler,
                'feature_cols': self.feature_cols,
                'feature_importance': self.feature_importance,
            }, f)
        logger.info(f"模型已保存: {MODEL_PATH}")

    def load(self) -> bool:
        """加载模型"""
        if not os.path.exists(MODEL_PATH):
            return False
        with open(MODEL_PATH, 'rb') as f:
            data = pickle.load(f)
            self.model = data['model']
            self.scaler = data['scaler']
            self.feature_cols = data['feature_cols']
            self.feature_importance = data.get('feature_importance')
        return True

    def print_top_features(self, n: int = 20):
        """打印TOP特征"""
        if self.feature_importance is None:
            return
        print(f"\n--- TOP {n} 特征 ---")
        for _, row in self.feature_importance.head(n).iterrows():
            print(f"  {row['feature']:25s}: {row['importance']:.4f}")


def main():
    conn = get_raw_connection()
    try:
        trainer = MLTrainer()

        # 训练数据: 2020-2024
        X, y = trainer.build_dataset(conn, date(2020, 1, 1), date(2024, 12, 31))

        if X.empty:
            logger.error("无训练数据")
            return

        # 训练
        metrics = trainer.train(X, y)
        trainer.print_top_features(20)
        trainer.save()

        # 输出评估
        print(f"\n{'='*50}")
        print(f"  XGBoost 模型训练完成")
        print(f"{'='*50}")
        print(f"  ROC-AUC:    {metrics['roc_auc']:.4f}")
        print(f"  准确率:     {metrics['accuracy']:.4f}")
        print(f"  精确率:     {metrics['precision']:.4f}")
        print(f"  召回率:     {metrics['recall']:.4f}")
        print(f"  F1:         {metrics['f1']:.4f}")
        print(f"{'='*50}")

    finally:
        conn.close()


if __name__ == '__main__':
    main()
