import { useState, useEffect } from 'react'
export default function ConvertibleBond() {
  const [d, setD] = useState(null)
  useEffect(() => { fetch('/api/convertible').then(r=>r.json()).then(setD) }, [])
  if (!d) return <div style={{color:'#7a7f9a',padding:40}}>加载中...</div>
  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>可转债联动</h2>
      <div className="card"><table><thead><tr><th>转债</th><th>正股</th><th>转债价</th><th>溢价率</th><th>正股涨跌</th><th>套利信号</th></tr></thead>
      <tbody>{d.bonds.map((b,i)=>(<tr key={i}><td style={{fontWeight:600}}>{b.name}</td><td>{b.stock}</td><td>{b.bond_price}</td><td style={{fontWeight:700,color:b.premium<0?'#22c55e':'#ef4444'}}>{b.premium>0?'+':''}{b.premium}%</td><td style={{fontWeight:700,color:b.stock_pct>0?'#22c55e':'#ef4444'}}>{b.stock_pct>0?'+':''}{b.stock_pct}%</td><td><span className={`badge ${b.signal.includes('套利')?'bg-up':'bg-tag'}`}>{b.signal||'—'}</span></td></tr>))}</tbody></table></div>
    </div>
  )
}
