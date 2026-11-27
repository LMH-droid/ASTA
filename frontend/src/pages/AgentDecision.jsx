import { useState } from 'react'

export default function AgentDecision() {
  const [code, setCode] = useState('sh.603976')
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)

  const analyze = () => {
    setLoading(true)
    fetch(`/api/agent/decision/${code}`)
      .then(r => r.json()).then(d => { setResult(d); setLoading(false) })
      .catch(() => setLoading(false))
  }

  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>Agent综合决策</h2>

      <div className="card" style={{marginBottom:12}}>
        <div style={{display:'flex',gap:8,alignItems:'center'}}>
          <input value={code} onChange={e=>setCode(e.target.value)} placeholder="输入股票代码" style={{width:160}} onKeyDown={e=>e.key==='Enter'&&analyze()}/>
          <button className="btn btn-primary" onClick={analyze} disabled={loading}>
            {loading ? '分析中...' : 'Agent分析'}
          </button>
          <span style={{fontSize:10,color:'#7a7f9a'}}>量化46.7% + Agent增强预估 +3~5%胜率</span>
        </div>
      </div>

      {result && (
        <>
          {/* Decision Banner */}
          <div className="card" style={{
            marginBottom:12,
            borderLeft: `4px solid ${result.decision.includes('BUY')?'#22c55e':result.decision.includes('WATCH')?'#f59e0b':'#ef4444'}`,
            background: result.decision.includes('BUY')?'rgba(34,197,94,.05)':result.decision.includes('WATCH')?'rgba(245,158,11,.05)':'rgba(239,68,68,.05)'
          }}>
            <div style={{display:'flex',alignItems:'center',gap:16}}>
              <div className="mono" style={{fontSize:40,fontWeight:700,color:result.decision.includes('BUY')?'#22c55e':result.decision.includes('WATCH')?'#f59e0b':'#ef4444'}}>
                {result.decision}
              </div>
              <div>
                <div style={{fontSize:14,color:'#e2e4f0'}}>{result.name} ({result.code}) | 综合评分: <strong>{result.total_score}/100</strong></div>
                <div style={{fontSize:12,color:'#7a7f9a',marginTop:4}}>置信度: {result.confidence} | 数据日期: {result.date}</div>
              </div>
            </div>
            <div style={{marginTop:10,fontSize:12,lineHeight:1.8,color:'#b4b8d0'}}>{result.reasoning}</div>
          </div>

          {/* 五维面板 */}
          <div className="grid g3" style={{marginBottom:12}}>
            <div className="card" style={{borderLeft:'3px solid #5b8def'}}>
              <strong style={{fontSize:12}}>量化评分</strong>
              <div style={{fontSize:10,color:'#7a7f9a',lineHeight:2,marginTop:4}}>
                综合: {result.quant.score}分<br/>
                趋势: {result.quant.trend} | 突破: {result.quant.breakout}<br/>
                量能: {result.quant.vol} | 强度: {result.quant.strength}<br/>
                ML概率: {result.quant.ml_prob}%<br/>
                入场: <span style={{color:result.quant.entry_ok?'#22c55e':'#ef4444'}}>{result.quant.entry_ok ? '✅通过':'❌不满足'} ({result.quant.signals}/5)</span>
              </div>
            </div>
            <div className="card" style={{borderLeft:'3px solid #f59e0b'}}>
              <strong style={{fontSize:12}}>板块联动</strong>
              <div style={{fontSize:10,color:'#7a7f9a',lineHeight:2,marginTop:4}}>
                行业: {result.sector.name}<br/>
                涨跌: <span style={{color:result.sector.pct>0?'#22c55e':'#ef4444'}}>{result.sector.pct>0?'+':''}{result.sector.pct}%</span><br/>
                排名: {result.sector.rank}<br/>
                资金: {result.sector.flow}
              </div>
            </div>
            <div className="card" style={{borderLeft:'3px solid #06b6d4'}}>
              <strong style={{fontSize:12}}>大盘环境</strong>
              <div style={{fontSize:10,color:'#7a7f9a',lineHeight:2,marginTop:4}}>
                指数: <span style={{color:result.market.index_pct>=0?'#22c55e':'#ef4444'}}>{result.market.index_pct>=0?'+':''}{result.market.index_pct}%</span><br/>
                状态: {result.market.status}<br/>
                <span style={{fontSize:9}}>{result.market.index_pct < -0.5 ? '⚠ 大盘偏弱，仓位减半' : '✅ 大盘正常，可正常操作'}</span>
              </div>
            </div>
          </div>

          {/* Score breakdown */}
          <div className="card">
            <strong style={{fontSize:12}}>评分构成</strong>
            <div className="grid g3" style={{marginTop:8,gap:8}}>
              <div style={{textAlign:'center',padding:8,background:'rgba(91,141,239,.08)',borderRadius:8}}>
                <div style={{fontSize:9,color:'#7a7f9a'}}>量化信号</div><div style={{fontSize:18,fontWeight:700,color:'#5b8def'}}>+{result.quant.entry_ok?45:15}</div>
              </div>
              <div style={{textAlign:'center',padding:8,background:'rgba(34,197,94,.08)',borderRadius:8}}>
                <div style={{fontSize:9,color:'#7a7f9a'}}>板块+资金</div><div style={{fontSize:18,fontWeight:700,color:'#22c55e'}}>+{result.sector.pct>0?15:5}</div>
              </div>
              <div style={{textAlign:'center',padding:8,background:'rgba(245,158,11,.08)',borderRadius:8}}>
                <div style={{fontSize:9,color:'#7a7f9a'}}>大盘环境</div><div style={{fontSize:18,fontWeight:700,color:'#f59e0b'}}>+{result.market.index_pct>-0.5?10:5}</div>
              </div>
            </div>
          </div>
        </>
      )}

      {!result && !loading && (
        <div className="card" style={{textAlign:'center',padding:40,color:'#7a7f9a'}}>
          <div style={{fontSize:40,marginBottom:10}}>🤖</div>
          输入股票代码，点击"Agent分析"查看综合决策
        </div>
      )}
    </div>
  )
}
