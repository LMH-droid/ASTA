import { useState, useEffect } from 'react'
export default function MoneyFlow() {
  const [data, setData] = useState(null)
  useEffect(() => { fetch('/api/moneyflow').then(r=>r.json()).then(setData) }, [])
  if (!data) return <div style={{color:'#7a7f9a',padding:40}}>加载中...</div>
  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>资金流向</h2>
      <div className="grid g4" style={{marginBottom:12}}>
        {[{label:'主力净流入',val:data.institution,up:data.institution>0},{label:'游资净流入',val:data.retail_big,up:data.retail_big>0},{label:'北向净流入',val:data.north,up:data.north>0},{label:'散户净流入',val:data.individual,up:data.individual>0}].map((d,i)=>(
          <div key={i} className="card" style={{textAlign:'center'}}>
            <div style={{fontSize:10,color:'#7a7f9a'}}>{d.label}</div>
            <div className="mono" style={{fontSize:22,fontWeight:700,color:d.up?'#22c55e':'#ef4444'}}>{d.val>0?'+':''}{d.val}亿</div>
          </div>
        ))}
      </div>
      {data.warnings.map((w,i)=>(<div key={i} className="alert-row danger" style={{fontSize:12,margin:'4px 0',padding:8}}>⚠️ {w}</div>))}
      <div className="card" style={{marginTop:12}}>
        <h3 style={{fontSize:13,marginBottom:8}}>个股资金流入TOP</h3>
        <table><thead><tr><th>代码</th><th>名称</th><th>主力</th><th>北向</th><th>游资</th><th>散户</th><th>总净流入</th></tr></thead>
        <tbody>{data.top_inflow.map((f,i)=>(
          <tr key={i}><td className="mono">{f.code}</td><td>{f.name}</td>
            <td style={{color:f.main>0?'#22c55e':'#ef4444'}}>{f.main>0?'+':''}{f.main}亿</td>
            <td style={{color:f.north>0?'#22c55e':'#ef4444'}}>{f.north>0?'+':''}{f.north}亿</td>
            <td style={{color:f.retail_big>0?'#22c55e':'#ef4444'}}>{f.retail_big>0?'+':''}{f.retail_big}亿</td>
            <td style={{color:'#7a7f9a'}}>{f.indiv>0?'+':''}{f.indiv}亿</td>
            <td style={{fontWeight:700,color:f.total>0?'#22c55e':'#ef4444'}}>{f.total>0?'+':''}{f.total}亿</td></tr>
        ))}</tbody></table>
      </div>
    </div>
  )
}
