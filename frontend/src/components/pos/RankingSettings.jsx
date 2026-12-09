import { useState } from 'react'
import { BLEND, DEFAULT_EXPIRY, QUICK_MODES, WEIGHT_PRESETS } from '@/lib/modes.js'

// ตั้งค่าการจัดอันดับ: เลือก Option, อธิบายว่าแต่ละ Option ทำอะไร, และ (Option 1) ปรับสัดส่วนน้ำหนักได้
export default function RankingSettings({ rankType, onRankType, quick, expiryPct, onExpiryPct }) {
  const [help, setHelp] = useState(false)
  const cfg = BLEND[quick]
  const e = expiryPct[quick]
  const main = 100 - e
  const changed = e !== DEFAULT_EXPIRY[quick]

  return (
    <div className="rs">
      <div className="st-tabs" role="tablist" aria-label="รูปแบบการจัดอันดับ">
        {[['blend', 'จัดอันดับโดยการให้คะแนน'], ['direct', 'จัดอันดับตามกลยุทธ์']].map(([k, t]) => (
          <button key={k} type="button" role="tab" aria-selected={rankType === k} className={rankType === k ? 'on' : ''} onClick={() => onRankType(k)}>
            {t}
          </button>
        ))}
      </div>

      {rankType === 'blend' ? (
        <>
          <p className="rs-lead">
            <b>Option 1 · การให้คะแนน</b>
            <br />
            ระบบคำนวณคะแนนรวมจาก 2 เงื่อนไข โดยกำหนดน้ำหนักคะแนนตามกลยุทธ์ที่เลือก และเรียงลำดับยาจากคะแนนรวมสูงสุดไปต่ำสุด
          </p>

          {cfg ? (
            <div className="rs-weight">
              <div className="rs-weight-title">ปรับสัดส่วนของ <b>{cfg.name}</b></div>
              <div className="rs-weight-nums">
                <span><b>{main}%</b> {cfg.main}</span>
                <span>วันหมดอายุ <b>{e}%</b></span>
              </div>
              <input
                type="range"
                min="0"
                max="100"
                step="5"
                value={main}
                aria-label={`สัดส่วน${cfg.main} (ที่เหลือเป็นวันหมดอายุ)`}
                onChange={(ev) => onExpiryPct(quick, 100 - Number(ev.target.value))}
              />
              <div className="rs-presets" role="group" aria-label="ค่าที่ตั้งไว้ให้เลือก">
                {WEIGHT_PRESETS.map((v) => (
                  <button key={v} type="button" className={main === v ? 'on' : ''} onClick={() => onExpiryPct(quick, 100 - v)}>
                    {v}/{100 - v}
                  </button>
                ))}
                {changed && (
                  <button type="button" className="rs-reset" onClick={() => onExpiryPct(quick, DEFAULT_EXPIRY[quick])}>
                    ค่าเริ่มต้น
                  </button>
                )}
              </div>
            </div>
          ) : null}

          <button type="button" className="link rs-toggle" aria-expanded={help} onClick={() => setHelp((v) => !v)}>
            {help ? 'ซ่อนคำอธิบาย' : 'Option 1 คำนวณอย่างไร?'}
          </button>
          {help && (
            <div className="rs-help">
              <ul>
                {QUICK_MODES.filter((m) => BLEND[m.key]).map((m) => (
                  <li key={m.key}>
                    <b>{BLEND[m.key].name}</b> = {BLEND[m.key].main} {100 - expiryPct[m.key]}% + วันหมดอายุ {expiryPct[m.key]}%
                  </li>
                ))}
              </ul>
              <ul className="rs-notes">
                <li><b>กำไร</b> คือ ราคาขาย − ต้นทุน เป็นบาท เทียบกับยาที่กำไรสูงสุดในรายการ (ได้เต็มเมื่อกำไรสูงสุด)</li>
                <li><b>ราคาถูก</b> เทียบเฉพาะยาตัวเดียวกันและชนิดเดียวกัน (เม็ดกับน้ำแยกกัน) ไม่เทียบข้ามตัวยา</li>
                <li><b>วันหมดอายุ</b> ยิ่งใกล้หมดอายุยิ่งได้คะแนนสูง: ภายใน 3 เดือนเต็ม, 6 เดือน 66%, 9 เดือน 33%
                  และถ้าคืนผู้ผลิตไม่ได้จะได้เพิ่มอีก</li>
                <li>ยาที่ติดป้าย <b>เฝ้าระวัง</b> (แพ้ยา/ปฏิกิริยา) จะอยู่ท้ายรายการเสมอ ไม่ว่าคะแนนเท่าไร</li>
                <li>ตั้งสัดส่วนเป็น 100/0 หรือ 0/100 ได้ ถ้าต้องการให้ใช้เรื่องเดียว</li>
              </ul>
            </div>
          )}
        </>
      ) : (
        <div className="rs-lead">
          <b>Option 2 · เรียงจากกลยุทธ์ที่เลือก</b>
          <ul className="rs-list">
            <li>Low Cost = ราคาต่ำสุดขึ้นก่อน</li>
            <li>Max Profit = กำไร (บาท) สูงสุดขึ้นก่อน</li>
            <li>ใกล้หมดอายุ = เหลืออายุน้อยสุดขึ้นก่อน</li>
          </ul>
        </div>
      )}
    </div>
  )
}
