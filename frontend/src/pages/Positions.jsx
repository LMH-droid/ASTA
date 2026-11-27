import { useState, useEffect } from 'react'
export default function Positions() {
  const [data, setData] = useState(null)
  useEffect(() => { fetch('/api/positions').then(r=>r.json()).then(setData) }, [])
  if (!data) return <div style={{color:'#7a7f9a',padding:40}}>加载中...</div>
  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>持仓管理</h2>
      <div className="grid g3" style={{marginBottom:12}}>
        <div className="card" style={{textAlign:'center'}}><div style={{fontSize:11,color:'#7a7f9a'}}>总资产</div><div className="mono" style={{fontSize:22,fontWeight:700}}>¥{data.total_asset.toLocaleString()}</div></div>
        <div className="card" style={{textAlign:'center'}}><div style={{fontSize:11,color:'#7a7f9a'}}>今日盈亏</div><div className="mono" style={{fontSize:22,fontWeight:700,color:data.today_pnl>=0?'#22c55e':'#ef4444'}}>¥{data.today_pnl.toLocaleString()}</div></div>
        <div className="card" style={{textAlign:'center'}}><div style={{fontSize:11,color:'#7a7f9a'}}>仓位占比</div><div className="mono" style={{fontSize:22,fontWeight:700}}>{data.position_pct}%</div></div>
      </div>
      <div className="card">
        <table><thead><tr><th>代码</th><th>名称</th><th>成本</th><th>现价</th><th>数量</th><th>市值</th><th>盈亏</th><th>盈亏%</th><th>持有天</th><th>操作</th></tr></thead>
        <tbody>{data.holdings.map((h,i)=>(
          <tr key={i}><td className="mono">{h.code}</td><td>{h.name}</td><td>{h.cost}</td><td>{h.price}</td><td>{h.shares}</td><td>¥{h.value.toLocaleString()}</td>
          <td style={{color:h.pnl>=0?'#22c55e':'#ef4444',fontWeight:700}}>{h.pnl>=0?'+':''}{h.pnl}</td>
          <td><span className={`badge ${h.pnl>=0?'bg-up':'bg-down'}`}>{h.pnl>=0?'+':''}{h.pnl_pct}%</span></td>
          <td>{h.days}天</td><td><button className="btn btn-outline btn-sm">卖出</button></td></tr>
        ))}</tbody></table>
      </div>
    </div>
  )
}
