import { useState, useEffect } from 'react'
export default function TomorrowPredict() {
  const [data, setData] = useState(null)
  useEffect(() => { fetch('/api/predict/tomorrow').then(r=>r.json()).then(setData) }, [])

  if (!data) return <div style={{padding:40,color:'#7a7f9a'}}>加载中...</div>

  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:4}}>明日预测</h2>
      <div style={{fontSize:12,color:'#7a7f9a',marginBottom:12}}>
        基于今日({data.date})数据 | 策略: 强势突破 | 参考胜率: 47-51%
      </div>

      <div className="card" style={{marginBottom:12,background:'rgba(34,197,94,.03)',border:'1px solid rgba(34,197,94,.2)'}}>
        <div style={{fontSize:13,fontWeight:600,marginBottom:6}}>明日开盘重点关注</div>
        <table><thead><tr><th>#</th><th>代码</th><th>名称</th><th>评分</th><th>趋势</th><th>风险</th><th>建议</th></tr></thead>
        <tbody>
          {data.predictions.map(p => (
            <tr key={p.rank} style={{background:p.rank<=3?'rgba(34,197,94,.04)':''}}>
              <td style={{fontWeight:700,color:p.rank<=3?'#5b8def':'#b4b8d0'}}>{p.rank}</td>
              <td className="mono">{p.code}</td><td>{p.name}</td>
              <td style={{fontWeight:700,color:'#5b8def'}}>{p.score}</td>
              <td style={{color:p.trend>=60?'#22c55e':'#f59e0b'}}>{p.trend}/100</td>
              <td><span className={`badge ${p.risk==='低'?'bg-up':p.risk==='中'?'bg-tag':'bg-down'}`}>{p.risk}</span></td>
              <td style={{fontWeight:600,color:p.advice.includes('重点')?'#22c55e':p.advice.includes('谨慎')?'#f59e0b':'#7a7f9a'}}>{p.advice}</td>
            </tr>
          ))}
        </tbody></table>
      </div>

      <div className="card" style={{borderLeft:'3px solid #f59e0b',background:'rgba(245,158,11,.03)'}}>
        <strong style={{color:'#f59e0b'}}>⚠ 重要提示</strong>
        <div style={{fontSize:11,lineHeight:1.8,marginTop:4,color:'#b4b8d0'}}>
          1. 以上仅为量化模型推荐，不构成投资建议<br/>
          2. 实际买入以明日开盘价为准，需结合集合竞价判断<br/>
          3. 建议每只仓位不超过15%，严格设置-5%止损<br/>
          4. 强势突破策略历史胜率47-51%，存在亏损可能<br/>
          5. 每日收盘后自动更新，次日开盘前查看最新数据
        </div>
      </div>
    </div>
  )
}
