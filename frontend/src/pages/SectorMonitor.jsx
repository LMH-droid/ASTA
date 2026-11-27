import { useState, useEffect } from 'react'
import { useToast } from '../components/Toast'

export default function SectorMonitor() {
  const [sectors, setSectors] = useState([])
  const [selected, setSelected] = useState(null)
  const [running, setRunning] = useState(false)
  const [timer, setTimer] = useState(null)
  const toast = useToast()

  const fetchSectors = () => fetch('/api/sectors')
    .then(r => r.json())
    .then(data => {
      const list = data.sectors || data  // 兼容新旧格式
      setSectors(Array.isArray(list) ? list : [])
      if (data.cached) {
        toast.addToast('东财API限流，显示本地缓存。盘中交易时段自动恢复实时数据', 'warn', 10000)
      }
    })
    .catch(() => toast.addToast('网络异常，板块数据请求失败', 'error'))

  useEffect(() => { fetchSectors() }, [])

  const toggleMonitor = () => {
    if (running) {
      clearInterval(timer); setTimer(null); setRunning(false)
    } else {
      fetchSectors()
      // 只在交易时段刷新 (Mon-Fri 9:00-15:00), 休盘10秒一次
      const isTrading = () => { const h=new Date().getHours(); const d=new Date().getDay(); return d>=1&&d<=5&&h>=9&&h<=15 }
      const t = setInterval(() => { if (isTrading()) fetchSectors() }, isTrading() ? 5000 : 30000)
      setTimer(t); setRunning(true)
    }
  }

  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>板块监控</h2>

      {/* Controls */}
      <div className="card" style={{marginBottom:12,display:'flex',alignItems:'center',gap:12}}>
        <button className={`btn ${running?'btn-primary':'btn-outline'}`} onClick={toggleMonitor}
          style={{width:80,height:44,borderRadius:22,fontSize:16}}>
          {running ? '⏸ 暂停' : '▶ 开始'}
        </button>
        <div style={{display:'flex',alignItems:'center',gap:6,fontSize:12}}>
          <span style={{width:8,height:8,borderRadius:'50%',background:running?'#22c55e':'#7a7f9a',animation:running?'pulse 2s infinite':''}}/>
          {running ? '监控中 (5秒刷新)' : '点击开始实时监控'}
        </div>
        <span style={{fontSize:10,color:'#7a7f9a',marginLeft:'auto'}}>数据源: 东方财富 | 56个申万行业</span>
      </div>

      {/* Heatmap */}
      <div className="card" style={{marginBottom:12}}>
        <h3 style={{fontSize:13,marginBottom:10}}>行业热力图</h3>
        <div className="grid g4" style={{gap:8}}>
          {sectors.map(s => (
            <div key={s.name} onClick={()=>setSelected(s)}
              style={{padding:'10px 8px',borderRadius:8,textAlign:'center',cursor:'pointer',
                background:s.up?'rgba(34,197,94,.12)':'rgba(239,68,68,.08)',
                border:`2px solid ${selected?.name===s.name?'#5b8def':'transparent'}`,transition:'.2s'}}>
              <div style={{fontSize:11,fontWeight:600}}>{s.name}</div>
              <div className="mono" style={{fontSize:16,fontWeight:700,color:s.up?'#22c55e':'#ef4444',margin:'4px 0'}}>
                {s.pct > 0 ? '+' : ''}{s.pct}%
              </div>
              <div style={{fontSize:9,color:'#7a7f9a'}}>{s.leaders?.length||0}只龙头</div>
            </div>
          ))}
        </div>
      </div>

      {/* Selected sector detail */}
      {selected && (
        <div className="card" style={{border:'2px solid #5b8def',background:'rgba(91,141,239,.03)'}}>
          <div style={{display:'flex',justifyContent:'space-between',alignItems:'center',marginBottom:10}}>
            <h3 style={{fontSize:14}}>{selected.name} — 龙头股</h3>
            <button onClick={()=>setSelected(null)} style={{background:'none',border:'none',color:'#7a7f9a',fontSize:18,cursor:'pointer'}}>✕</button>
          </div>
          <table><thead><tr><th>#</th><th>代码</th><th>名称</th><th>涨跌</th><th>评分</th><th>上榜理由</th></tr></thead>
          <tbody>
            {(selected.leaders||[]).map((l,i) => (
              <tr key={i}>
                <td style={{fontWeight:700,color:i===0?'#5b8def':'#b4b8d0'}}>{i+1}</td>
                <td className="mono">{l.code}</td><td>{l.name}</td>
                <td style={{fontWeight:700,color:l.pct.includes('+')?'#22c55e':'#ef4444'}}>{l.pct}</td>
                <td style={{fontWeight:700,color:'#5b8def'}}>{l.score}</td>
                <td style={{fontSize:10,color:'#7a7f9a',fontFamily:'Inter'}}>{l.reason}</td>
              </tr>
            ))}
          </tbody></table>
        </div>
      )}
    </div>
  )
}
