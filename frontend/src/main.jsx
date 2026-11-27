import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter, Routes, Route, NavLink } from 'react-router-dom'
import Dashboard from './pages/Dashboard'
import Scanner from './pages/Scanner'
import StockAnalysis from './pages/StockAnalysis'
import AgentDecision from './pages/AgentDecision'
import AIAnalysis from './pages/AIAnalysis'
import SectorMonitor from './pages/SectorMonitor'
import RealtimeMonitor from './pages/RealtimeMonitor'
import Positions from './pages/Positions'
import RiskControl from './pages/RiskControl'
import TradeJournal from './pages/TradeJournal'
import DailyReview from './pages/DailyReview'
import GlobalMarkets from './pages/GlobalMarkets'
import LimitUp from './pages/LimitUp'
import LongHuBang from './pages/LongHuBang'
import MarginTrading from './pages/MarginTrading'
import MoneyFlow from './pages/MoneyFlow'
import USSectors from './pages/USSectors'
import ChipDistribution from './pages/ChipDistribution'
import PatternScanner from './pages/PatternScanner'
import Backtest from './pages/Backtest'
import MultiCycle from './pages/MultiCycle'
import SectorRotation from './pages/SectorRotation'
import Macro from './pages/Macro'
import InstitutionResearch from './pages/InstitutionResearch'
import ShareholderChange from './pages/ShareholderChange'
import ConvertibleBond from './pages/ConvertibleBond'
import SignalStats from './pages/SignalStats'
import TomorrowPredict from './pages/TomorrowPredict'
import AIBrief from './pages/AIBrief'
import { ToastProvider, useToast } from './components/Toast'
import './index.css'

