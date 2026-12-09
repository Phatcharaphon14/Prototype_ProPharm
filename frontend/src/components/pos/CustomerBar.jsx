import { useMemo, useState } from 'react'
import { UserPlus } from 'lucide-react'
import Combobox, { norm } from '../common/Combobox.jsx'

const GENERAL = { key: '', label: 'ลูกค้าทั่วไป', hint: '', search: norm('ลูกค้าทั่วไป general') }

// แถบลูกค้า (สีเหลือง): ค้นด้วยชื่อ เบอร์โทร หรือรหัสลูกค้า — ไม่เลือก = ลูกค้าทั่วไป
// ใต้ช่องแสดงสรุปแพ้ยา/โรคประจำตัวของลูกค้าที่เลือก (ใช้ตรวจความปลอดภัยของยา)
export default function CustomerBar({ members, memberId, onChange, member, onNew }) {
  const [text, setText] = useState('')

  const options = useMemo(
    () => [
      GENERAL,
      ...members.map((m) => ({
        key: m.id,
        label: `${m.name}${m.phone ? ` · ${m.phone}` : ''}`,
        hint: m.id,
        badge: m.allergies.length ? `แพ้ยา ${m.allergies.length}` : null,
        search: norm(`${m.name}${m.phone || ''}${m.phone ? m.phone.replace(/-/g, '') : ''}${m.id}`),
      })),
    ],
    [members],
  )

  function reset() {
    setText('')
    onChange('')
  }

  return (
    <section className="pos-cust" aria-label="ลูกค้า">
      <div className="pos-cust-row">
        <div className="pos-cust-field">
          <Combobox
            id="member"
            value={text}
            onChange={(v) => {
              setText(v)
              if (memberId) onChange('') // พิมพ์ใหม่ = ยกเลิกลูกค้าที่เลือกไว้
            }}
            options={options}
            onPick={(o) => {
              setText(o.key ? o.label : '')
              onChange(o.key)
            }}
            onClear={reset}
            placeholder="ลูกค้าทั่วไป"
            emptyText="ไม่พบลูกค้าที่ตรงกับคำค้น"
            limit={10}
          />
          <kbd className="pos-key">F2</kbd>
        </div>
        <button type="button" className="pos-newcust" onClick={() => { reset(); onNew?.() }}>
          <UserPlus size={16} aria-hidden="true" /> ลูกค้าใหม่ <kbd className="pos-key">F3</kbd>
        </button>
      </div>

      {!member ? (
        <p className="pos-cust-hint">ตรวจประวัติแพ้ยาและโรคประจำตัวไม่ได้</p>
      ) : (
        <p className="pos-cust-hint">
          <b>{member.name}</b> · {member.age} ปี
          {' · '}แพ้ยา:{' '}
          {member.allergies.length ? member.allergies.map((a) => <span key={a.key} className="chip danger">{a.label}</span>) : 'ไม่มี'}
          {' · '}โรคประจำตัว:{' '}
          {member.conditions.length ? member.conditions.map((c) => <span key={c} className="chip warn">{c}</span>) : 'ไม่มี'}
          {member.current_meds?.length > 0 && <> · ยาประจำ: {member.current_meds.map((c) => c.name_en).join(', ')}</>}
        </p>
      )}
    </section>
  )
}
