import { useState, useEffect } from 'react'
export default function SignalStats() {
  const [d, setD] = useState(null)
  useEffect(() => { fetch('/api/signalstats').then(r=>r.json()).then(setD) }, [])
  if (!d) return <div style={{color:'#7a7f9a',padding:40}}>加载中...</div>
  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>信号准确率统计</h2>
      <div className="grid g4" style={{marginBottom:12}}>
        {[{l:'总信号数',v:d.total},{l:'整体准确率',v:d.overall_acc+'%',c:'#22c55e'},{l:'最佳策略',v:d.best_strategy,c:'#5b8def'},{l:'最佳准确率',v:d.best_acc+'%',c:'#f59e0b'}].map((s,i)=>(<div key={i} className="card" style={{textAlign:'center'}}><div style={{fontSize:10,color:'#7a7f9a'}}>{s.l}</div><div className="mono" style={{fontSize:22,fontWeight:700,color:s.c||'#e2e4f0'}}>{s.v}</div></div>))}
      </div>
      <div className="card"><table><thead><tr><th>信号类型</th><th>信号数</th><th>准确率</th><th>平均收益</th><th>最大收益</th><th>最大亏损</th><th>盈亏比</th><th>评价</th></tr></thead>
      <tbody>{d.signals.map((s,i)=>(<tr key={i}><td>{s.type}</td><td>{s.count}</td><td style={{fontWeight:700,color:s.acc>=55?'#22c55e':s.acc>=45?'#f59e0b':'#ef4444'}}>{s.acc}%</td><td style={{color:s.avg_ret>0?'#22c55e':'#ef4444'}}>{s.avg_ret>0?'+':''}{s.avg_ret}%</td><td style={{color:'#22c55e'}}>+{s.max_ret}%</td><td style={{color:'#ef4444'}}>{s.max_loss}%</td><td>{s.pf}</td><td>{'⭐'.repeat(s.rating)}</td></tr>))}</tbody></table></div>
    </div>
  )
}
