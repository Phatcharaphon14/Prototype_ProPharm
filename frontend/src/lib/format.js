// ตัวช่วยจัดรูปแบบที่ใช้ร่วมกันในหน้าจอ
export const fmt = (n, d = 2) => Number(n).toLocaleString('th-TH', { maximumFractionDigits: d })
export const fmtMoney = (n) => Number(n).toLocaleString('th-TH', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
export const dateTh = (iso) =>
  new Date(iso).toLocaleDateString('th-TH-u-ca-gregory', { day: 'numeric', month: 'short', year: 'numeric' })
export const unitOf = (p) => (p.unit && p.unit !== '-' ? p.unit : 'หน่วย')
