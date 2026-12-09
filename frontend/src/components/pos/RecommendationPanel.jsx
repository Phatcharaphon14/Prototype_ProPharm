import { useState } from 'react'
import { Settings, X } from 'lucide-react'
import { QUICK_MODES } from '@/lib/modes.js'
import RecommendationCard from './RecommendationCard.jsx'
import PairSuggestions from './PairSuggestions.jsx'


// แผงคำแนะนำยาด้านขวา — แสดงเมื่อมีคำค้น; คลิกที่ยาเพื่อเพิ่มลงบิล
export default function RecommendationPanel({
  error, loading, result, member, hasInput, quick, onQuick, rankType, onRankType, pairs, inBasket, onAdd, onClose,
}) {
  const [settings, setSettings] = useState(false)
  const watchCount = result?.watch_count ?? 0
  const matched = result ? result.safe_count + watchCount : 0

  return (
    <aside className="pos-panel" aria-label="คำแนะนำยา">
      <header className="pos-panel-head">
        <h2>{hasInput ? `คำแนะนำยา ${result ? `${result.items.length} รายการ` : ''}` : 'ตัวยาที่ขายคู่กัน'}</h2>
        <button type="button" className="pos-panel-x" onClick={onClose} aria-label="ปิดคำแนะนำ">
          <X size={18} aria-hidden="true" /> <kbd className="pos-key">Esc</kbd>
        </button>
      </header>

      <div className="pos-panel-body">
        {hasInput && (
          <>
            <div className="pos-modes" role="group" aria-label="เรียงลำดับ">
              {QUICK_MODES.map((m, i) => (
                <button
                  key={m.key}
                  type="button"
                  className={quick === m.key ? 'on' : ''}
                  aria-pressed={quick === m.key}
                  onClick={() => m.key !== 'balance' && onQuick(m.key)}
                >
                  {m.label} <kbd className="pos-key">Alt+{i + 1}</kbd>
                </button>
              ))}
            </div>
            <button type="button" className="pos-settings" aria-expanded={settings} onClick={() => setSettings((v) => !v)}>
              <Settings size={14} aria-hidden="true" /> ตั้งค่าการจัดอันดับ
            </button>
            {settings && (
              <div className="st-tabs" role="tablist" aria-label="รูปแบบการจัดอันดับ">
                {[['blend', 'Option 1'], ['direct', 'Option 2']].map(([k, t]) => (
                  <button key={k} type="button" role="tab" aria-selected={rankType === k} className={rankType === k ? 'on' : ''} onClick={() => onRankType(k)}>
                    {t}
                  </button>
                ))}
              </div>
            )}
          </>
        )}

        {!hasInput ? null : error ? (
          <div className="banner danger">
            <b>เกิดข้อผิดพลาด</b>
            {error.message} — ตรวจสอบว่า backend ทำงานอยู่
          </div>
        ) : !result ? (
          <div className="results busy">{[0, 1, 2].map((i) => <div key={i} className="skel" />)}</div>
        ) : (
          <div className={`results ${loading ? 'busy' : ''}`}>
            {!member && (
              <div className="banner warn">
                <b>ยังไม่ได้เลือกลูกค้า</b>
                ไม่ได้ตรวจประวัติแพ้ยา โรคประจำตัว และปฏิกิริยาระหว่างยา เภสัชกรต้องตรวจสอบเอง
              </div>
            )}
            {watchCount > 0 && (
              <div className="banner warn">
                <b>{watchCount} รายการติด tag เฝ้าระวัง</b>
                ไม่ตัดออก แต่จัดไว้ท้ายรายการ เภสัชกรพิจารณาเอง
              </div>
            )}
            {result.hidden_ingredients?.length > 0 && (
              <p className="meta">ซ่อนตัวยาที่อยู่ในบิลแล้ว: {result.hidden_ingredients.join(', ')}</p>
            )}
            {result.items.length === 0 ? (
              <p className="pos-panel-none">
                {result.hidden_ingredients?.length ? 'ตัวยาที่ตรงเงื่อนไขอยู่ในบิลแล้ว' : 'ไม่มียาที่ปลอดภัยและมีของพร้อมขายตรงเงื่อนไข'}
              </p>
            ) : (
              <div className="pos-rc-list">
                {result.items.map((it, i) => <RecommendationCard key={it.product.id} item={it} first={i === 0} onAdd={onAdd} />)}
              </div>
            )}
            {matched > result.items.length && (
              <p className="meta pos-panel-more">แสดง {result.items.length} อันดับแรกจาก {matched} รายการ</p>
            )}
            <p className="foot">เภสัชกรเป็นผู้พิจารณาและตัดสินใจจ่ายยาขั้นสุดท้าย</p>
          </div>
        )}

        <PairSuggestions groups={pairs} inBasket={inBasket} onAdd={(it) => onAdd(it, 1)} />
      </div>
    </aside>
  )
}
