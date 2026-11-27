import { useState, useEffect } from 'react'
export default function InstitutionResearch() {
  const [d, setD] = useState(null)
  useEffect(() => { fetch('/api/institution').then(r=>r.json()).then(setD) }, [])
  if (!d) return <div style={{color:'#7a7f9a',padding:40}}>加载中...</div>
  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>机构调研热度</h2>
      <div className="card"><table><thead><tr><th>代码</th><th>名称</th><th>调研次数</th><th>调研机构</th><th>调研后5日</th><th>热度</th></tr></thead>
      <tbody>{d.top_research.map((r,i)=>(<tr key={i}><td className="mono">{r.code}</td><td>{r.name}</td><td style={{fontWeight:700}}>{r.times}次</td><td style={{fontSize:10}}>{r.orgs}</td><td style={{fontWeight:700,color:r.after_5d>0?'#22c55e':'#ef4444'}}>{r.after_5d>0?'+':''}{r.after_5d}%</td><td>{'🔥'.repeat(r.heat)}</td></tr>))}</tbody></table></div>
    </div>
  )
}
