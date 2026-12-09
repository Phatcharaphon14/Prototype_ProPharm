import { Link2 } from 'lucide-react'
import RecCard from './RecommendationCard.jsx'

// ชุดยาคู่ตามอาการ: เสนอยาอีกตัวเมื่อเภสัชกรเลือกยาเข้าบิล (ผ่านด่านความปลอดภัยเดียวกับผลแนะนำ) — ใช้การ์ดแบบเดียวกับคำแนะนำยา
export default function PairSuggestions({ groups, inBasket, onAdd }) {
  if (!groups?.length) return null
  return (
    <section className="pairs">
      <h2 className="dx-title"><Link2 size={16} aria-hidden="true" /> ตัวยาที่ขายคู่กัน</h2>
      <div className="pos-rc-list">
        {groups.flatMap((g) =>
          g.partners.map((p) =>
            p.item ? (
              <RecCard key={`${g.symptom}-${p.name}`} item={p.item} added={inBasket.includes(p.item.product.id)} onAdd={onAdd} />
            ) : (
              <div key={`${g.symptom}-${p.name}`} className="pos-rc">
                <div className="pos-rc-top"><b className="pos-rc-name">{p.name}</b></div>
                <div className="pos-rc-mid"><span>{p.reason}</span></div>
              </div>
            ),
          ),
        )}
      </div>
    </section>
  )
}
