import { X } from 'lucide-react'

import { fmtMoney as fmt } from '@/lib/format.js'

// บิลขาย (1 ลูกค้า : หลายรายการ) — ยืนยันจ่ายทั้งบิลในครั้งเดียว และตรวจความปลอดภัยทั้งบิลก่อนเสมอ
export default function BillTable({
  basket, check, onQty, onRemove, onClear, dispenser, onDispenser, note, onNote, onConfirm, saving,
}) {
  const info = (id) => check?.items?.find((i) => i.product_id === id)
  const ready = check?.ok && !saving

  return (
    <section className="pos-bill" aria-label="รายการในบิล">
      <div className="pos-bill-head" role="row">
        <span>#</span>
        <span>รายการ</span>
        <span className="r">จำนวน</span>
        <span>หน่วย</span>
        <span className="r">ราคา</span>
        <span className="r">รวม</span>
        <span />
      </div>

      {basket.length === 0 ? (
        <div className="pos-bill-empty">ยังไม่มียาในบิล พิมพ์ชื่อยาเพื่อเริ่มขาย</div>
      ) : (
        <div className="pos-bill-body">
          {basket.map((b, idx) => {
            const i = info(b.product.id)
            const unit = b.product.unit && b.product.unit !== '-' ? b.product.unit : 'หน่วย'
            const qty = Number(b.quantity) || 0
            return (
              <div className="pos-bill-row" key={b.product.id} role="row">
                <span className="pos-idx">{idx + 1}</span>
                <div className="pos-bill-name">
                  <b>{b.product.brand}</b>
                  <div className="meta">{b.ingredient.name_en}{b.product.strength && b.product.strength !== '-' ? ` ${b.product.strength}` : ''}</div>
                  {i?.problems?.map((t, k) => <div key={`p${k}`} className="err">{t}</div>)}
                  {i?.warnings?.map((w, k) => <div key={`w${k}`} className="b-warn">{w.text}</div>)}
                </div>
                <input
                  className="pos-qty"
                  type="number"
                  min="1"
                  max={b.product.stock}
                  step="1"
                  value={b.quantity}
                  aria-label={`จำนวน ${b.product.brand}`}
                  onChange={(e) => onQty(b.product.id, e.target.value)}
                />
                <span className="meta">{unit}</span>
                <span className="r">{fmt(b.product.price)}</span>
                <b className="r">{fmt(b.product.price * qty)}</b>
                <button type="button" className="pos-del" onClick={() => onRemove(b.product.id)} aria-label={`เอา ${b.product.brand} ออก`}>
                  <X size={16} aria-hidden="true" />
                </button>
              </div>
            )
          })}
        </div>
      )}

      {basket.length > 0 && (
        <footer className="pos-bill-foot">
          {check?.conflicts?.length > 0 && (
            <div className="banner danger">
              <b>ยาในรายการห้ามใช้ร่วมกัน — ยังจ่ายไม่ได้</b>
              <ul>{check.conflicts.map((c, k) => <li key={k}>{c.a} + {c.b}: {c.note}</li>)}</ul>
              เอาออกอย่างน้อย 1 รายการจึงจะยืนยันจ่ายได้
            </div>
          )}
          {check?.warnings?.length > 0 && (
            <div className="banner warn">
              <b>ข้อควรระวังของรายการจ่าย (เภสัชกรพิจารณาเอง)</b>
              <ul>{check.warnings.map((w, k) => <li key={k}>{w.text}</li>)}</ul>
            </div>
          )}
          {check?.ok && check.conflicts.length === 0 && (
            <div className="banner ok">ตรวจความปลอดภัยของทั้งบิลแล้ว: ไม่พบปัญหาที่ห้ามจ่าย</div>
          )}
          {check && !check.ok && !check.conflicts?.length && (
            <div className="banner danger">บิลนี้ยังไม่ผ่านการตรวจ — ดูรายการที่มีข้อความสีแดงด้านบน</div>
          )}

          <div className="pos-bill-actions">
            <input className="field" placeholder="ชื่อผู้จ่ายยา (ไม่บังคับ)" value={dispenser} onChange={(e) => onDispenser(e.target.value)} maxLength={80} />
            <input className="field" placeholder="หมายเหตุ (ไม่บังคับ)" value={note} onChange={(e) => onNote(e.target.value)} maxLength={500} />
            <button type="button" className="btn ghost" disabled={saving} onClick={onClear}>ล้างบิล</button>
            <button type="button" className="btn" disabled={!ready} onClick={onConfirm}>
              {saving ? 'กำลังบันทึก…' : `ยืนยันจ่ายทั้งหมด (${basket.length})`}
            </button>
          </div>
        </footer>
      )}
    </section>
  )
}
