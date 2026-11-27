import { useState, useEffect } from 'react'
export default function DailyReview() {
  const [data, setData] = useState(null)
  useEffect(() => { fetch('/api/review').then(r=>r.json()).then(setData) }, [])
  if (!data) return <div style={{color:'#7a7f9a',padding:40}}>加载中...</div>
  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>每日复盘</h2>
      <div className="grid g4" style={{marginBottom:16}}>
        <div className="card" style={{textAlign:'center'}}><div style={{fontSize:28}}>📅</div><div className="mono" style={{fontSize:24,fontWeight:700}}>{data.stats.trades}笔</div><div style={{fontSize:10,color:'#7a7f9a'}}>今日交易</div></div>
        <div className="card" style={{textAlign:'center'}}><div style={{fontSize:28}}>✅</div><div className="mono" style={{fontSize:24,fontWeight:700,color:'#22c55e'}}>{data.stats.wins}</div><div style={{fontSize:10,color:'#7a7f9a'}}>盈利</div></div>
        <div className="card" style={{textAlign:'center'}}><div style={{fontSize:28}}>❌</div><div className="mono" style={{fontSize:24,fontWeight:700,color:'#ef4444'}}>{data.stats.losses}</div><div style={{fontSize:10,color:'#7a7f9a'}}>亏损</div></div>
        <div className="card" style={{textAlign:'center'}}><div style={{fontSize:28}}>🎯</div><div className="mono" style={{fontSize:24,fontWeight:700,color:'#5b8def'}}>{data.stats.follow_rate}%</div><div style={{fontSize:10,color:'#7a7f9a'}}>系统跟随率</div></div>
      </div>
      <div className="grid g2">
        <div className="card">
          <h3 style={{fontSize:13,marginBottom:10}}>交易时间轴</h3>
          <div style={{position:'relative',paddingLeft:20,borderLeft:'1px solid #1e2135'}}>
            {data.timeline.map((t,i)=>(
              <div key={i} style={{position:'relative',marginBottom:14,padding:'8px 12px',background:'#161825',borderRadius:8,fontSize:12}}>
                <div style={{position:'absolute',left:-25,top:10,width:10,height:10,borderRadius:'50%',border:`2px solid ${t.type==='win'?'#22c55e':'#ef4444'}`}}/>
                <strong>{t.time}</strong> {t.msg}<br/>
                <span style={{fontSize:10,color:'#7a7f9a'}}>{t.reason}</span>
              </div>
            ))}
          </div>
        </div>
        <div className="card">
          <h3 style={{fontSize:13,marginBottom:10}}>AI复盘总结</h3>
          <div style={{padding:10,background:'rgba(34,197,94,.04)',borderLeft:'3px solid #22c55e',borderRadius:4,marginBottom:8,fontSize:12}}>
            <strong style={{color:'#22c55e'}}>做得好</strong><br/>{data.ai_summary.good}
          </div>
          <div style={{padding:10,background:'rgba(239,68,68,.04)',borderLeft:'3px solid #ef4444',borderRadius:4,marginBottom:8,fontSize:12}}>
            <strong style={{color:'#ef4444'}}>需要改进</strong><br/>{data.ai_summary.improve}
          </div>
          <div style={{padding:10,background:'rgba(91,141,239,.04)',borderLeft:'3px solid #5b8def',borderRadius:4,fontSize:12}}>
            <strong style={{color:'#5b8def'}}>明日计划</strong><br/>{data.ai_summary.tomorrow}
          </div>
        </div>
      </div>
    </div>
  )
}
