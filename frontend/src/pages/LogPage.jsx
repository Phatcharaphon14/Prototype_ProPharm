import { useEffect, useState } from 'react'
import { fetchDispenseLog } from '@/lib/api.js'

const when = (iso) =>
  new Date(iso).toLocaleString('th-TH', { day: 'numeric', month: 'short', year: '2-digit', hour: '2-digit', minute: '2-digit' })

export default function LogPage() {
  const [rows, setRows] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    fetchDispenseLog().then(setRows).catch(setError)
  }, [])

  return (
    <div className="page">
      <h2 className="section-title">ประวัติการเลือกจ่ายยา</h2>
      <p className="meta" style={{ marginBottom: 12 }}>
        บันทึกทุกครั้งที่เภสัชกรกด “เลือกจ่ายยานี้” (ข้อมูลนี้ใช้ต่อยอดวิเคราะห์หรือฝึกโมเดลในอนาคตได้)
      </p>
      <div className="card">
        {error && <div className="banner danger">{error.message}</div>}
        {!rows && !error && <p className="meta">กำลังโหลด…</p>}
        {rows && rows.length === 0 && <p className="meta">ยังไม่มีการบันทึก</p>}
        {rows && rows.length > 0 && (
          <div className="tblwrap">
            <table className="tbl">
              <thead>
                <tr>
                  <th>เวลา</th><th>ผู้จ่ายยา</th><th>สมาชิก</th><th>ยาที่เลือก</th><th>อันดับ</th><th>โหมด</th>
                  <th>ข้อควรระวังตอนเลือก</th><th>หมายเหตุ</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.id}>
                    <td>{when(r.ts)}</td>
                    <td>{r.dispensed_by || '-'}</td>
                    <td>{r.member_id || '-'}</td>
                    <td><b>{r.brand}</b><div className="meta">{r.ingredient_id}</div></td>
                    <td>{r.rank ?? '-'}</td>
                    <td>{r.mode}</td>
                    <td>{r.warnings || '-'}</td>
                    <td>{r.note || '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
