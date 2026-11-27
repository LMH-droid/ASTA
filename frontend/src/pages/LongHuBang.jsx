import { useState, useEffect } from 'react'
export default function LongHuBang() {
  const [data, setData] = useState(null)
  const [selected, setSelected] = useState(null)
  useEffect(() => { fetch('/api/lhb').then(r=>r.json()).then(setData) }, [])
  if (!data) return <div style={{color:'#7a7f9a',padding:40}}>加载中...</div>

  const { lhb_list=[], traders=[] } = data

  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:4}}>龙虎榜</h2>
      <div style={{fontSize:11,color:'#7a7f9a',marginBottom:12}}>{lhb_list.length}只上榜 | {traders.length}个活跃席位</div>

      <div className="card" style={{marginBottom:12}}>
        <h3 style={{fontSize:13,marginBottom:10}}>上榜股票</h3>
        <table><thead><tr><th>代码</th><th>名称</th><th>上榜原因</th><th>成交额(亿)</th><th>成交量</th></tr></thead>
        <tbody>{lhb_list.map((l,i)=>(
          <tr key={i} style={{background:l.net>0?'rgba(34,197,94,.03)':''}}>
            <td className="mono">{l.code}</td><td>{l.name}</td>
            <td style={{fontSize:10,color:'#7a7f9a'}}>{l.reason}</td>
            <td style={{fontWeight:700}}>{l.buy}</td>
            <td style={{fontSize:10}}>{l.buy_dept}</td>
          </tr>
        ))}</tbody></table>
      </div>

      {traders.length > 0 && (
        <div className="card">
          <h3 style={{fontSize:13,marginBottom:10}}>机构席位动向 (点击查看详情)</h3>
          <table><thead><tr><th>席位</th><th>代码</th><th>买入(亿)</th><th>卖出(亿)</th><th>1日后</th><th>3日后</th><th>风格</th><th>风险</th></tr></thead>
          <tbody>{traders.map((t,i)=>(
            <tr key={i} style={{cursor:'pointer'}} onClick={()=>setSelected(selected===i?null:i)}>
              <td style={{fontWeight:600,color:'#5b8def'}}>{t.name}</td>
              <td className="mono">{t.code}</td>
              <td style={{color:'#22c55e'}}>+{t.today_buy||0}</td>
              <td style={{color:'#ef4444'}}>-{t.today_sell||0}</td>
              <td style={{fontWeight:700,color:(t.d1||0)>0?'#22c55e':'#ef4444'}}>{(t.d1||0)>0?'+':''}{t.d1||0}%</td>
              <td style={{fontWeight:700,color:(t.d3||0)>0?'#22c55e':'#ef4444'}}>{(t.d3||0)>0?'+':''}{t.d3||0}%</td>
              <td><span className="badge bg-tag">{t.style||'—'}</span></td>
              <td><span className={`badge ${(t.risk||'')==='低'?'bg-up':(t.risk||'')==='高'?'bg-down':'bg-tag'}`}>{t.risk||'—'}风险</span></td>
            </tr>
          ))}</tbody></table>

          {selected !== null && traders[selected] && (
            <div style={{marginTop:12,padding:14,background:'rgba(91,141,239,.06)',borderRadius:10,border:'1px solid rgba(91,141,239,.2)',fontSize:12,lineHeight:2}}>
              <strong style={{color:'#5b8def'}}>{traders[selected].name}</strong> 操盘分析
              <div style={{marginTop:6}}>
                风格: <strong>{traders[selected].style}</strong> |
                跟车风险: <strong style={{color:(traders[selected].risk||'')==='低'?'#22c55e':'#f59e0b'}}>{traders[selected].risk}</strong>
              </div>
              <div>上榜后1日表现: <strong style={{color:(traders[selected].d1||0)>0?'#22c55e':'#ef4444'}}>{(traders[selected].d1||0)>0?'+':''}{traders[selected].d1||0}%</strong></div>
              <div>上榜后3日表现: <strong style={{color:(traders[selected].d3||0)>0?'#22c55e':'#ef4444'}}>{(traders[selected].d3||0)>0?'+':''}{traders[selected].d3||0}%</strong></div>
              <div style={{marginTop:8,color:'#7a7f9a'}}>
                {(traders[selected].d3||0) > 5 ? '✅ 该席位买入后倾向护盘，上榜后3日仍涨，很少次日砸盘' :
                 (traders[selected].d1||0) < -3 ? '⚠️ 该席位习惯次日砸盘出货，跟车容易被套，建议回避' :
                 '该席位表现中性，需结合其他因素判断'}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
