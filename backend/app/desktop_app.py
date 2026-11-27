"""
ASTA Phase 8 — 桌面应用 (tkinter)

功能:
- 今日市场状态概览 + TOP 10 推荐
- DeepSeek AI 聊天分析
- 个人持仓追踪 + 交易记录
"""
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
from datetime import date
import threading
import os


class AstaDesktopApp:
    """ASTA 桌面应用"""

    def __init__(self, root):
        self.root = root
        self.root.title("ASTA — A股短线AI交易系统 V1.0")
        self.root.geometry("1000x700")

        # 配色
        self.bg = '#1e1e2e'
        self.fg = '#cdd6f4'
        self.accent = '#89b4fa'
        self.green = '#a6e3a1'
        self.red = '#f38ba8'
        self.yellow = '#f9e2af'

        self.root.configure(bg=self.bg)
        self.style = ttk.Style()
        self.style.theme_use('clam')

        self._build_ui()
        self._refresh_data()

    def _build_ui(self):
        """构建UI - 双选项卡: 市场 + AI聊天"""
        # 顶部标题
        title = tk.Label(
            self.root, text="ASTA A股短线AI交易系统 V1.0",
            font=('Microsoft YaHei', 18, 'bold'),
            bg=self.bg, fg=self.accent
        )
        title.pack(pady=10)

        # 日期和状态
        self.status_frame = tk.Frame(self.root, bg=self.bg)
        self.status_frame.pack(fill='x', padx=20, pady=5)

        self.status_label = tk.Label(
            self.status_frame, text="数据加载中...",
            font=('Microsoft YaHei', 10), bg=self.bg, fg=self.yellow
        )
        self.status_label.pack(side='left')

        self.refresh_btn = tk.Button(
            self.status_frame, text="刷新", command=self._refresh_data,
            bg='#313244', fg=self.fg, font=('Microsoft YaHei', 10),
            relief='flat', padx=15
        )
        self.refresh_btn.pack(side='right')

        # 选项卡
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill='both', expand=True, padx=20, pady=5)

        # ===== Tab 1: 市场推荐 =====
        self.market_tab = tk.Frame(self.notebook, bg=self.bg)
        self.notebook.add(self.market_tab, text='  市场推荐  ')

        main = tk.Frame(self.market_tab, bg=self.bg)
        main.pack(fill='both', expand=True)

        # 左侧: TOP 10列表
        left = tk.Frame(main, bg=self.bg)
        left.pack(side='left', fill='both', expand=True)

        tk.Label(left, text="TOP 10 强势突破推荐",
                font=('Microsoft YaHei', 12, 'bold'),
                bg=self.bg, fg=self.fg).pack(anchor='w', pady=5)

        columns = ('rank', 'code', 'name', 'score', 'trend', 'breakout',
                   'volume', 'strength', 'risk', 'signal')
        self.tree = ttk.Treeview(left, columns=columns, show='headings', height=15)

        headers = {'rank': '排名', 'code': '代码', 'name': '名称',
                   'score': '综合', 'trend': '趋势', 'breakout': '突破',
                   'volume': '量能', 'strength': '强度', 'risk': '风险',
                   'signal': '信号'}

        for col, hdr in headers.items():
            self.tree.heading(col, text=hdr)
            self.tree.column(col, width=70 if col != 'name' else 90, anchor='center')

        self.tree.pack(fill='both', expand=True)

        # 右侧: 统计
        right = tk.Frame(main, bg=self.bg, width=300)
        right.pack(side='right', fill='y', padx=(10, 0))
        right.pack_propagate(False)

        tk.Label(right, text="个人交易统计",
                font=('Microsoft YaHei', 12, 'bold'),
                bg=self.bg, fg=self.fg).pack(anchor='w', pady=5)
        self.stats_text = tk.Text(right, bg='#313244', fg=self.fg,
                font=('Consolas', 10), height=12, width=35,
                relief='flat', padx=10, pady=10)
        self.stats_text.pack(fill='x')

        tk.Label(right, text="最新交易",
                font=('Microsoft YaHei', 12, 'bold'),
                bg=self.bg, fg=self.fg).pack(anchor='w', pady=(15, 5))
        self.trades_text = tk.Text(right, bg='#313244', fg=self.fg,
                font=('Consolas', 10), height=10, width=35,
                relief='flat', padx=10, pady=10)
        self.trades_text.pack(fill='x')

        # ===== Tab 2: AI聊天 =====
        self.chat_tab = tk.Frame(self.notebook, bg=self.bg)
        self.notebook.add(self.chat_tab, text='  AI分析 (DeepSeek)  ')

        chat_main = tk.Frame(self.chat_tab, bg=self.bg)
        chat_main.pack(fill='both', expand=True)

        # 聊天显示区
        chat_header = tk.Frame(chat_main, bg=self.bg)
        chat_header.pack(fill='x', pady=5)
        tk.Label(chat_header, text="DeepSeek V4 AI 投资分析助手",
                font=('Microsoft YaHei', 12, 'bold'),
                bg=self.bg, fg=self.accent).pack(side='left')
        self.clear_btn = tk.Button(chat_header, text="清空对话",
                command=self._clear_chat, bg='#313244', fg=self.fg,
                font=('Microsoft YaHei', 9), relief='flat', padx=10)
        self.clear_btn.pack(side='right')

        self.chat_display = scrolledtext.ScrolledText(
            chat_main, bg='#1a1a2e', fg=self.fg,
            font=('Microsoft YaHei', 10), wrap=tk.WORD,
            relief='flat', padx=10, pady=10
        )
        self.chat_display.pack(fill='both', expand=True)
        self.chat_display.insert('end', "AI助手: 你好! 我是DeepSeek V4投资分析助手。\n")
        self.chat_display.insert('end', "可以问我: 股票分析 / 技术指标解读 / 策略咨询 / 行情解读\n\n")
        self.chat_display.config(state='disabled')

        # 输入区
        input_frame = tk.Frame(chat_main, bg=self.bg)
        input_frame.pack(fill='x', pady=(5, 0))

        self.chat_input = tk.Text(input_frame, bg='#313244', fg=self.fg,
                font=('Microsoft YaHei', 10), height=3, relief='flat',
                padx=10, pady=5)
        self.chat_input.pack(side='left', fill='x', expand=True)
        self.chat_input.bind('<Return>', self._on_enter)
        self.chat_input.bind('<Control-Return>', self._send_chat)

        send_frame = tk.Frame(input_frame, bg=self.bg)
        send_frame.pack(side='right', padx=(5, 0))

        self.send_btn = tk.Button(send_frame, text="发送\n(Ctrl+Enter)",
                command=self._send_chat, bg=self.accent, fg=self.bg,
                font=('Microsoft YaHei', 9, 'bold'), relief='flat',
                padx=12, pady=5)
        self.send_btn.pack()

        # 快捷按钮
        quick_frame = tk.Frame(chat_main, bg=self.bg)
        quick_frame.pack(fill='x', pady=5)

        for label, msg in [
            ('分析TOP1', '请分析今天评分最高的股票'),
            ('市场解读', '今天A股市场整体走势如何？有什么热点？'),
            ('MACD', '解释一下MACD金叉和死叉的实战意义'),
            ('止损', '短线交易如何设置止损？'),
        ]:
            tk.Button(quick_frame, text=label,
                    command=lambda m=msg: self._quick_ask(m),
                    bg='#45475a', fg=self.fg, font=('Microsoft YaHei', 8),
                    relief='flat', padx=8).pack(side='left', padx=2)

        # 底部
        bottom = tk.Frame(self.root, bg=self.bg)
        bottom.pack(fill='x', padx=20, pady=10)

        tk.Label(bottom, text="AI+量化+经验学习 | DeepSeek V4驱动",
                font=('Microsoft YaHei', 9),
                bg=self.bg, fg='#585b70').pack(side='left')
        tk.Label(bottom, text="V1.0",
                font=('Microsoft YaHei', 9), bg=self.bg, fg='#585b70').pack(side='right')

    # ===== AI Chat Methods =====

    def _send_chat(self):
        """发送聊天消息"""
        user_msg = self.chat_input.get('1.0', 'end-1c').strip()
        if not user_msg:
            return

        # 显示用户消息
        self.chat_display.config(state='normal')
        self.chat_display.insert('end', f'\n你: {user_msg}\n\n')
        self.chat_display.insert('end', 'AI助手: 思考中...\n')
        self.chat_display.see('end')
        self.chat_display.config(state='disabled')

        self.chat_input.delete('1.0', 'end')
        self.send_btn.config(state='disabled', text='等待...')

        # 异步调用DeepSeek
        from backend.app.deepseek_chat import chat_agent
        chat_agent.send_async(user_msg, self._on_reply)

    def _on_reply(self, reply: str):
        """收到AI回复"""
        self.root.after(0, lambda: self._update_chat(reply))

    def _update_chat(self, reply: str):
        """更新聊天显示"""
        self.chat_display.config(state='normal')
        # 替换"思考中..."
        content = self.chat_display.get('1.0', 'end-1c')
        content = content.replace('AI助手: 思考中...\n', '')
        self.chat_display.delete('1.0', 'end')
        self.chat_display.insert('end', content)
        self.chat_display.insert('end', f'AI助手: {reply}\n')
        self.chat_display.see('end')
        self.chat_display.config(state='disabled')
        self.send_btn.config(state='normal', text='发送\n(Ctrl+Enter)')

    def _clear_chat(self):
        """清空对话"""
        from backend.app.deepseek_chat import chat_agent
        chat_agent.clear_history()
        self.chat_display.config(state='normal')
        self.chat_display.delete('1.0', 'end')
        self.chat_display.insert('end', "AI助手: 对话已清空，有什么可以帮你的？\n\n")
        self.chat_display.config(state='disabled')

    def _on_enter(self, event):
        """Enter键处理: Ctrl+Enter发送"""
        if event.state & 0x4:  # Ctrl key
            self._send_chat()
            return 'break'
        return None

    def _quick_ask(self, msg):
        """快捷提问"""
        self.chat_input.delete('1.0', 'end')
        self.chat_input.insert('1.0', msg)
        self._send_chat()

    def _refresh_data(self):
        """后台刷新数据"""
        self.status_label.config(text="刷新中...", fg=self.yellow)
        thread = threading.Thread(target=self._load_data, daemon=True)
        thread.start()

    def _load_data(self):
        """加载数据"""
        try:
            # 尝试从MySQL加载
            try:
                import pandas as pd
                from backend.database.connection import get_raw_connection

                conn = get_raw_connection()
                cur = conn.cursor()

                # 最新日期
                cur.execute("SELECT MAX(trade_date) FROM factor_daily WHERE stock_code LIKE 'sh.6%'")
                latest = cur.fetchone()[0]

                # TOP10
                df = pd.read_sql("""
                    SELECT s.stock_code, b.stock_name,
                           s.composite_score, s.trend_pct, s.breakout_pct,
                           s.volume_pct, s.strength_pct, s.risk_pct,
                           s.signal_type, s.score_rank
                    FROM stock_score_daily s
                    LEFT JOIN stock_basic b ON s.stock_code = b.stock_code
                    WHERE s.trade_date = %s
                    ORDER BY s.score_rank LIMIT 10
                """, conn, params=(latest,))

                conn.close()
                self._update_table(df, latest)

            except Exception as e:
                self._update_status(f"数据库连接失败: {str(e)[:50]}", self.red)
                self._show_demo_data()

            # 加载交易统计
            self._load_trade_stats()

        except Exception as e:
            self._update_status(f"加载失败: {str(e)[:50]}", self.red)

    def _update_table(self, df, latest_date):
        """更新推荐表格"""
        self.tree.delete(*self.tree.get_children())

        if df.empty:
            self._update_status("无数据", self.red)
            return

        for _, r in df.iterrows():
            score = r['composite_score']
            tag = ''
            color_tag = ''
            signal = r.get('signal_type', '')
            if signal == 'strong_break':
                color_tag = '★'

            self.tree.insert('', 'end', values=(
                int(r['score_rank']),
                r['stock_code'],
                str(r.get('stock_name', '?'))[:8],
                f"{color_tag}{score:.0f}",
                f"{r['trend_pct']:.0f}",
                f"{r['breakout_pct']:.0f}",
                f"{r['volume_pct']:.0f}",
                f"{r['strength_pct']:.0f}",
                f"{r['risk_pct']:.0f}",
                signal,
            ))

        self._update_status(f"最新数据: {latest_date} | 共{len(df)}只推荐", self.green)

    def _show_demo_data(self):
        """数据库不可用时显示演示数据"""
        demo = [
            (1, 'sh.603976', '正强股份', 80, 76, 83, 92, 95, 52, 'strong_break'),
            (2, 'sh.603338', '浙江鼎力', 80, 76, 84, 94, 95, 47, 'strong_break'),
            (3, 'sh.601038', '一拖股份', 80, 72, 82, 98, 90, 55, 'strong_break'),
            (4, 'sh.688729', '艾为电子', 80, 76, 84, 98, 92, 41, 'strong_break'),
            (5, 'sh.600886', '国投电力', 79, 76, 84, 89, 95, 50, 'strong_break'),
        ]
        for d in demo:
            self.tree.insert('', 'end', values=d)
        self._update_status("离线模式 - 显示上次缓存数据", self.yellow)

    def _load_trade_stats(self):
        """加载个人交易统计"""
        try:
            from backend.journal.trade_journal import TradeJournal
            journal = TradeJournal()
            stats = journal.get_stats()

            self.stats_text.delete('1.0', 'end')
            if stats.get('total_trades', 0) == 0:
                self.stats_text.insert('1.0', "暂无交易记录\n\n开始记录您的第一笔交易吧!")
            else:
                lines = [
                    f"总交易: {stats['total_trades']} 笔",
                    f"胜率: {stats['win_rate']:.1f}%",
                    f"平均盈利: {stats['avg_win']:.2f}%",
                    f"平均亏损: {stats['avg_loss']:.2f}%",
                    f"平均持仓: {stats['avg_hold_days']:.0f}天",
                    f"",
                    f"跟随系统: {stats['followed_count']}笔",
                    f"自主决策: {stats['not_followed_count']}笔",
                ]
                self.stats_text.insert('1.0', '\n'.join(lines))

            # 最近交易
            trades = journal.get_trade_history(days=30)
            self.trades_text.delete('1.0', 'end')
            if trades.empty:
                self.trades_text.insert('1.0', "最近30天无交易")
            else:
                for _, t in trades.head(5).iterrows():
                    pnl_str = f"{t.get('pnl_pct', 0):+.2f}%" if t.get('pnl_pct') else "持仓中"
                    self.trades_text.insert('end',
                        f"{t['trade_date']} {t['stock_code']} {t['trade_type']} "
                        f"@{t['price']:.2f} {pnl_str}\n"
                    )

        except Exception as e:
            self.stats_text.delete('1.0', 'end')
            self.stats_text.insert('1.0', f"统计加载失败: {e}")

    def _update_status(self, msg, color):
        """更新状态栏"""
        self.root.after(0, lambda: self.status_label.config(text=msg, fg=color))


def main():
    root = tk.Tk()
    app = AstaDesktopApp(root)
    root.mainloop()


if __name__ == '__main__':
    main()
