// ปุ่มลัด (Alt+1..4): โหมดจริงขึ้นกับ Option ที่ตั้งไว้ใน "ตั้งค่าการจัดอันดับ"
// Option 1 = ผสมคะแนน, Option 2 = เรียงตรงตามค่าเดียว; Balance ยังไม่มี logic
export const QUICK_MODES = [
  { key: 'low', label: 'Low Cost' },
  { key: 'max', label: 'Max Profit' },
  { key: 'expiry', label: 'ใกล้หมดอายุ' },
  { key: 'balance', label: 'Balance' },
]
export const MODE_TABLE = {
  blend: { low: 'lowcost', max: 'profit', expiry: 'clearance' },
  direct: { low: 'direct_lowcost', max: 'direct_profit', expiry: 'direct_clearance' },
}
