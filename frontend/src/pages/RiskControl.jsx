import { useState, useEffect } from 'react'
export default function RiskControl() {
  const [data, setData] = useState(null)
  useEffect(() => { fetch('/api/risk').then(r=>r.json()).then(setData) }, [])
  if (!data) return <div style={{color:'#7a7f9a',padding:40}}>加载中...</div>
  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>风控中心</h2>
      <div className="grid g4" style={{marginBottom:16}}>
        <div className="card" style={{textAlign:'center'}}><div style={{fontSize:28}}>🛡️</div><div className="mono" style={{fontSize:24,fontWeight:700,color:'#22c55e'}}>{data.discipline_score}</div><div style={{fontSize:10,color:'#7a7f9a'}}>纪律评分</div></div>
        <div className="card" style={{textAlign:'center'}}><div style={{fontSize:28}}>✅</div><div className="mono" style={{fontSize:24,fontWeight:700,color:'#22c55e'}}>{data.stop_loss_rate}%</div><div style={{fontSize:10,color:'#7a7f9a'}}>止损执行率</div></div>
        <div className="card" style={{textAlign:'center'}}><div style={{fontSize:28}}>⚠️</div><div className="mono" style={{fontSize:24,fontWeight:700,color:'#f59e0b'}}>{data.weekly_violations}</div><div style={{fontSize:10,color:'#7a7f9a'}}>本周违规</div></div>
        <div className="card" style={{textAlign:'center'}}><div style={{fontSize:28}}>📉</div><div className="mono" style={{fontSize:20,fontWeight:700,color:'#ef4444'}}>¥{data.stress_test?.estimated_loss}</div><div style={{fontSize:10,color:'#7a7f9a'}}>压力测试({data.stress_test?.scenario})</div></div>
      </div>
      <div className="grid g2">
        <div className="card">
          <h3 style={{fontSize:13,marginBottom:10}}>风控规则</h3>
          {data.rules.map((r,i)=>(
            <div key={i} style={{display:'flex',alignItems:'center',gap:10,padding:'10px 0',borderBottom:'1px solid #1e2135'}}>
              <span style={{fontSize:18}}>{r.active?'🟢':'⚪'}</span>
              <div style={{flex:1}}><div style={{fontSize:12,fontWeight:600}}>{r.name}</div><div style={{fontSize:10,color:'#7a7f9a'}}>{r.desc}</div></div>
              <span className="mono" style={{fontSize:14,fontWeight:700}}>{r.value}</span>
              <div style={{width:36,height:20,borderRadius:10,background:r.active?'#22c55e':'#1c1f33',position:'relative'}}>
                <div style={{width:16,height:16,borderRadius:'50%',background:'#fff',position:'absolute',top:2,left:r.active?18:2,transition:'.2s'}}/>
              </div>
            </div>
          ))}
        </div>
        <div className="card">
          <h3 style={{fontSize:13,marginBottom:10}}>违规记录</h3>
          {data.violations.map((v,i)=>(
            <div key={i} style={{padding:'8px 10px',margin:'4px 0',fontSize:11,borderLeft:'3px solid #ef4444',background:'rgba(239,68,68,.04)',borderRadius:4}}>
              <span style={{color:'#7a7f9a',fontSize:10}}>{v.date}</span> {v.msg}
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
