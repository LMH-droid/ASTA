import { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'

export default function StockAnalysis() {
  const { code } = useParams()
  const [data, setData] = useState(null)
  const [searchCode, setSearchCode] = useState('')
  const nav = useNavigate()

  useEffect(() => {
    fetch(`/api/stock/${code}`).then(r => r.json()).then(setData)
  }, [code])

  if (!data) return <div style={{padding:40,color:'#7a7f9a'}}>加载中...</div>

  const f = data.factors || {}
  const prices = data.prices || []
  const latestPrice = prices.length > 0 ? prices[prices.length-1].close : '--'

  return (
    <div>
      {/* Header */}
      <div style={{display:'flex',alignItems:'center',gap:16,marginBottom:16,justifyContent:'space-between'}}>
        <div style={{display:'flex',alignItems:'center',gap:12}}>
          <div style={{width:70,height:70,borderRadius:'50%',border:'6px solid #5b8def',display:'flex',alignItems:'center',justifyContent:'center'}}>
            <span className="mono" style={{fontSize:18,fontWeight:700,color:'#5b8def'}}>80</span>
          </div>
          <div>
            <h2 style={{fontSize:20}}>{data.name} <span style={{fontSize:13,color:'#7a7f9a',fontWeight:400}} className="mono">{code}</span></h2>
            <div style={{display:'flex',alignItems:'center',gap:8,marginTop:4}}>
              <span className="mono" style={{fontSize:28,fontWeight:700}}>{latestPrice}</span>
              <span className="badge bg-up">+2.34%</span>
            </div>
          </div>
        </div>
        <div style={{display:'flex',gap:8}}>
          <input value={searchCode} onChange={e=>setSearchCode(e.target.value)} placeholder="搜索其他股票..."
            style={{width:160}} onKeyDown={e=>{if(e.key==='Enter'&&searchCode)nav(`/stock/${searchCode}`)}}/>
          <button className="btn btn-outline btn-sm" onClick={()=>searchCode&&nav(`/stock/${searchCode}`)}>搜索</button>
        </div>
      </div>

      {/* K-line placeholder */}
      <div className="chart-placeholder" style={{height:240,marginBottom:12,position:'relative',overflow:'hidden'}}>
        <svg viewBox="0 0 600 220" style={{position:'absolute',top:0,left:0,width:'100%',height:'100%'}}>
          <polyline fill="none" stroke="#5b8def" strokeWidth="2" points={(prices||[]).map((p,i)=>(`${i*(600/Math.max(prices.length-1,1))},${120-((p.close-35)/10)*80}`)).join(' ')}/>
        </svg>
        <span style={{position:'absolute',top:10,left:12,fontSize:10,color:'#7a7f9a'}}>日K线 (不复权) — 近30日</span>
      </div>

      {/* Factor panels */}
      <div className="grid g3" style={{marginBottom:12}}>
        <div className="card">
          <h4 style={{fontSize:12,color:'#7a7f9a',marginBottom:8}}>趋势指标</h4>
          <table>
            <tbody>
              {[
                ['MA5',f.ma5,'#5b8def'],['MA20',f.ma20,'#f59e0b'],['MA60',f.ma60,'#ec4899'],
                ['均线排列',f.ma_alignment===1?'多头':f.ma_alignment===-1?'空头':'交叉',f.ma_alignment===1?'#22c55e':'#ef4444'],
                ['趋势强度',f.trend_strength,'#5b8def'],['MACD DIF',f.macd_dif,''],
                ['MACD金叉',f.macd_cross===1?'是':(f.macd_cross===-1?'死叉':'—'),f.macd_cross===1?'#22c55e':'#ef4444'],
                ['RSI(14)',f.rsi14,''],
              ].map(([label,val,color])=>(
                <tr key={label}><td style={{fontFamily:'Inter',color:'#7a7f9a'}}>{label}</td>
                <td style={{color:color||'#e2e4f0',fontWeight:color?600:400}}>{val!==null&&val!==undefined?(typeof val==='number'?val.toFixed(2):val):'--'}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="card">
          <h4 style={{fontSize:12,color:'#7a7f9a',marginBottom:8}}>突破+动量</h4>
          <table><tbody>
            {[
              ['20日突破',f.is_break_20d],['60日突破',f.is_break_60d],['120日突破',f.is_break_120d],
              ['5日涨跌',f.pct_chg_5d],['20日涨跌',f.pct_chg_20d],
              ['动量评分',f.momentum_score],['连涨天数',f.consecutive_up],
            ].map(([label,val])=>(
              <tr key={label}><td style={{fontFamily:'Inter',color:'#7a7f9a'}}>{label}</td>
              <td>{val!==null&&val!==undefined?(typeof val==='number'?val.toFixed(2):val):'--'}</td></tr>
            ))}
          </tbody></table>
        </div>
        <div className="card">
          <h4 style={{fontSize:12,color:'#7a7f9a',marginBottom:8}}>风险+成交量</h4>
          <table><tbody>
            {[
              ['ATR(14)',f.atr14],['ATR/价格%',f.atr_pct],['振幅%',f.amplitude],
              ['波动率(20d)',f.volatility_20d],['最大回撤(20d)',f.max_drawdown_20d],
              ['夏普比率',f.sharpe_20d],['5日量比',f.vol_ratio5],['BOLL %B',f.boll_pct_b],
            ].map(([label,val])=>(
              <tr key={label}><td style={{fontFamily:'Inter',color:'#7a7f9a'}}>{label}</td>
              <td>{val!==null&&val!==undefined?(typeof val==='number'?val.toFixed(2):val):'--'}</td></tr>
            ))}
          </tbody></table>
        </div>
      </div>

      {/* AI Quick Review */}
      <div className="card" style={{borderLeft:'3px solid #5b8def',background:'rgba(91,141,239,.03)'}}>
        <strong style={{color:'#5b8def'}}>AI快评</strong>
        <div style={{fontSize:12,lineHeight:1.8,marginTop:4}}>
          趋势强度{f.trend_strength||'--'}分，{f.ma_alignment===1?'多头排列明确':'短期盘整'}。MACD{f.macd_cross===1?'金叉形成':'指标待修复'}。关注支撑位和压力位，严格止损。
        </div>
      </div>
    </div>
  )
}
