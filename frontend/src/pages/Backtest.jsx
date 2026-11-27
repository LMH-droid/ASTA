import { useState, useEffect } from 'react'
export default function Backtest() {
  const [data, setData] = useState(null)
  useEffect(() => { fetch('/api/backtest').then(r=>r.json()).then(setData) }, [])
  if (!data) return <div style={{color:'#7a7f9a',padding:40}}>加载中...</div>
  const m = data.metrics
  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:8}}>策略回测</h2><div style={{fontSize:10,color:'#7a7f9a',marginBottom:12}}>最优参数: {data.best_params}</div>
      <div className="grid g4" style={{marginBottom:12}}>
        {[{l:'胜率',v:m.win_rate+'%',c:m.win_rate>=45?'#22c55e':'#ef4444'},{l:'盈亏比',v:m.profit_factor,c:m.profit_factor>=2?'#22c55e':'#f59e0b'},{l:'最大回撤',v:m.max_drawdown+'%',c:Math.abs(m.max_drawdown)<20?'#22c55e':'#ef4444'},{l:'平均收益',v:'+'+m.avg_return+'%',c:'#22c55e'}].map(d=>(
          <div key={d.l} className="card" style={{textAlign:'center'}}><div style={{fontSize:10,color:'#7a7f9a'}}>{d.l}</div><div className="mono" style={{fontSize:24,fontWeight:700,color:d.c}}>{d.v}</div></div>
        ))}
      </div>
      <div className="grid g2">
        <div className="card"><h3 style={{fontSize:13,marginBottom:8}}>年度表现</h3>
          <table><thead><tr><th>年份</th><th>交易数</th><th>胜率</th><th>平均收益</th></tr></thead>
          <tbody>{data.annual.map(a=>(<tr key={a.year}><td>{a.year}</td><td>{a.trades}</td><td style={{color:a.win_rate>=45?'#22c55e':'#ef4444'}}>{a.win_rate}%</td><td style={{color:a.avg>0?'#22c55e':'#ef4444'}}>{a.avg>0?'+':''}{a.avg}%</td></tr>))}</tbody></table>
        </div>
        <div className="card"><h3 style={{fontSize:13,marginBottom:8}}>优化建议</h3>
          <div className="insight-box red" style={{padding:10,background:'rgba(239,68,68,.04)',borderLeft:'3px solid #ef4444',borderRadius:4,fontSize:12}}>{data.optimization_note}</div>
        </div>
      </div>
    </div>
  )
}
