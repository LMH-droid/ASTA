import { useState, useEffect } from 'react'
export default function ShareholderChange() {
  const [d, setD] = useState(null)
  useEffect(() => { fetch('/api/shareholder').then(r=>r.json()).then(setD) }, [])
  if (!d) return <div style={{color:'#7a7f9a',padding:40}}>加载中...</div>
  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>股东人数变化</h2>
      <div className="card"><table><thead><tr><th>代码</th><th>名称</th><th>股东人数变化</th><th>信号</th><th>近20日</th></tr></thead>
      <tbody>{d.changes.map((r,i)=>(<tr key={i} style={{background:r.bullish?'rgba(34,197,94,.03)':'rgba(239,68,68,.03)'}}><td className="mono">{r.code}</td><td>{r.name}</td><td style={{fontWeight:700,color:r.change_pct<0?'#22c55e':'#ef4444'}}>{r.change_pct>0?'+':''}{r.change_pct}% {r.change_pct<0?'↓ (集中)':'↑ (分散)'}</td><td className={`badge ${r.bullish?'bg-up':'bg-down'}`}>{r.signal}</td><td style={{fontWeight:700,color:r.pct_20d>0?'#22c55e':'#ef4444'}}>{r.pct_20d>0?'+':''}{r.pct_20d}%</td></tr>))}</tbody></table></div>
    </div>
  )
}
