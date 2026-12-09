import { useEffect, useState } from 'react'
import {
  checkBasket, fetchMember, fetchMembers, fetchRecommendSearch, fetchSuggest,
  fetchCwStatus, fetchPairs, postDispenseBatch,
} from '@/lib/api.js'
import CustomerBar from '@/components/pos/CustomerBar.jsx'
import DrugSearchBar from '@/components/pos/DrugSearchBar.jsx'
import RecommendationPanel from '@/components/pos/RecommendationPanel.jsx'
import { DEFAULT_EXPIRY, MODE_TABLE } from '@/lib/modes.js'
import BillTable from '@/components/pos/BillTable.jsx'
import ApiInspector from '@/components/common/ApiInspector.jsx'

function loadDispenser() {
  try {
    return localStorage.getItem('pp_dispenser') || ''
  } catch {
    return ''
  }
}

function loadWeights() {
  try {
    const saved = JSON.parse(localStorage.getItem('pp_weights') || '{}')
    return Object.fromEntries(Object.keys(DEFAULT_EXPIRY).map((k) => [k, Number.isFinite(saved[k]) ? saved[k] : DEFAULT_EXPIRY[k]]))
  } catch {
    return { ...DEFAULT_EXPIRY }
  }
}

// ข้อผิดพลาดของการกระทำ: แสดงข้อความที่เซิร์ฟเวอร์ให้มา (เช่น เหตุผลที่ปฏิเสธการจ่าย) ไม่ใช่ข้อความว่า backend ล่ม
function ActionError({ error, onClose }) {
  const refused = error.status && error.status < 500
  return (
    <div className="banner danger" role="alert">
      <b>{refused ? 'ดำเนินการไม่ได้' : 'เกิดข้อผิดพลาด'}</b>
      {error.message}
      {error.detail?.check?.conflicts?.length > 0 && (
        <ul>{error.detail.check.conflicts.map((c, i) => <li key={i}>{c.a} + {c.b}: {c.note}</li>)}</ul>
      )}
      <button type="button" className="link" onClick={onClose}>ปิดข้อความ</button>
    </div>
  )
}

function syncText(cw) {
  if (cw.running) return 'กำลังดึงข้อมูลล่าสุดจาก CW… (ใช้ข้อมูลเดิมไปก่อน)'
  const ok = cw.last?.status === 'success' || cw.last?.status === 'ok' || cw.last?.status === 'done'
  const t = cw.last?.finished_at
  if (!t) return 'ยังไม่เคย sync ข้อมูลจาก CW'
  const when = new Date(t.endsWith('Z') || /[+-]\d\d:?\d\d$/.test(t) ? t : `${t}Z`).toLocaleString('th-TH', { dateStyle: 'short', timeStyle: 'short' })
  return `ข้อมูลจาก CW ซิงค์ล่าสุด ${when}${ok ? '' : ' (ครั้งล่าสุดไม่สำเร็จ ใช้ข้อมูลเดิม)'} · ${cw.usable_products ?? 0} สินค้า`
}

