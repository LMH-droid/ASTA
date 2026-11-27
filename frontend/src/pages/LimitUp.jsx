import { useState, useEffect } from 'react'
export default function LimitUp() {
  const [data, setData] = useState(null)
  useEffect(() => { fetch('/api/limitup').then(r=>r.json()).then(setData) }, [])
  if (!data) return <div style={{color:'#7a7f9a',padding:40}}>加载中...</div>
  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>涨跌停板</h2>
      <div className="grid g4" style={{marginBottom:12}}>
        <div className="card" style={{textAlign:'center',border:'2px solid rgba(239,68,68,.2)'}}><div style={{fontSize:10,color:'#7a7f9a'}}>涨停</div><div className="mono" style={{fontSize:28,fontWeight:700,color:'#ef4444'}}>{data.limit_up_cnt}</div><div>炸板{data.break_cnt} | 回封{data.recover_cnt}</div></div>
        <div className="card" style={{textAlign:'center'}}><div style={{fontSize:10,color:'#7a7f9a'}}>跌停</div><div className="mono" style={{fontSize:28,fontWeight:700,color:'#22c55e'}}>{data.limit_down_cnt}</div></div>
        <div className="card" style={{textAlign:'center'}}><div style={{fontSize:10,color:'#7a7f9a'}}>连板高度</div><div className="mono" style={{fontSize:24,fontWeight:700,color:'#f59e0b'}}>{data.max_chain}板</div><div style={{fontSize:10}}>{data.max_chain_code}</div></div>
        <div className="card" style={{textAlign:'center'}}><div style={{fontSize:10,color:'#7a7f9a'}}>封板率</div><div className="mono" style={{fontSize:28,fontWeight:700}}>{data.seal_rate}%</div></div>
      </div>
      <div className="grid g2">
        <div className="card"><h3 style={{fontSize:13,marginBottom:8}}>涨停列表</h3>
          <table><thead><tr><th>代码</th><th>名称</th><th>连板</th><th>封板时间</th><th>封单量</th><th>开板</th><th>原因</th></tr></thead>
          <tbody>{data.limit_up.map((l,i)=>(
            <tr key={i}><td className="mono">{l.code}</td><td>{l.name}</td>
              <td style={{fontWeight:700,color:l.chain>=3?'#ef4444':l.chain>=2?'#f59e0b':'#b4b8d0'}}>{l.chain}板</td>
              <td>{l.time}</td><td>{l.seal_vol}</td><td>{l.open_times>0?`${l.open_times}次 ⚠`:'✅'}</td>
              <td style={{fontSize:10,color:'#7a7f9a'}}>{l.reason}</td></tr>
          ))}</tbody></table>
        </div>
        <div className="card"><h3 style={{fontSize:13,marginBottom:8}}>跌停列表</h3>
          <table><thead><tr><th>代码</th><th>名称</th><th>连续跌停</th><th>封单量</th><th>原因</th></tr></thead>
          <tbody>{data.limit_down.map((l,i)=>(
            <tr key={i}><td className="mono">{l.code}</td><td>{l.name}</td>
              <td style={{fontWeight:700,color:'#ef4444'}}>{l.chain}板</td><td>{l.seal_vol}</td>
              <td style={{fontSize:10,color:'#7a7f9a'}}>{l.reason}</td></tr>
          ))}</tbody></table>
        </div>
      </div>
    </div>
  )
}
