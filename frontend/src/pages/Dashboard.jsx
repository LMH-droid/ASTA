import { useState, useEffect } from 'react'

export default function Dashboard() {
  const [data, setData] = useState(null)

  useEffect(() => {
    const fetchData = () => fetch('/api/dashboard').then(r => r.json()).then(setData).catch(() => {
      // Network error — silently retry next interval
    })
    fetchData()
    // 盘中每10秒自动刷新，盘后每5分钟
    const isTradingHour = () => { const h = new Date().getHours(); const d = new Date().getDay(); return d >= 1 && d <= 5 && h >= 9 && h <= 15 }
    const interval = setInterval(fetchData, isTradingHour() ? 10000 : 300000)
    return () => clearInterval(interval)
  }, [])

  // Signal tracking
  const [track, setTrack] = useState(null)
  useEffect(() => {
    fetch('/api/signal/track').then(r=>r.json()).then(setTrack).catch(()=>{})
  }, [])

  if (!data) return <div style={{padding:40,color:'#7a7f9a'}}>加载中...</div>

  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>市场仪表盘 <span style={{fontSize:12,color:'#7a7f9a',fontWeight:400}}>{data.latest_date}</span></h2>

      {/* 实时指数 */}
      <div className="grid g4" style={{marginBottom:12}}>
        {(data.indices||[]).map((d,i) => (
          <div key={i} className="card" style={{cursor:'pointer'}}>
            <div style={{fontSize:11,color:'#7a7f9a'}}>{d.name}</div>
            <div className="mono" style={{fontSize:20,fontWeight:700,color:d.up?'#22c55e':'#ef4444',margin:'4px 0'}}>{d.price.toLocaleString()}</div>
            <span className={`badge ${d.up?'bg-up':'bg-down'}`}>{d.pct > 0 ? '+' : ''}{d.pct}%</span>
          </div>
        ))}
      </div>

      {/* TOP10 + 板块 */}
      <div className="grid g2">
        <div className="card">
          <h3 style={{fontSize:13,marginBottom:10}}>今日TOP10推荐</h3>
          <table><thead><tr><th>#</th><th>代码</th><th>名称</th><th>评分</th></tr></thead>
          <tbody>
            {(data.top10||[]).map(r => (
              <tr key={r.rank}>
                <td style={{color:r.rank<=3?'#5b8def':'#b4b8d0',fontWeight:700}}>{r.rank}</td>
                <td className="mono">{r.code}</td><td>{r.name}</td>
                <td style={{color:'#5b8def',fontWeight:700}}>{r.score}</td>
              </tr>
            ))}
          </tbody></table>
        </div>
        <div className="card">
          <h3 style={{fontSize:13,marginBottom:10}}>行业板块 (实时)</h3>
          <div className="grid g3" style={{gap:6}}>
            {(data.sectors||[]).map(s => (
              <div key={s.name} style={{padding:8,borderRadius:6,textAlign:'center',background:s.up?'rgba(34,197,94,.08)':'rgba(239,68,68,.06)'}}>
                <div style={{fontSize:10,color:'#7a7f9a'}}>{s.name}</div>
                <div className="mono" style={{fontSize:13,fontWeight:700,color:s.up?'#22c55e':'#ef4444'}}>{s.pct > 0 ? '+' : ''}{s.pct}%</div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* 底部卡片 */}
      <div className="grid g3" style={{marginTop:12}}>
        <div className="card" style={{textAlign:'center'}}><div style={{fontSize:11,color:'#7a7f9a'}}>北向资金</div><div className="mono" style={{fontSize:22,fontWeight:700,color:'#22c55e'}}>+{data.north_flow}亿</div></div>
        <div className="card" style={{textAlign:'center'}}><div style={{fontSize:11,color:'#7a7f9a'}}>涨跌比</div><div className="mono" style={{fontSize:22}}><span style={{color:'#22c55e'}}>{data.market_up}</span> / <span style={{color:'#ef4444'}}>{data.market_down}</span></div></div>
        <div className="card" style={{textAlign:'center'}}><div style={{fontSize:11,color:'#7a7f9a'}}>涨跌停</div><div className="mono" style={{fontSize:22}}><span style={{color:'#22c55e'}}>{data.limit_up}</span> / <span style={{color:'#ef4444'}}>{data.limit_down}</span></div></div>
      </div>

      {/* Signal Tracking */}
      {track && track.today_results && track.today_results.length > 0 && (
        <div className="card" style={{marginTop:12,border:'2px solid #5b8def'}}>
          <h3 style={{fontSize:14,marginBottom:8}}>昨日TOP10 — 今日实际表现</h3>
          <div className="grid g4" style={{gap:8}}>
            {track.today_results.map(r => (
              <div key={r.rank} style={{padding:8,borderRadius:8,textAlign:'center',
                background:r.result==='up'?'rgba(34,197,94,.08)':r.result==='down'?'rgba(239,68,68,.06)':'rgba(255,255,255,.02)'}}>
                <div style={{fontSize:10,color:'#7a7f9a'}}>#{r.rank} {r.code}</div>
                <div style={{fontSize:11,fontWeight:600}}>{r.name}</div>
                <div className="mono" style={{fontSize:14,fontWeight:700,color:r.result==='up'?'#22c55e':r.result==='down'?'#ef4444':'#7a7f9a'}}>
                  {r.pred_pct > 0 ? '+' : ''}{r.pred_pct.toFixed(2)}%
                </div>
                <span className={`badge ${r.result==='up'?'bg-up':r.result==='down'?'bg-down':'bg-tag'}`}>
                  {r.result==='up'?'盈利':r.result==='down'?'亏损':'待定'}
                </span>
              </div>
            ))}
          </div>
          <div style={{fontSize:11,color:'#7a7f9a',marginTop:8,textAlign:'center'}}>
            ✅ 每日收盘后自动更新 | 上次刷新: 今日TOP10已保存, 明日验证
          </div>
        </div>
      )}
    </div>
  )
}
