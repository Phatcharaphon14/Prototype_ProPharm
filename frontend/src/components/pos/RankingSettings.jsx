import { BLEND, DEFAULT_EXPIRY, WEIGHT_PRESETS } from '@/lib/modes.js'

// ตั้งค่าการจัดอันดับ: เลือก Option, อธิบายว่าแต่ละ Option ทำอะไร, และ (Option 1) ปรับสัดส่วนน้ำหนักได้
export default function RankingSettings({ rankType, onRankType, quick, expiryPct, onExpiryPct }) {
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
