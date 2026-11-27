import { useState, useEffect, useRef } from 'react'

const DEFAULT_CODES = 'sh.600036,sh.601012,sh.600519,sh.688981'

export default function RealtimeMonitor() {
  const [quotes, setQuotes] = useState([])
  const [codes, setCodes] = useState(DEFAULT_CODES)
  const [running, setRunning] = useState(false)
  const [alerts, setAlerts] = useState([])
  const timerRef = useRef(null)

  const fetchQuotes = () => {
    fetch(`/api/realtime/quotes?codes=${codes}`).then(r=>r.json()).then(data => {
      // Check for anomalies
      const newAlerts = []
      data.forEach(q => {
        if (q.prev_close > 0) {
          const pct = (q.price - q.prev_close) / q.prev_close * 100
          if (Math.abs(pct) > 5) newAlerts.push({time:new Date().toLocaleTimeString(),code:q.code,name:q.name,msg:`涨跌幅 ${pct>0?'+':''}${pct.toFixed(1)}%`,danger:pct<0})
          if (q.high - q.low > q.prev_close * 0.05) newAlerts.push({time:new Date().toLocaleTimeString(),code:q.code,name:q.name,msg:`振幅 ${((q.high-q.low)/q.prev_close*100).toFixed(1)}%`,danger:false})
        }
      })
      setQuotes(data)
      if (newAlerts.length) setAlerts(prev => [...newAlerts, ...prev].slice(0,20))
    })
  }

  const toggle = () => {
    if (running) { clearInterval(timerRef.current); setRunning(false) }
    else { fetchQuotes(); timerRef.current = setInterval(fetchQuotes, 5000); setRunning(true) }
  }

  useEffect(() => { return () => clearInterval(timerRef.current) }, [])

  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>实时盯盘</h2>

      <div className="card" style={{marginBottom:12,display:'flex',alignItems:'center',gap:10}}>
        <button className={`btn ${running?'btn-primary':'btn-outline'}`} onClick={toggle}
          style={{width:80,height:40,borderRadius:20,fontSize:15}}>
          {running ? '⏸ 暂停' : '▶ 开始'}
        </button>
        <input value={codes} onChange={e=>setCodes(e.target.value)} placeholder="股票代码,逗号分隔" style={{flex:1}}/>
        <span style={{fontSize:10,color:'#7a7f9a'}}>{running?'每5秒刷新':'已停止'}</span>
      </div>

      {/* 4-grid quotes */}
      <div className="grid g2" style={{marginBottom:12}}>
        {quotes.map(q => {
          const pct = q.prev_close > 0 ? ((q.price - q.prev_close) / q.prev_close * 100) : 0
          const up = pct >= 0
          return (
            <div key={q.code} className="card" style={{borderLeft:`4px solid ${up?'#22c55e':'#ef4444'}`}}>
              <div style={{display:'flex',justifyContent:'space-between',alignItems:'start'}}>
                <div>
                  <div style={{fontSize:13,fontWeight:600}}>{q.name||q.code}</div>
                  <div className="mono" style={{fontSize:11,color:'#7a7f9a'}}>{q.code}</div>
                </div>
                <div style={{textAlign:'right'}}>
                  <div className="mono" style={{fontSize:22,fontWeight:700,color:up?'#22c55e':'#ef4444'}}>{q.price.toFixed(2)}</div>
                  <span className={`badge ${up?'bg-up':'bg-down'}`}>{pct>0?'+':''}{pct.toFixed(2)}%</span>
                </div>
              </div>
              {/* Mini chart placeholder */}
              <div className="chart-placeholder" style={{height:100,marginTop:8,position:'relative',overflow:'hidden'}}>
                <svg viewBox="0 0 200 80" style={{position:'absolute',top:0,left:0,width:'100%',height:'100%'}}>
                  <polyline fill="none" stroke={up?'#22c55e':'#ef4444'} strokeWidth="1.5"
                    points={`0,${70-(pct+2)*5} 50,${65-(pct+2)*3} 100,${60-(pct+2)*4} 150,${55-(pct+2)*2} 200,${50-(pct+2)*5}`}/>
                  <line x1="0" y1="60" x2="200" y2="60" stroke="rgba(255,255,255,.06)" strokeDasharray="2,4"/>
                </svg>
              </div>
              <div style={{display:'flex',gap:16,fontSize:10,color:'#7a7f9a',marginTop:8}}>
                <span>开:{q.open?.toFixed(2)}</span><span>高:{q.high?.toFixed(2)}</span>
                <span>低:{q.low?.toFixed(2)}</span><span>量:{(q.volume/10000).toFixed(0)}万</span>
              </div>
            </div>
          )
        })}
      </div>

      {/* Alert radar */}
      <div className="card">
        <h3 style={{fontSize:13,marginBottom:8}}>异动雷达 <span style={{fontSize:10,color:'#7a7f9a',fontWeight:400}}>{alerts.length}条</span></h3>
        {alerts.length === 0 && <div style={{color:'#7a7f9a',fontSize:12}}>暂无异动</div>}
        {alerts.slice(0,8).map((a,i) => (
          <div key={i} className="alert-row" style={{
            display:'flex',gap:8,padding:'6px 10px',margin:'2px 0',fontSize:11,borderRadius:4,
            background:a.danger?'rgba(239,68,68,.06)':'rgba(245,158,11,.04)',
            borderLeft:`3px solid ${a.danger?'#ef4444':'#f59e0b'}`
          }}>
            <span style={{color:'#7a7f9a',fontSize:10,whiteSpace:'nowrap'}}>{a.time}</span>
            <span>{a.name}({a.code})</span>
            <span style={{color:a.danger?'#ef4444':'#f59e0b',fontWeight:600}}>{a.msg}</span>
          </div>
        ))}
      </div>
    </div>
  )
}
