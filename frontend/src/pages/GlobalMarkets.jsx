import { useState, useEffect } from 'react'
const mk = (data, title) => (
  <div><h4 style={{fontSize:11,color:'#7a7f9a',marginBottom:6}}>{title}</h4>
    {data.map((d,i)=>(
      <div key={i} style={{display:'flex',justifyContent:'space-between',padding:'4px 0',fontSize:12}}>
        <span>{d.name}</span><span className="mono" style={{fontWeight:600,color:d.up?'#22c55e':'#ef4444'}}>{d.pct>0?'+':''}{d.pct}%</span>
      </div>
    ))}
  </div>
)
export default function GlobalMarkets() {
  const [data, setData] = useState(null)
  useEffect(() => { fetch('/api/global').then(r=>r.json()).then(setData) }, [])
  if (!data) return <div style={{color:'#7a7f9a',padding:40}}>加载中...</div>
  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>全球行情</h2>
      <div className="grid g4" style={{marginBottom:12}}>
        <div className="card">{mk(data.us,'美股')}</div>
        <div className="card">{mk(data.asia,'亚太')}</div>
        <div className="card">{mk(data.europe,'欧洲')}</div>
        <div className="card">{mk(data.commodities,'商品外汇')}</div>
      </div>
      <div className="card" style={{marginBottom:12,border:'2px solid rgba(245,158,11,.3)',background:'rgba(245,158,11,.04)'}}>
        <h3 style={{fontSize:13,marginBottom:8}}>A股情绪预判</h3>
        <div className="grid g3">
          <div style={{textAlign:'center'}}><div style={{fontSize:10,color:'#7a7f9a'}}>全球情绪</div><div style={{fontSize:28,fontWeight:700,color:'#ef4444'}}>偏空</div></div>
          <div>
            <div style={{fontSize:10,color:'#7a7f9a',marginBottom:4}}>关键信号</div>
            {data.a_share_prediction.signals.map((s,i)=>(<div key={i} className="alert-row danger" style={{fontSize:10,margin:'2px 0'}}>{s}</div>))}
          </div>
          <div>
            <div style={{fontSize:10,color:'#7a7f9a',marginBottom:4}}>影响板块</div>
            {data.a_share_prediction.affected_sectors.map((s,i)=>(<div key={i} style={{fontSize:10,color:'#ef4444',margin:'2px 0'}}>❌ {s}</div>))}
          </div>
        </div>
      </div>
    </div>
  )
}
