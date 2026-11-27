import { useState } from 'react'
export default function MultiCycle() {
  const [code, setCode] = useState('sh.603976')
  const [data, setData] = useState(null)
  const analyze = () => fetch(`/api/multicycle/${code}`).then(r=>r.json()).then(setData)
  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>多周期共振</h2>
      <div className="card" style={{marginBottom:12,display:'flex',gap:8}}>
        <input value={code} onChange={e=>setCode(e.target.value)} style={{width:160}} onKeyDown={e=>e.key==='Enter'&&analyze()}/>
        <button className="btn btn-primary btn-sm" onClick={analyze}>分析</button>
      </div>
      {data && (
        <>
          <div className="grid g2" style={{marginBottom:12}}>
            {data.cycles.map(c=>(
              <div key={c.name} className="card" style={{borderLeft:`4px solid ${c.color}`}}>
                <h4 style={{fontSize:12}}>{c.name}</h4>
                <div className="chart-placeholder" style={{height:100,margin:'8px 0'}}/>
                <div style={{fontSize:11,color:c.color}}>{c.signal}</div>
                <span className="badge" style={{background:c.status==='强势'?'rgba(34,197,94,.15)':c.status==='盘整'?'rgba(245,158,11,.15)':'rgba(239,68,68,.15)',color:c.status==='强势'?'#22c55e':c.status==='盘整'?'#f59e0b':'#ef4444'}}>{c.status}</span>
              </div>
            ))}
          </div>
          <div className="card" style={{textAlign:'center',background:'rgba(34,197,94,.04)',border:'1px solid rgba(34,197,94,.2)',padding:14}}>
            <strong style={{color:'#22c55e'}}>✅ {data.resonance}</strong>
          </div>
        </>
      )}
    </div>
  )
}
