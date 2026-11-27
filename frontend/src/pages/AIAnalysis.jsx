import { useState } from 'react'

const DEPTHS = [
  { lv:1, label:'快速扫描', time:'~2s', tokens:500 },
  { lv:2, label:'标准分析', time:'~5s', tokens:2000 },
  { lv:3, label:'深度研判', time:'~15s', tokens:8000 },
  { lv:4, label:'极致研报', time:'~45s', tokens:25000 },
  { lv:5, label:'终极对抗', time:'~3min', tokens:100000 },
]

export default function AIAnalysis() {
  const [code, setCode] = useState('sh.600000')
  const [depth, setDepth] = useState(2)
  const [question, setQuestion] = useState('')
  const [chat, setChat] = useState([])
  const [loading, setLoading] = useState(false)

  const analyze = () => {
    setLoading(true)
    setChat(prev => [...prev, { role:'user', text: question || `分析 ${code}` }])
    fetch('/api/ai/analyze', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({ code, depth, question })
    }).then(r => r.json()).then(d => {
      setChat(prev => [...prev, { role:'ai', text: d.report, label: d.label }])
      setLoading(false)
      setQuestion('')
    }).catch(() => setLoading(false))
  }

  return (
    <div>
      <h2 style={{fontSize:18,marginBottom:12}}>AI深度分析 <span style={{fontSize:12,color:'#7a7f9a',fontWeight:400}}>DeepSeek V4</span></h2>

      {/* Depth selector */}
      <div className="card" style={{marginBottom:12}}>
        <div style={{display:'flex',gap:8}}>
          {DEPTHS.map(d => (
            <div key={d.lv} onClick={()=>setDepth(d.lv)}
              style={{flex:1,padding:'10px 8px',borderRadius:10,textAlign:'center',cursor:'pointer',
                border:`2px solid ${depth===d.lv?'#7c5ce7':'#1e2135'}`,
                background:depth===d.lv?'rgba(124,92,231,.1)':'#11131f',transition:'.2s'}}>
              <div className="mono" style={{fontSize:20,fontWeight:700,color:'#7c5ce7'}}>L{d.lv}</div>
              <div style={{fontSize:10,color:'#7a7f9a'}}>{d.label}<br/>{d.time}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Input + Chat */}
      <div className="grid g2">
        <div>
          <div className="card" style={{marginBottom:8}}>
            <div style={{fontSize:13,fontWeight:600,marginBottom:8}}>分析设置</div>
            <input value={code} onChange={e=>setCode(e.target.value)} placeholder="股票代码" style={{width:'100%',marginBottom:8}}/>
            <textarea value={question} onChange={e=>setQuestion(e.target.value)} placeholder="提问 (可选，如: 这只票和浙江鼎力比哪个好？)" rows={2} style={{width:'100%',marginBottom:8}}/>
            <button className="btn btn-primary" onClick={analyze} disabled={loading} style={{width:'100%',padding:10}}>
              {loading ? '分析中...' : '开始分析'}
            </button>
          </div>
          <div className="card">
            <div style={{fontSize:11,color:'#7a7f9a',marginBottom:6}}>快捷提问</div>
            {['和同行业对比哪个好？','现在适合买入吗？','主要风险是什么？','推荐止损价位'].map(q => (
              <div key={q} onClick={()=>setQuestion(q)} style={{fontSize:11,padding:'4px 0',cursor:'pointer',color:'#5b8def'}}>+ {q}</div>
            ))}
          </div>
        </div>
        <div className="card" style={{minHeight:350,display:'flex',flexDirection:'column'}}>
          <div style={{fontSize:13,fontWeight:600,marginBottom:8}}>{DEPTHS.find(d=>d.lv===depth)?.label} — {code}</div>
          <div style={{flex:1,overflowY:'auto',fontSize:12,lineHeight:1.8}}>
            {chat.length === 0 && <div style={{color:'#7a7f9a',textAlign:'center',paddingTop:80}}>🤖 选择深度，输入问题，开始AI分析</div>}
            {chat.map((msg,i) => (
              <div key={i} style={{marginBottom:10,textAlign:msg.role==='user'?'right':'left'}}>
                <div style={{display:'inline-block',padding:'8px 12px',borderRadius:10,fontSize:12,
                  maxWidth:'85%',background:msg.role==='user'?'#5b8def':'#1c1f33',
                  color:msg.role==='user'?'#fff':'#e2e4f0',
                  borderRadius:msg.role==='user'?'10px 10px 0 10px':'10px 10px 10px 0'}}>
                  {msg.role==='ai' && msg.label && <div style={{fontSize:10,color:'#7c5ce7',marginBottom:4}}>[{msg.label}]</div>}
                  <div style={{whiteSpace:'pre-wrap'}}>{msg.text}</div>
                </div>
              </div>
            ))}
            {loading && <div style={{color:'#7a7f9a',fontSize:11}}>🤔 思考中...</div>}
          </div>
        </div>
      </div>
    </div>
  )
}