export default function SearchPage() {
  const [members, setMembers] = useState([])
  const [suggestions, setSuggestions] = useState([])
  const [memberId, setMemberId] = useState('')
  const [memberDetail, setMemberDetail] = useState(null) // ผู้ป่วยที่เลือก พร้อมประวัติจ่ายยา
  const [query, setQuery] = useState('')
  const [q, setQ] = useState('') // query ที่หน่วงเวลาแล้ว (ไม่ยิง API ทุกตัวอักษร)
  const [quick, setQuick] = useState('low') // low | max | expiry (balance ยังไม่มี logic)
  const [rankType, setRankType] = useState('blend') // Option 1 = blend, Option 2 = direct
  const mode = MODE_TABLE[rankType][quick]
  // Option 1: % วันหมดอายุของแต่ละกลยุทธ์ (ที่เหลือไปที่กำไร/ราคา) ปรับได้และจำค่าไว้ในเครื่อง
  const [expiryPct, setExpiryPct] = useState(loadWeights)
  const wNow = rankType === 'blend' ? expiryPct[quick] : null
  const settleKey = `${rankType}:${quick}`
  const [settled, setSettled] = useState({ key: '', w: null })
  // หน่วงเวลาตอนลากแถบเพื่อไม่ยิง API รัว; เปลี่ยนกลยุทธ์/Option ใช้ค่าทันที
  useEffect(() => {
    const t = setTimeout(() => setSettled({ key: settleKey, w: wNow }), 300)
    return () => clearTimeout(t)
  }, [settleKey, wNow])
  const wExpiry = settled.key === settleKey ? settled.w : wNow
  const wParam = wExpiry == null ? undefined : String(wExpiry) // "0" ต้องส่งด้วย (ค่าว่างจะถูกข้ามใน api.js)
  const changeExpiryPct = (key, v) =>
    setExpiryPct((cur) => {
      const next = { ...cur, [key]: v }
      try {
        localStorage.setItem('pp_weights', JSON.stringify(next))
      } catch {
        /* ไม่เป็นไร */
      }
      return next
    })
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null) // ข้อผิดพลาดการโหลดข้อมูล/ผลแนะนำ (แสดงแทนที่ผลลัพธ์)
  const [actionError, setActionError] = useState(null) // ข้อผิดพลาดของการกระทำ (ตรวจรายการ/ยืนยันจ่าย) แสดงใกล้รายการจ่าย
  const [dispenser, setDispenser] = useState(loadDispenser)
  const [basket, setBasket] = useState([]) // [{product, ingredient, quantity, role, auto, rank, score, searched}]
  const [check, setCheck] = useState(null)
  const [pairs, setPairs] = useState([])
  const [cw, setCw] = useState(null) // สถานะ sync จาก CW
  const [note, setNote] = useState('')
  const [saving, setSaving] = useState(false)
  const [done, setDone] = useState(null)
  const member = (memberDetail?.id === memberId && memberDetail) || members.find((m) => m.id === memberId) || null
  const basketKey = basket.map((b) => b.product.id).join(',')
  const hasInput = q.trim().length > 0
  const total = basket.reduce((sum, b) => sum + b.product.price * (Number(b.quantity) || 0), 0)

  // ปุ่มลัด: F1 ค้นหายา · F2 ลูกค้า · F3 ลูกค้าใหม่(กลับเป็นลูกค้าทั่วไป) · Esc ปิดคำแนะนำ · Alt+1..4 กลยุทธ์
  useEffect(() => {
    const focus = (id) => document.getElementById(id)?.focus()
    const onKey = (e) => {
      if (e.key === 'F1') { e.preventDefault(); focus('q') }
      else if (e.key === 'F2') { e.preventDefault(); focus('member') }
      else if (e.key === 'F3') { e.preventDefault(); setMemberId(''); focus('member') }
      else if (e.key === 'Escape') { setQuery(''); setQ('') }
      else if (e.altKey && /^Digit[1-3]$/.test(e.code)) { e.preventDefault(); setQuick(['low', 'max', 'expiry'][Number(e.code.slice(5)) - 1]) } // ใช้ตำแหน่งปุ่ม (code) เพื่อให้ใช้ได้ทั้งคีย์บอร์ดไทยและอังกฤษ
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  useEffect(() => {
    Promise.all([fetchMembers(), fetchSuggest()])
      .then(([m, s]) => {
        setMembers(m)
        setSuggestions(s)
      })
      .catch(setError)
  }, [])

  // แสดงเวลา sync ล่าสุด และถามซ้ำทุก 10 วินาทีขณะที่ sync ยังทำงานอยู่
  useEffect(() => {
    let cancelled = false
    let timer
    const load = () =>
      fetchCwStatus()
        .then((st) => {
          if (cancelled) return
          setCw(st)
          if (st.running) timer = setTimeout(load, 10000)
        })
        .catch(() => {})
    load()
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [])

  useEffect(() => {
    const t = setTimeout(() => setQ(query), 350)
    return () => clearTimeout(t)
  }, [query])

  // รายชื่อผู้ป่วยไม่รวมประวัติ (เบา) — ดึงประวัติเฉพาะคนที่เลือก
  useEffect(() => {
    if (!memberId) return setMemberDetail(null)
    let cancelled = false
    fetchMember(memberId)
      .then((m) => !cancelled && setMemberDetail(m))
      .catch((e) => !cancelled && setError(e))
    return () => {
      cancelled = true
    }
  }, [memberId])

  // ดึงผลแนะนำใหม่เมื่อคำค้น/ผู้ป่วย/กลยุทธ์/รายการจ่ายเปลี่ยน (cancelled = ทิ้งผลคำขอเก่า)
  useEffect(() => {
    if (!hasInput) {
      setResult(null)
      setLoading(false)
      return undefined
    }
    let cancelled = false
    setLoading(true)
    fetchRecommendSearch({ q: q.trim(), member_id: memberId, mode, basket: basketKey, w_expiry: wParam })
      .then((r) => !cancelled && (setResult(r), setError(null)))
      .catch((e) => !cancelled && setError(e))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [q, memberId, mode, basketKey, hasInput, wParam])

  // ยาคู่ตามอาการของยาที่เภสัชกรเลือกไว้ในรายการจ่าย
  useEffect(() => {
    if (!basketKey) return setPairs([])
    let cancelled = false
    fetchPairs({ basket: basketKey, member_id: memberId, mode, w_expiry: wParam })
      .then((p) => !cancelled && setPairs(p))
      .catch(() => !cancelled && setPairs([]))
    return () => {
      cancelled = true
    }
  }, [basketKey, memberId, mode, wParam])

  // ตรวจความปลอดภัยทั้งรายการจ่าย (ยาต่อยา + ผู้ป่วย) ทุกครั้งที่รายการ/จำนวน/ผู้ป่วยเปลี่ยน
  const checkKey = basket.map((b) => `${b.product.id}x${b.quantity}`).join(',')
  useEffect(() => {
    if (!basket.length) return setCheck(null)
    let cancelled = false
    checkBasket({
      member_id: memberId || null,
      items: basket.map((b) => ({ product_id: b.product.id, quantity: Math.max(1, Number(b.quantity) || 1) })),
    })
      .then((c) => !cancelled && (setCheck(c), setActionError(null)))
      .catch((e) => !cancelled && setActionError(e))
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [checkKey, memberId])

  const entryOf = (item, role, rank, quantity = 1, auto = false) => ({
    product: item.product, ingredient: item.ingredient, quantity, role, auto, rank, score: item.score,
    searched: item.ingredient.id,
  })

  // เพิ่มยาที่เภสัชกรเลือกเท่านั้น — ฟังก์ชันยาพ่วงถูกปิดไว้
  function addMain(item, quantity) {
    setDone(null)
    setActionError(null)
    if (basket.some((b) => b.product.id === item.product.id)) return
    const rank = (result?.items.findIndex((x) => x.product.id === item.product.id) ?? -1) + 1 || null
    setBasket((cur) => (cur.some((b) => b.product.id === item.product.id) ? cur : [...cur, entryOf(item, 'main', rank, quantity)]))
  }

  const setQty = (id, v) => setBasket((cur) => cur.map((b) => (b.product.id === id ? { ...b, quantity: v } : b)))
  const removeItem = (id) => {
    setActionError(null)
    setBasket((cur) => cur.filter((b) => b.product.id !== id))
  }
  const clearBasket = () => {
    setActionError(null)
    setBasket([])
  }

  function changeDispenser(v) {
    setDispenser(v)
    try {
      localStorage.setItem('pp_dispenser', v)
    } catch {
      /* ไม่เป็นไร */
    }
  }

  async function confirmBasket() {
    setSaving(true)
    try {
      const res = await postDispenseBatch({
        member_id: memberId || null,
        dispensed_by: dispenser || null,
        note: note || null,
        items: basket.map((b) => ({
          product_id: b.product.id,
          quantity: Math.max(1, Number(b.quantity) || 1),
          role: b.role,
          rank: b.rank,
          score: b.score,
          searched_ingredient_id: b.searched || null,
          mode,
          unit: 'all',
          exp: 'all',
        })),
      })
      setDone(res)
      if (memberId) fetchMember(memberId).then(setMemberDetail).catch(() => {}) // ประวัติใหม่ของผู้ป่วย
      clearBasket()
      setNote('')
      setActionError(null)
    } catch (e) {
      // เซิร์ฟเวอร์ปฏิเสธ (เช่น 409): แสดงเหตุผลใกล้ปุ่มยืนยัน และอัปเดตผลตรวจที่เซิร์ฟเวอร์ส่งกลับ ไม่แตะผลแนะนำ
      if (e.detail?.check) setCheck(e.detail.check)
      setActionError(e)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className={`pos-page ${hasInput || pairs.length > 0 ? 'with-panel' : ''}`}>
      <div className="pos-top">
        <CustomerBar members={members} memberId={memberId} onChange={setMemberId} member={member} />
        <div className="pos-total" aria-live="polite">
          <span>ยอดรวม {basket.length} รายการ (บาท)</span>
          <b>{total.toLocaleString('th-TH', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</b>
        </div>
      </div>

      <DrugSearchBar query={query} onQuery={setQuery} suggestions={suggestions} />

      <div className="pos-work">
        <section className="pos-main">
          {actionError && <ActionError error={actionError} onClose={() => setActionError(null)} />}
          {done && (
            <div className="banner ok">
              <b>บันทึกการจ่ายยาแล้ว {done.count} รายการ</b> สต็อกถูกตัดและบันทึกในประวัติเรียบร้อย
              {done.live_check === 'ok' && ' · ตรวจสต็อกและวันหมดอายุกับ CW สดแล้ว'}
              {done.live_check === 'unavailable' && ' · เชื่อมต่อ CW ไม่ได้ จึงใช้ข้อมูลที่ซิงค์ไว้'}
            </div>
          )}
          <BillTable
            basket={basket}
            check={check}
            onQty={setQty}
            onRemove={removeItem}
            onClear={clearBasket}
            dispenser={dispenser}
            onDispenser={changeDispenser}
            note={note}
            onNote={setNote}
            onConfirm={confirmBasket}
            saving={saving}
          />
          {cw && <p className="meta cw-sync">{syncText(cw)}</p>}
          <ApiInspector />
        </section>

        {(hasInput || pairs.length > 0) && (
          <RecommendationPanel
            error={error}
            loading={loading}
            result={result}
            member={member}
            hasInput={hasInput}
            quick={quick}
            onQuick={setQuick}
            rankType={rankType}
            onRankType={setRankType}
            expiryPct={expiryPct}
            onExpiryPct={changeExpiryPct}
            pairs={pairs}
            inBasket={basket.map((b) => b.product.id)}
            onAdd={addMain}
            onClose={() => { setQuery(''); setQ('') }}
          />
        )}
      </div>
    </div>
  )
}
