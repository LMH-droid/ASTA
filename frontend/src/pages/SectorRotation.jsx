import { useState, useEffect } from 'react'
export default function SectorRotation() {
  const [data, setData] = useState(null)
  useEffect(() => { fetch('/api/rotation').then(r=>r.json()).then(setData) }, [])
  if (!data) return <div style={{color:'#7a7f9a',padding:40}}>加载中...</div>
  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>行业轮动</h2>
      <div className="card" style={{marginBottom:12,textAlign:'center',padding:20,background:'rgba(91,141,239,.04)',border:'1px solid rgba(91,141,239,.2)'}}>
        <div style={{fontSize:10,color:'#7a7f9a'}}>当前阶段</div>
        <div style={{fontSize:28,fontWeight:700,color:'#5b8def'}}>{data.current_stage}</div>
        <div style={{fontSize:11,color:'#7a7f9a'}}>{data.duration} | 轮动速度: {data.rotation_speed}</div>
      </div>
      <div className="grid g3">
        <div className="card"><h4 style={{fontSize:12,color:'#7a7f9a',marginBottom:8}}>🔥 最热板块</h4>{data.hot_sectors.map((s,i)=><div key={i} style={{padding:'6px 8px',background:'rgba(34,197,94,.06)',borderRadius:6,margin:'4px 0',fontSize:11}}>{s}</div>)}</div>
        <div className="card"><h4 style={{fontSize:12,color:'#7a7f9a',marginBottom:8}}>❄️ 最冷板块</h4>{data.cold_sectors.map((s,i)=><div key={i} style={{padding:'6px 8px',background:'rgba(239,68,68,.06)',borderRadius:6,margin:'4px 0',fontSize:11}}>{s}</div>)}</div>
        <div className="card"><h4 style={{fontSize:12,color:'#7a7f9a',marginBottom:8}}>💡 下一轮预测</h4>{data.next_sectors.map((s,i)=><div key={i} style={{padding:'6px 8px',background:'rgba(91,141,239,.06)',borderRadius:6,margin:'4px 0',fontSize:11}}>→ {s}</div>)}</div>
      </div>
    </div>
  )
}
