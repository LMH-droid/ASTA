import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'

export default function Scanner() {
  const [results, setResults] = useState([])
  const [date, setDate] = useState('')
  const [marketAvg, setMarketAvg] = useState(0)
  const [marketOk, setMarketOk] = useState(true)
  const [topPick, setTopPick] = useState(null)
  const [strategy, setStrategy] = useState('strong_break')
  const [loading, setLoading] = useState(true)
  const nav = useNavigate()

  useEffect(() => {
    fetch('/api/scanner').then(r => r.json()).then(d => {
      setResults(d.results||[]); setDate(d.date||'')
      setMarketAvg(d.market_avg||0); setMarketOk(d.market_ok!==false)
      setTopPick(d.top_pick||null)
      setLoading(false)
    }).catch(() => setLoading(false))
  }, [])

  const decColor = d => d==='STRONG_BUY' ? '#16a34a' : d==='BUY' ? '#22c55e' : d==='WATCH' ? '#f59e0b' : d==='AVOID' ? '#ef4444' : '#7a7f9a'
  const decLabel = d => d==='STRONG_BUY' ? '★ 首选买入' : d==='BUY' ? '买入' : d==='WATCH' ? '关注' : d==='AVOID' ? '回避' : '观望'

  const nextTradingDay = (dateStr) => {
    const d = new Date(dateStr + 'T00:00:00')
    d.setDate(d.getDate() + 1)
    while (d.getDay() === 0 || d.getDay() === 6) d.setDate(d.getDate() + 1)
    return d.toLocaleDateString('zh-CN')
  }
  const strategies = ['强势突破','趋势跟踪','资金跟随','超跌反弹']

  return (
    <div>
      <div className="card" style={{marginBottom:12}}>
        <div style={{display:'flex',gap:8,alignItems:'center',flexWrap:'wrap'}}>
          <span style={{fontSize:13,fontWeight:600}}>选股策略:</span>
          {strategies.map(s => (
            <button key={s} className={`btn btn-sm ${s===strategies[0]?'btn-primary':'btn-outline'}`} onClick={()=>setStrategy(s)}
              style={{borderRadius:20}}>{s}</button>
          ))}
          <div style={{width:1,height:20,background:'#1e2135',margin:'0 8px'}}/>
          <select><option>全部行业</option></select>
          <select><option>TOP 20</option></select>
          <button className="btn btn-primary btn-sm" onClick={()=>window.location.reload()}>刷新</button>
          <span style={{fontSize:10,color:'#7a7f9a',marginLeft:'auto'}}>数据日期: {date} | 预测交易日: {nextTradingDay(date)} | 2453只扫描</span>
        </div>
        <div style={{marginTop:8,fontSize:12}}>
          <span style={{color: marketOk ? '#22c55e' : '#ef4444', fontWeight:600}}>
            大盘: {marketAvg > 0 ? '+' : ''}{marketAvg}% {marketOk ? '✅ 环境正常' : '⚠️ 大盘弱势, 建议空仓'}
          </span>
          <span style={{color:'#7a7f9a',fontSize:11,marginLeft:16}}>
            规则: 评分≥70 + 确认信号≥2 + 大盘不弱 → 买入
          </span>
        </div>
      </div>

      {topPick && marketOk && (
        <div className="card" style={{marginBottom:12,background:'linear-gradient(135deg,rgba(22,163,74,.12),rgba(34,197,94,.04))',border:'1px solid rgba(34,197,94,.35)'}}>
          <div style={{fontSize:12,color:'#16a34a',fontWeight:700,marginBottom:4}}>🎯 今日首选 (模型最想买的一只)</div>
          <div style={{display:'flex',alignItems:'center',gap:16,flexWrap:'wrap'}}>
            <span style={{fontSize:22,fontWeight:800,color:'#16a34a'}}>{topPick.name}</span>
            <span className="mono" style={{fontSize:16,color:'#5b8def'}}>{topPick.code}</span>
            <span className="badge" style={{background:'#16a34a22',color:'#16a34a',fontWeight:700,padding:'4px 10px'}}>评分 {topPick.score}</span>
            <span className="badge" style={{background:'#16a34a22',color:'#16a34a',fontWeight:700,padding:'4px 10px'}}>信号 {topPick.signals}/5</span>
            <span style={{fontSize:12,color:'#7a7f9a'}}>{topPick.detail}</span>
            <span style={{fontSize:13,color:'#16a34a',fontWeight:700,marginLeft:'auto'}}>建议仓位 10%</span>
          </div>
        </div>
      )}
      <div className="card">
        <h3 style={{fontSize:13,marginBottom:10}}>扫描结果 <span style={{fontSize:11,color:'#7a7f9a',fontWeight:400}}>★首选买入 / 绿色买入 / 橙色关注 / 红色回避</span></h3>
        {loading ? <div style={{color:'#7a7f9a'}}>加载中...</div> : (
          <table>
            <thead><tr>
              <th>排名</th><th>代码</th><th>名称</th><th>综合</th><th>趋势</th><th>突破</th><th>量能</th><th>强度</th><th>信号</th><th>确认</th><th>决策</th><th>仓位</th><th>操作</th>
            </tr></thead>
            <tbody>
              {results.map(r => (
                <tr key={r.rank} style={{background:r.signal==='STRONG_BUY'?'rgba(22,163,74,.10)':r.signal==='BUY'?'rgba(34,197,94,.06)':undefined}}>
                  <td style={{color:r.rank<=3?'#5b8def':'#b4b8d0',fontWeight:700}}>{r.rank}</td>
                  <td className="mono">{r.code}</td>
                  <td style={{fontWeight:r.signal==='STRONG_BUY'?800:400}}>{r.name}{r.signal==='STRONG_BUY' && <span style={{color:'#16a34a',marginLeft:4}}>★</span>}</td>
                  <td style={{fontWeight:700,color:'#5b8def'}}>{r.score}</td>
                  <td>{r.trend}</td><td>{r.breakout}</td><td>{r.volume}</td><td>{r.strength}</td>
                  <td style={{fontSize:10,color:'#7a7f9a',maxWidth:140}}>{r.signal_detail}</td>
                  <td><span className="badge bg-tag">{r.signals}/5</span></td>
                  <td>
                    <span className="badge" style={{background:`${decColor(r.signal)}22`,color:decColor(r.signal),fontWeight:700,padding:'4px 10px'}}>
                      {decLabel(r.signal)}
                    </span>
                  </td>
                  <td style={{fontWeight:700,color:r.position>0?'#22c55e':'#7a7f9a'}}>{r.position>0?`${r.position}%`:'—'}</td>
                  <td><button className="btn btn-outline btn-sm" onClick={()=>nav(`/stock/${r.code}`)}>分析</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
