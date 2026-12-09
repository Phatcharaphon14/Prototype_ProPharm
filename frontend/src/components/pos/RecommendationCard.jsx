import { dateTh, fmt, unitOf } from '@/lib/format.js'

const CHIP = { best: 'rec', expiry: 'warn', cheap: 'teal', noreturn: 'danger', substitute: 'sub' }

export default function RecommendationCard({ item, first, added, onAdd }) {
  const p = item.product
  const ing = item.ingredient
  const unit = unitOf(p)
  const labels = (item.labels || []).filter((l) => l.kind in CHIP)
  const profit = item.profit ?? p.price - p.cost
  const soldOut = p.stock <= 0

  return (
    <button
      type="button"
      className={`pos-rc ${first ? 'first' : ''}`}
      disabled={soldOut || added}
      onClick={() => onAdd(item, 1)}
      aria-label={`เพิ่ม ${p.brand} ลงบิล`}
    >
      <div className="pos-rc-top">
        <b className="pos-rc-name">{p.brand}</b>
        <b className="pos-rc-price">{added ? 'อยู่ในบิล' : <>{fmt(p.price)} <small>บาท</small></>}</b>
      </div>
      <div className="pos-rc-mid">
        <span>{ing.name_en}{p.strength && p.strength !== '-' ? ` ${p.strength}` : ''}</span>
        <span>เหลือ {fmt(p.stock, 0)} {unit}</span>
      </div>
      {(labels.length > 0 || item.watch_rank > 0) && (
        <div className="pos-rc-chips">
          {labels.map((l, i) => <span key={i} className={`chip ${CHIP[l.kind]}`}>{l.text}</span>)}
          {item.watch_rank > 0 && <span className="chip danger">เฝ้าระวัง</span>}
        </div>
      )}
      <div className="pos-rc-line">
        <span>หมดอายุ {dateTh(p.expiry_date)}</span>
        <b className={`pos-rc-profit ${profit < 0 ? 'neg' : ''}`}>กำไร {fmt(profit)} บาท</b>
      </div>
      {item.watch?.map((w, i) => <div key={`w${i}`} className="rc-warn">{w.text}</div>)}
      {item.warnings?.map((w, i) => <div key={i} className="rc-warn">{w.text}</div>)}
    </button>
  )
}