function App() {
  return (
    <ToastProvider>
    <BrowserRouter>
      <div style={{display:'flex',height:'100vh',background:'#0a0b10',color:'#e2e4f0',fontFamily:'Inter,system-ui,sans-serif'}}>
        <nav style={{width:200,background:'#11131f',borderRight:'1px solid #1e2135',display:'flex',flexDirection:'column',flexShrink:0}}>
          <div style={{padding:'18px 16px',borderBottom:'1px solid #1e2135',display:'flex',alignItems:'center',gap:10}}>
            <div style={{width:32,height:32,background:'linear-gradient(135deg,#5b8def,#7c5ce7)',borderRadius:8,display:'flex',alignItems:'center',justifyContent:'center',fontSize:16,fontWeight:700,color:'#fff'}}>A</div>
            <div style={{fontSize:15,fontWeight:700,letterSpacing:1}}>AST<span style={{color:'#5b8def'}}>A</span></div>
            <div style={{fontSize:10,color:'#7a7f9a',marginLeft:'auto'}}>V2.0</div>
          </div>
          {[
            {to:'/',label:'市场仪表盘',dot:'#5b8def'},
            {to:'/predict',label:'明日预测',dot:'#22c55e',badge:'NEW'},
            {to:'/scanner',label:'量化选股',dot:'#7c5ce7',badge:'TOP'},
            {to:'/agent',label:'Agent决策',dot:'#5b8def',badge:'AI'},
            {to:'/ai',label:'AI分析',dot:'#7c5ce7'},
            {to:'/sectors',label:'板块监控',dot:'#f59e0b'},
            {to:'/realtime',label:'实时盯盘',dot:'#22c55e',badge:'LIVE'},
            {to:'/positions',label:'持仓管理',dot:'#22c55e'},
            {to:'/risk',label:'风控中心',dot:'#ef4444'},
            {to:'/journal',label:'交易日志',dot:'#f59e0b'},
            {to:'/review',label:'每日复盘',dot:'#06b6d4'},
            {to:'/ussectors',label:'美股→A股',dot:'#f59e0b',badge:'NEW'},
            {to:'/global',label:'全球行情',dot:'#06b6d4'},
            {to:'/limitup',label:'涨跌停板',dot:'#ef4444'},
            {to:'/lhb',label:'龙虎榜',dot:'#f59e0b'},
            {to:'/margin',label:'融资融券',dot:'#7c5ce7'},
            {to:'/moneyflow',label:'资金流向',dot:'#22c55e'},
            {to:'/chip',label:'筹码分布',dot:'#ec4899'},
            {to:'/pattern',label:'形态筛选',dot:'#f59e0b'},
            {to:'/backtest',label:'策略回测',dot:'#7c5ce7'},
            {to:'/multicycle',label:'多周期共振',dot:'#06b6d4'},
            {to:'/rotation',label:'行业轮动',dot:'#f59e0b'},
            {to:'/macro',label:'宏观经济',dot:'#5b8def'},
            {to:'/institution',label:'机构调研',dot:'#22c55e'},
            {to:'/shareholder',label:'股东变化',dot:'#ec4899'},
            {to:'/convertible',label:'可转债联动',dot:'#06b6d4'},
            {to:'/signalstats',label:'信号统计',dot:'#f59e0b'},
            {to:'/aibrief',label:'AI简报',dot:'#7c5ce7'},
            {to:'/stock/sh.603976',label:'个股分析',dot:'#f59e0b'},
          ].map(item=>(
            <NavLink key={item.to} to={item.to} end={item.to==='/'} style={({isActive})=>({padding:'8px 10px',margin:'1px 8px',borderRadius:6,display:'flex',alignItems:'center',gap:8,fontSize:13,color:isActive?'#fff':'#b4b8d0',background:isActive?'#5b8def':'transparent',textDecoration:'none',fontWeight:isActive?600:400})}>
              <span style={{width:6,height:6,borderRadius:'50%',background:item.dot}}/>
              {item.label}
              {item.badge && <span style={{fontSize:10,background:'#ef4444',color:'#fff',borderRadius:8,padding:'1px 6px',marginLeft:'auto'}}>{item.badge}</span>}
            </NavLink>
          ))}
        </nav>
        <main style={{flex:1,overflowY:'auto',padding:16}}>
          <Routes>
            <Route path="/" element={<Dashboard/>}/>
            <Route path="/predict" element={<TomorrowPredict/>}/>
            <Route path="/scanner" element={<Scanner/>}/>
            <Route path="/agent" element={<AgentDecision/>}/>
            <Route path="/ai" element={<AIAnalysis/>}/>
            <Route path="/sectors" element={<SectorMonitor/>}/>
            <Route path="/realtime" element={<RealtimeMonitor/>}/>
            <Route path="/positions" element={<Positions/>}/>
            <Route path="/risk" element={<RiskControl/>}/>
            <Route path="/journal" element={<TradeJournal/>}/>
            <Route path="/review" element={<DailyReview/>}/>
            <Route path="/ussectors" element={<USSectors/>}/>
            <Route path="/global" element={<GlobalMarkets/>}/>
            <Route path="/limitup" element={<LimitUp/>}/>
            <Route path="/lhb" element={<LongHuBang/>}/>
            <Route path="/margin" element={<MarginTrading/>}/>
            <Route path="/moneyflow" element={<MoneyFlow/>}/>
            <Route path="/chip" element={<ChipDistribution/>}/>
            <Route path="/pattern" element={<PatternScanner/>}/>
            <Route path="/backtest" element={<Backtest/>}/>
            <Route path="/multicycle" element={<MultiCycle/>}/>
            <Route path="/rotation" element={<SectorRotation/>}/>
            <Route path="/macro" element={<Macro/>}/>
            <Route path="/institution" element={<InstitutionResearch/>}/>
            <Route path="/shareholder" element={<ShareholderChange/>}/>
            <Route path="/convertible" element={<ConvertibleBond/>}/>
            <Route path="/signalstats" element={<SignalStats/>}/>
            <Route path="/aibrief" element={<AIBrief/>}/>
            <Route path="/stock/:code" element={<StockAnalysis/>}/>
          </Routes>
        </main>
      </div>
    </BrowserRouter>
    </ToastProvider>
  )
}

ReactDOM.createRoot(document.getElementById('root')).render(<App/>)
