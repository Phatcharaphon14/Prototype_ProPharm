import { useState } from 'react'
import { Toaster } from '@/components/ui/toast'
import SearchPage from './pages/SearchPage.jsx'
import LogPage from './pages/LogPage.jsx'

export default function App() {
  const [tab, setTab] = useState('search')
  return (
    <>
      <header className="topbar">
        <div className="topbar-in">
          <div className="brand">
            <img className="logo" src="/logo.png" alt="ProPharm" width="42" height="34" />
            <div>
              <h1>ProPharm</h1>
              <p>ระบบแนะนำยา</p>
            </div>
          </div>
          <nav className="tabs" aria-label="เมนู">
            <button className={`tab ${tab === 'search' ? 'on' : ''}`} onClick={() => setTab('search')}>ค้นหายา</button>
            <button className={`tab ${tab === 'log' ? 'on' : ''}`} onClick={() => setTab('log')}>ประวัติการเลือกจ่าย</button>
          </nav>
          <span className="branch-note">ข้อมูลมาจากสาขา 1</span>
        </div>
      </header>
      {/* ซ่อนแต่ไม่ถอดหน้าค้นหา เพื่อให้สถานะที่กำลังทำอยู่ไม่หายเมื่อสลับแท็บ */}
      <div hidden={tab !== 'search'}><SearchPage /></div>
      {tab === 'log' && <LogPage />}
      <Toaster />
    </>
  )
}
