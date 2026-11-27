import { useState, useEffect } from 'react'
export default function TradeJournal() {
  const [data, setData] = useState(null)
  useEffect(() => { fetch('/api/journal').then(r=>r.json()).then(setData) }, [])
  if (!data) return <div style={{color:'#7a7f9a',padding:40}}>加载中...</div>
  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>交易日志</h2>
      <div className="grid g3" style={{marginBottom:12}}>
        <div className="card" style={{textAlign:'center'}}><div className="mono" style={{fontSize:20,fontWeight:700}}>{data.stats.month_trades}笔</div><div style={{fontSize:10,color:'#7a7f9a'}}>本月交易</div></div>
        <div className="card" style={{textAlign:'center'}}><div className="mono" style={{fontSize:20,fontWeight:700,color:data.stats.month_win_rate>=50?'#22c55e':'#ef4444'}}>{data.stats.month_win_rate}%</div><div style={{fontSize:10,color:'#7a7f9a'}}>本月胜率</div></div>
        <div className="card" style={{textAlign:'center'}}><div className="mono" style={{fontSize:20,fontWeight:700,color:data.stats.month_return>=0?'#22c55e':'#ef4444'}}>{data.stats.month_return}%</div><div style={{fontSize:10,color:'#7a7f9a'}}>本月收益</div></div>
      </div>
      <div className="card">
        <table><thead><tr><th>日期</th><th>类型</th><th>代码</th><th>名称</th><th>价格</th><th>数量</th><th>盈亏</th><th>原因</th><th>标签</th><th>心态</th></tr></thead>
        <tbody>{data.trades.map((t,i)=>(
          <tr key={i}><td>{t.date}</td>
            <td style={{color:t.type==='买入'?'#5b8def':t.pnl>0?'#22c55e':'#ef4444'}}>{t.type}</td>
            <td className="mono">{t.code}</td><td>{t.name}</td><td>{t.price}</td><td>{t.shares}</td>
            <td style={{fontWeight:700,color:t.pnl>0?'#22c55e':t.pnl<0?'#ef4444':'#7a7f9a'}}>{t.pnl>0?'+':''}{t.pnl||'—'}</td>
            <td style={{fontSize:10,color:'#7a7f9a'}}>{t.reason}</td>
            <td><span className={`badge ${t.tag.includes('止盈')||t.tag.includes('突破')?'bg-up':t.tag.includes('止损')?'bg-down':'bg-tag'}`}>{t.tag}</span></td>
            <td>{t.mood}</td></tr>
        ))}</tbody></table>
      </div>
    </div>
  )
}
