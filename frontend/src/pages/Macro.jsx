import { useState, useEffect } from 'react'
export default function Macro() {
  const [d, setD] = useState(null)
  useEffect(() => { fetch('/api/macro').then(r=>r.json()).then(setD) }, [])
  if (!d) return <div style={{color:'#7a7f9a',padding:40}}>加载中...</div>
  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>宏观经济</h2>
      <div className="grid g3" style={{marginBottom:12}}>
        {d.indicators.map((i,k)=>(<div key={k} className="card" style={{textAlign:'center'}}><div style={{fontSize:10,color:'#7a7f9a'}}>{i.name}</div><div className="mono" style={{fontSize:24,fontWeight:700,color:i.color}}>{i.value}</div><div style={{fontSize:10,color:'#7a7f9a'}}>{i.note}</div></div>))}
      </div>
      <div className="card"><h3 style={{fontSize:13,marginBottom:8}}>A股影响矩阵</h3>
        <table><thead><tr><th>指标</th><th>状态</th><th>影响</th><th>说明</th></tr></thead>
        <tbody>{d.impact.map((i,k)=>(<tr key={k}><td>{i.indicator}</td><td style={{color:i.status.includes('利空')?'#ef4444':'#22c55e',fontWeight:600}}>{i.status}</td><td style={{fontWeight:700,color:i.effect.includes('+')?'#22c55e':'#ef4444'}}>{i.effect}</td><td style={{fontSize:10,color:'#7a7f9a'}}>{i.detail}</td></tr>))}</tbody></table>
      </div>
    </div>
  )
}
