import { useState, useEffect } from 'react'
export default function MarginTrading() {
  const [data, setData] = useState(null)
  useEffect(() => { fetch('/api/margin').then(r=>r.json()).then(setData) }, [])
  if (!data) return <div style={{color:'#7a7f9a',padding:40}}>加载中...</div>
  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>融资融券</h2>
      <div className="grid g3" style={{marginBottom:12}}>
        <div className="card" style={{textAlign:'center'}}><div style={{fontSize:10,color:'#7a7f9a'}}>融资余额</div><div className="mono" style={{fontSize:24,fontWeight:700}}>{data.margin_balance}万亿</div><div style={{fontSize:10,color:data.margin_change>0?'#22c55e':'#ef4444'}}>较昨日{data.margin_change>0?'+':''}{data.margin_change}亿</div></div>
        <div className="card" style={{textAlign:'center'}}><div style={{fontSize:10,color:'#7a7f9a'}}>融券余额</div><div className="mono" style={{fontSize:24,fontWeight:700}}>{data.short_balance}亿</div></div>
        <div className="card" style={{textAlign:'center'}}><div style={{fontSize:10,color:'#7a7f9a'}}>融资买入占比</div><div className="mono" style={{fontSize:24,fontWeight:700,color:data.buy_pct>9?'#ef4444':'#22c55e'}}>{data.buy_pct}%</div><div style={{fontSize:10}}>{data.buy_pct_status}</div></div>
      </div>
      <div className="card" style={{marginBottom:12}}>
        <h3 style={{fontSize:13,marginBottom:8}}>融资买入异常个股</h3>
        <table><thead><tr><th>代码</th><th>名称</th><th>融资占比</th><th>状态</th></tr></thead>
        <tbody>{data.warnings.map((w,i)=>(
          <tr key={i}><td className="mono">{w.code}</td><td>{w.name}</td><td style={{fontWeight:700}}>{w.buy_pct}%</td>
          <td><span style={{color:'#f59e0b',fontWeight:600}}>{w.status}</span></td></tr>
        ))}</tbody></table>
      </div>
    </div>
  )
}
