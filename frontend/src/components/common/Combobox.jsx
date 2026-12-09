import { useEffect, useRef, useState } from 'react'
import { Input } from '@/components/ui/input'

// ช่องพิมพ์ค้นหา + รายการแนะนำ (ใช้ได้ทั้งเลือกสมาชิกและค้นหายา)
// options: [{ key, label, hint?, badge?, search }]  (search = ข้อความตัวพิมพ์เล็กไม่มีช่องว่าง ไว้กรอง)
export const norm = (s) => String(s || '').toLowerCase().replace(/\s+/g, '')

export default function Combobox({
  id, value, onChange, options, onPick, onEnter, placeholder, icon, onClear, emptyText = 'ไม่พบรายการ', limit = 8,
}) {
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(-1)
  const box = useRef(null)

  useEffect(() => {
    const close = (e) => box.current && !box.current.contains(e.target) && setOpen(false)
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])

  const q = norm(value)
  const list = (q ? options.filter((o) => o.search.includes(q)) : options).slice(0, limit)

  function pick(o) {
    setOpen(false)
    setActive(-1)
    onPick(o)
  }

  function onKeyDown(e) {
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setOpen(true)
      setActive((a) => Math.min(a + 1, list.length - 1))
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setActive((a) => Math.max(a - 1, 0))
    } else if (e.key === 'Escape') {
      setOpen(false)
    } else if (e.key === 'Enter') {
      if (open && active >= 0 && list[active]) pick(list[active])
      else {
        setOpen(false)
        onEnter && onEnter()
      }
    }
  }

  return (
    <div className="combo" ref={box}>
      <div className="combo-field">
        {icon && <span className="combo-icon" aria-hidden="true">{icon}</span>}
        <Input
          id={id}
          type="search"
          className="drug-search-input"
          value={value}
          placeholder={placeholder}
          autoComplete="off"
          role="combobox"
          aria-expanded={open}
          onChange={(e) => {
            onChange(e.target.value)
            setOpen(true)
            setActive(-1)
          }}
          onFocus={() => setOpen(true)}
          onKeyDown={onKeyDown}
        />
        {value && onClear && (
          <button type="button" className="combo-clear" aria-label="ล้าง" onClick={onClear}>×</button>
        )}
      </div>
      {open && (
        <ul className="combo-list" role="listbox">
          {list.length === 0 ? (
            <li className="combo-empty">{emptyText}</li>
          ) : (
            list.map((o, i) => (
              <li
                key={o.key}
                role="option"
                aria-selected={i === active}
                className={i === active ? 'active' : ''}
                onMouseEnter={() => setActive(i)}
                onMouseDown={(e) => {
                  e.preventDefault()
                  pick(o)
                }}
              >
                <span className="o-label">{o.label}</span>
                {o.hint && <span className="o-hint">{o.hint}</span>}
                {o.badge && <span className="chip red o-badge">{o.badge}</span>}
              </li>
            ))
          )}
        </ul>
      )}
    </div>
  )
}
