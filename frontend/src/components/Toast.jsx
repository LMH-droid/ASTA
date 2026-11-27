import { useState, useEffect, createContext, useContext, useCallback } from 'react'

const ToastContext = createContext()
export const useToast = () => useContext(ToastContext)

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([])

  const addToast = useCallback((msg, type = 'error', duration = 8000) => {
    const id = Date.now() + Math.random()
    setToasts(prev => [...prev.slice(-4), { id, msg, type, duration }])
    setTimeout(() => setToasts(prev => prev.filter(t => t.id !== id)), duration)
  }, [])

  return (
    <ToastContext.Provider value={{ addToast }}>
      {children}
      <div style={{ position: 'fixed', bottom: 20, right: 20, zIndex: 9999, display: 'flex', flexDirection: 'column', gap: 8 }}>
        {toasts.map(t => (
          <div key={t.id} onClick={() => setToasts(prev => prev.filter(x => x.id !== t.id))}
            style={{
              padding: '10px 16px', borderRadius: 10, fontSize: 12, cursor: 'pointer',
              animation: 'slideIn .3s ease', minWidth: 280, maxWidth: 400,
              background: t.type === 'error' ? 'rgba(239,68,68,.95)' :
                         t.type === 'warn' ? 'rgba(245,158,11,.95)' :
                         t.type === 'success' ? 'rgba(34,197,94,.95)' : 'rgba(91,141,239,.95)',
              color: '#fff', boxShadow: '0 8px 24px rgba(0,0,0,.4)',
              display: 'flex', alignItems: 'center', gap: 8
            }}>
            <span>{t.type === 'error' ? '❌' : t.type === 'warn' ? '⚠️' : t.type === 'success' ? '✅' : 'ℹ️'}</span>
            <span style={{flex:1}}>{t.msg}</span>
          </div>
        ))}
      </div>
      <style>{`@keyframes slideIn{from{transform:translateX(100%);opacity:0}to{transform:translateX(0);opacity:1}}`}</style>
    </ToastContext.Provider>
  )
}
