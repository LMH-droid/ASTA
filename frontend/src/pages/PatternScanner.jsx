import { useState, useEffect } from 'react'
export default function PatternScanner() {
  const [data, setData] = useState(null)
  useEffect(() => { fetch('/api/pattern').then(r=>r.json()).then(setData) }, [])
  if (!data) return <div style={{color:'#7a7f9a',padding:40}}>加载中...</div>
  const tbl = (title, rows, cols) => (
    <div className="card" style={{marginBottom:10}}>
      <h3 style={{fontSize:12,marginBottom:6}}>{title}</h3>
      <table><thead><tr>{cols.map(c=><th key={c}>{c}</th>)}</tr></thead>
      <tbody>{rows.map((r,i)=>(<tr key={i}>{Object.values(r).map((v,j)=><td key={j} style={j===Object.keys(r).length-1?{fontWeight:700,color:'#5b8def'}:{}}>{v}</td>)}</tr>))}</tbody></table>
    </div>
  )
  const breakRows = data.breakout.map(b=>({code:b.code,name:b.name,mkt:b.market,pattern:b.pattern,lv:'⭐'.repeat(b.level),confirm:b.confirm,score:b.score}))
  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>形态筛选</h2>
      <div className="grid g2">
        {tbl('突破形态',breakRows,['代码','名称','市场','形态','级别','确认信号','评分'])}
        {tbl('金叉信号',data.golden_cross.map(g=>({code:g.code,name:g.name,mkt:g.market,cross:g.cross,pos:g.position,vol:g.vol,score:g.score})),['代码','名称','市场','金叉类型','位置','量能','评分'])}
      </div>
      {tbl('底部反转',data.bottom_reversal.map(b=>({code:b.code,name:b.name,signal:b.signal,os:b.oversold,days:b.base_days+'天',score:b.score})),['代码','名称','反转信号','超卖程度','筑底天数','评分'])}
      {tbl('放量异动',data.volume_surge.map(v=>({code:v.code,name:v.name,ratio:v.vol_ratio+'x',pct:v.pct_change+'%',dir:v.direction,score:v.score})),['代码','名称','量比','涨跌','资金方向','评分'])}
    </div>
  )
}
