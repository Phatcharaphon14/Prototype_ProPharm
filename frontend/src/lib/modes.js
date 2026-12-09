// ปุ่มลัด (Alt+1..4): โหมดจริงขึ้นกับ Option ที่ตั้งไว้ใน "ตั้งค่าการจัดอันดับ"
// Option 1 = ผสมคะแนน (ปรับสัดส่วนได้), Option 2 = เรียงตรงตามค่าเดียว; Balance ยังไม่มี logic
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

// Option 1: แต่ละกลยุทธ์ผสม "ปัจจัยหลัก" กับ "วันหมดอายุ" (รวมกัน 100%)
// defaultExpiry = % วันหมดอายุเริ่มต้น (ตรงกับ MODES ใน backend/app/recommendation.py)
export const BLEND = {
  low: { name: 'Low Cost', main: 'ราคาถูก', defaultExpiry: 20 },
  max: { name: 'Max Profit', main: 'กำไร', defaultExpiry: 20 },
  expiry: { name: 'ใกล้หมดอายุ', main: 'กำไร', defaultExpiry: 80 },
}
export const DEFAULT_EXPIRY = Object.fromEntries(Object.entries(BLEND).map(([k, v]) => [k, v.defaultExpiry]))
export const WEIGHT_PRESETS = [80, 60, 50, 40, 20] // % ของปัจจัยหลักที่กดเลือกเร็ว
