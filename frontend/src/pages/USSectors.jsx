import { useState, useEffect } from 'react'
export default function USSectors() {
  const [data, setData] = useState(null)
  useEffect(() => { fetch('/api/us_sectors').then(r=>r.json()).then(setData) }, [])

  const nextTradingDay = () => {
    const d = new Date()
    d.setDate(d.getDate() + 1)
    while (d.getDay() === 0 || d.getDay() === 6) d.setDate(d.getDate() + 1)
    return d.toLocaleDateString('zh-CN')
  }

  if (!data) return <div style={{color:'#7a7f9a',padding:40}}>加载中...</div>

  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:4}}>美股板块 → A股预判</h2>
      <div style={{fontSize:11,color:'#7a7f9a',marginBottom:4}}>美股实时板块ETF涨跌映射到A股对应行业 | 北京时间晚间可提前预判次日A股</div>
      <div style={{fontSize:12,color:'#5b8def',marginBottom:8,fontWeight:600}}>📅 预测日期: {nextTradingDay()} (下一个交易日) | 数据源: 美股实时 (Sina)</div>

      <div className="card" style={{marginBottom:12}}>
        <table><thead><tr>
          <th>美股ETF</th><th>美股涨跌</th><th>→ A股板块</th><th>细分行业</th><th>明日信号</th>
          <th>操作建议</th>
        </tr></thead>
        <tbody>
          {data.map((s,i) => {
            const signalColor = s.signal==='strong'?'#22c55e':s.signal==='normal'?'#5b8def':s.signal==='weak'?'#f59e0b':'#ef4444'
            const advice = s.signal==='strong'?'✅ 重点关注':s.signal==='normal'?'👍 可以参与':s.signal==='weak'?'⚠ 谨慎参与':'❌ 暂时回避'
            return (
              <tr key={i} style={{background:s.us_up?'rgba(34,197,94,.02)':'rgba(239,68,68,.02)'}}>
                <td style={{fontWeight:600}}>{s.us_name}</td>
                <td className="mono" style={{fontWeight:700,color:s.us_up?'#22c55e':'#ef4444'}}>
                  {s.us_pct>0?'+':''}{s.us_pct.toFixed(2)}%
                </td>
                <td style={{fontWeight:600,color:signalColor}}>{s.a_sector}</td>
                <td style={{fontSize:10,color:'#7a7f9a'}}>{s.a_detail}</td>
                <td><span className="badge" style={{background:s.signal==='strong'?'rgba(34,197,94,.2)':s.signal==='avoid'?'rgba(239,68,68,.2)':'rgba(91,141,239,.15)',color:signalColor}}>
                  {s.signal==='strong'?'强看多':s.signal==='normal'?'中性':s.signal==='weak'?'偏弱':'回避'}
                </span></td>
                <td style={{fontSize:11,fontWeight:600,color:signalColor}}>{advice}</td>
              </tr>
            )
          })}
        </tbody></table>
      </div>

      <div className="card" style={{borderLeft:'4px solid #f59e0b',background:'rgba(245,158,11,.04)'}}>
        <strong>💡 使用逻辑</strong>
        <div style={{fontSize:11,lineHeight:2,marginTop:4}}>
          1. 美股开盘期间（北京时间21:30-次日04:00）查看此页面<br/>
          2. 标记"强看多"的板块 → 在量化选股中优先选择对应行业<br/>
          3. 标记"回避"的板块 → 即使评分高也谨慎参与<br/>
          4. 历史数据显示美股板块涨跌对A股次日开盘有显著领先性
        </div>
      </div>
    </div>
  )
}
