import { useState } from 'react'
export default function ChipDistribution() {
  const [code, setCode] = useState('sh.603976')
  const [data, setData] = useState(null)
  const analyze = () => fetch(`/api/chip/${code}`).then(r=>r.json()).then(setData)
  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>筹码分布</h2>
      <div className="card" style={{marginBottom:12,display:'flex',gap:8}}>
        <input value={code} onChange={e=>setCode(e.target.value)} style={{width:160}} onKeyDown={e=>e.key==='Enter'&&analyze()}/>
        <button className="btn btn-primary btn-sm" onClick={analyze}>分析</button>
      </div>
      {data && (
        <>
          <div className="card" style={{marginBottom:12,height:250,position:'relative'}}>
            <svg viewBox="0 0 500 220" style={{width:'100%',height:'100%'}}>
              {Array.from({length:14}).map((_,i)=>(
                <rect key={i} x={30+i*32} y={20+i*2} width={16+(i<7?i*3:(13-i)*3)} height={180-i*3} fill={i<9?'rgba(34,197,94,.4)':'rgba(239,68,68,.4)'} rx={1}/>
              ))}
              <line x1="20" y1="110" x2="480" y2="110" stroke="#5b8def" strokeWidth="1.5"/>
              <text x="440" y="106" fill="#5b8def" fontSize="9">现价{data.current_price}</text>
              <line x1="20" y1="105" x2="480" y2="105" stroke="#f59e0b" strokeWidth="1" strokeDasharray="6,3"/>
              <text x="440" y="101" fill="#f59e0b" fontSize="9">成本{data.avg_cost}</text>
              <text x="120" y="180" fill="#22c55e" fontSize="9">获利{data.profit_pct}%</text>
              <text x="380" y="80" fill="#ef4444" fontSize="9">套牢{data.loss_pct}%</text>
            </svg>
          </div>
          <div className="grid g4" style={{marginBottom:12}}>
            {[{l:'平均成本',v:data.avg_cost},{l:'获利比例',v:data.profit_pct+'%',c:'#22c55e'},{l:'集中度',v:data.concentration,c:'#22c55e'},{l:'90%区间',v:data.range_90}].map(d=>(
              <div key={d.l} className="card" style={{textAlign:'center'}}><div style={{fontSize:10,color:'#7a7f9a'}}>{d.l}</div><div className="mono" style={{fontSize:20,fontWeight:700,color:d.c||'#e2e4f0'}}>{d.v}</div></div>
            ))}
          </div>
          <div className="insight-box green" style={{padding:10,borderLeft:'3px solid #22c55e',background:'rgba(34,197,94,.04)',borderRadius:4,fontSize:12}}>
            <strong>{data.assessment.structure}</strong>: {data.assessment.support}。{data.assessment.risk}
          </div>
        </>
      )}
    </div>
  )
}
