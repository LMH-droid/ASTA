import { useState, useEffect } from 'react'
export default function AIBrief() {
  const [d, setD] = useState(null)
  useEffect(() => { fetch('/api/aibrief').then(r=>r.json()).then(setD) }, [])
  if (!d) return <div style={{color:'#7a7f9a',padding:40}}>加载中...</div>
  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>AI简报</h2>
      <div className="grid g2">
        <div className="card" style={{borderLeft:'4px solid #f59e0b'}}>
          <h3 style={{fontSize:13}}>🌅 盘前预测 ({d.morning.date})</h3>
          <div style={{padding:10,background:'rgba(239,68,68,.04)',borderRadius:6,marginTop:8,fontSize:12}}><strong>{d.morning.prediction}</strong><br/>{d.morning.reason}</div>
          <div style={{marginTop:8,fontSize:11}}>关注: <strong style={{color:'#22c55e'}}>{d.morning.focus}</strong></div>
          <button className="btn btn-outline btn-sm" style={{marginTop:8}}>📄 导出PDF</button>
        </div>
        <div className="card" style={{borderLeft:'4px solid #5b8def'}}>
          <h3 style={{fontSize:13}}>🌙 盘后简报 ({d.evening.date})</h3>
          <div style={{padding:10,background:'rgba(91,141,239,.04)',borderRadius:6,marginTop:8,fontSize:12}}>{d.evening.summary}</div>
          <div style={{marginTop:8,fontSize:11}}>TOP3: <strong style={{color:'#5b8def'}}>{d.evening.top3}</strong></div>
          <button className="btn btn-outline btn-sm" style={{marginTop:8}}>📄 导出PDF</button>
        </div>
      </div>
    </div>
  )
}
