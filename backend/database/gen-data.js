// สร้างข้อมูลจำลอง (mock) ยา 200 รายการ + สมาชิก -> data.js
// ข้อมูลทั้งหมดเป็นตัวอย่างเพื่อสาธิตเท่านั้น ไม่ใช่ข้อมูลทางการแพทย์จริง
// รัน: node gen-data.js
const fs = require('fs');

function rng(seed) { // mulberry32 (ผลเหมือนเดิมทุกครั้ง)
  return function () {
    seed |= 0; seed = (seed + 0x6D2B79F5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const R = rng(20261111);
const pick = a => a[Math.floor(R() * a.length)];
const between = (a, b) => a + R() * (b - a);

// groups = กลุ่มยาที่ตัวยานี้อยู่ / cross = กลุ่มที่แพ้ข้ามกันได้ / cautions = โรคที่ต้องระวัง
const INGREDIENTS = [
  { id: 'paracetamol', th: 'พาราเซตามอล', en: 'Paracetamol', cat: 'แก้ปวด ลดไข้', strength: '500 mg', form: 'เม็ด', base: 20, groups: [], cross: [], cautions: ['โรคตับ'] },
  { id: 'ibuprofen', th: 'ไอบูโพรเฟน', en: 'Ibuprofen', cat: 'แก้ปวด ลดอักเสบ (NSAIDs)', strength: '400 mg', form: 'เม็ด', base: 45, groups: ['nsaid'], cross: [], cautions: ['โรคไต', 'โรคกระเพาะ', 'โรคหอบหืด', 'ความดันสูง', 'ตั้งครรภ์'] },
  { id: 'diclofenac', th: 'ไดโคลฟีแนค', en: 'Diclofenac', cat: 'แก้ปวด ลดอักเสบ (NSAIDs)', strength: '25 mg', form: 'เม็ด', base: 50, groups: ['nsaid'], cross: [], cautions: ['โรคไต', 'โรคกระเพาะ', 'โรคหัวใจ', 'ความดันสูง', 'ตั้งครรภ์'] },
  { id: 'naproxen', th: 'นาพรอกเซน', en: 'Naproxen', cat: 'แก้ปวด ลดอักเสบ (NSAIDs)', strength: '250 mg', form: 'เม็ด', base: 55, groups: ['nsaid'], cross: [], cautions: ['โรคไต', 'โรคกระเพาะ', 'โรคหอบหืด', 'ตั้งครรภ์'] },
  { id: 'mefenamic', th: 'กรดเมเฟนามิก', en: 'Mefenamic acid', cat: 'แก้ปวดประจำเดือน (NSAIDs)', strength: '500 mg', form: 'แคปซูล', base: 40, groups: ['nsaid'], cross: [], cautions: ['โรคไต', 'โรคกระเพาะ', 'ตั้งครรภ์'] },
  { id: 'aspirin', th: 'แอสไพริน', en: 'Aspirin', cat: 'แก้ปวด ลดไข้ (NSAIDs)', strength: '300 mg', form: 'เม็ด', base: 25, groups: ['nsaid'], cross: [], cautions: ['โรคกระเพาะ', 'โรคหอบหืด', 'ตั้งครรภ์'] },
  { id: 'amoxicillin', th: 'อะม็อกซีซิลลิน', en: 'Amoxicillin', cat: 'ยาปฏิชีวนะ', strength: '500 mg', form: 'แคปซูล', base: 70, groups: ['penicillin'], cross: [], cautions: [] },
  { id: 'ampicillin', th: 'แอมพิซิลลิน', en: 'Ampicillin', cat: 'ยาปฏิชีวนะ', strength: '500 mg', form: 'แคปซูล', base: 60, groups: ['penicillin'], cross: [], cautions: [] },
  { id: 'cephalexin', th: 'เซฟาเลกซิน', en: 'Cephalexin', cat: 'ยาปฏิชีวนะ', strength: '500 mg', form: 'แคปซูล', base: 85, groups: ['cephalosporin'], cross: ['penicillin'], cautions: ['โรคไต'] },
  { id: 'azithromycin', th: 'อะซิโทรไมซิน', en: 'Azithromycin', cat: 'ยาปฏิชีวนะ', strength: '250 mg', form: 'เม็ด', base: 140, groups: ['macrolide'], cross: [], cautions: ['โรคตับ', 'โรคหัวใจ'] },
  { id: 'cotrimoxazole', th: 'โคไตรม็อกซาโซล', en: 'Cotrimoxazole', cat: 'ยาปฏิชีวนะ', strength: '480 mg', form: 'เม็ด', base: 45, groups: ['sulfa'], cross: [], cautions: ['โรคไต', 'โรคตับ', 'ตั้งครรภ์'] },
  { id: 'cetirizine', th: 'เซทิริซีน', en: 'Cetirizine', cat: 'แก้แพ้ ลดน้ำมูก', strength: '10 mg', form: 'เม็ด', base: 30, groups: [], cross: [], cautions: ['โรคไต'] },
  { id: 'loratadine', th: 'ลอราทาดีน', en: 'Loratadine', cat: 'แก้แพ้ ลดน้ำมูก', strength: '10 mg', form: 'เม็ด', base: 35, groups: [], cross: [], cautions: ['โรคตับ'] },
  { id: 'chlorpheniramine', th: 'คลอร์เฟนิรามีน', en: 'Chlorpheniramine', cat: 'แก้แพ้ ลดน้ำมูก', strength: '4 mg', form: 'เม็ด', base: 10, groups: [], cross: [], cautions: ['ต้อหิน', 'โรคหอบหืด'] },
  { id: 'pseudoephedrine', th: 'ซูโดอีเฟดรีน', en: 'Pseudoephedrine', cat: 'แก้คัดจมูก', strength: '60 mg', form: 'เม็ด', base: 40, groups: [], cross: [], cautions: ['ความดันสูง', 'โรคหัวใจ', 'ต้อหิน', 'ตั้งครรภ์'] },
  { id: 'dextromethorphan', th: 'เดกซ์โตรเมทอร์แฟน', en: 'Dextromethorphan', cat: 'แก้ไอ', strength: '15 mg', form: 'เม็ด', base: 35, groups: [], cross: [], cautions: ['โรคหอบหืด'] },
  { id: 'bromhexine', th: 'โบรมเฮกซีน', en: 'Bromhexine', cat: 'ละลายเสมหะ', strength: '8 mg', form: 'เม็ด', base: 30, groups: [], cross: [], cautions: ['โรคกระเพาะ'] },
  { id: 'omeprazole', th: 'โอเมพราโซล', en: 'Omeprazole', cat: 'ลดกรด รักษากระเพาะ', strength: '20 mg', form: 'แคปซูล', base: 60, groups: [], cross: [], cautions: ['โรคตับ'] },
  { id: 'famotidine', th: 'ฟาโมทิดีน', en: 'Famotidine', cat: 'ลดกรด รักษากระเพาะ', strength: '20 mg', form: 'เม็ด', base: 40, groups: [], cross: [], cautions: ['โรคไต'] },
  { id: 'domperidone', th: 'ดอมเพอริโดน', en: 'Domperidone', cat: 'แก้คลื่นไส้ อาเจียน', strength: '10 mg', form: 'เม็ด', base: 45, groups: [], cross: [], cautions: ['โรคหัวใจ', 'โรคตับ'] },
  { id: 'loperamide', th: 'โลเพอราไมด์', en: 'Loperamide', cat: 'แก้ท้องเสีย', strength: '2 mg', form: 'แคปซูล', base: 25, groups: [], cross: [], cautions: ['โรคตับ', 'ตั้งครรภ์'] },
  { id: 'hyoscine', th: 'ไฮออสซีน', en: 'Hyoscine butylbromide', cat: 'แก้ปวดเกร็งท้อง', strength: '10 mg', form: 'เม็ด', base: 45, groups: [], cross: [], cautions: ['ต้อหิน', 'โรคหัวใจ'] },
  { id: 'salbutamol', th: 'ซัลบูทามอล', en: 'Salbutamol', cat: 'ขยายหลอดลม', strength: '2 mg', form: 'เม็ด', base: 20, groups: [], cross: [], cautions: ['โรคหัวใจ', 'ความดันสูง'] },
  { id: 'antacid', th: 'อะลูมิเนียม-แมกนีเซียม', en: 'Aluminium hydroxide / Magnesium hydroxide', cat: 'ยาลดกรดชนิดน้ำ', strength: '400/400 mg ต่อ 5 mL', form: 'น้ำ', base: 35, groups: [], cross: [], cautions: ['โรคไต'] },
];

// จำนวนแบรนด์ต่อตัวยา: 24 ตัวยา x 8 = 192 + เพิ่มอีก 8 ตัว = 200
const counts = INGREDIENTS.map(() => 8);
for (let i = 0; i < 8; i++) counts[i] += 1;

const PRE = ['Para', 'Cet', 'Ami', 'Zol', 'Vita', 'Neo', 'Bio', 'Medi', 'Lumi', 'Ori', 'Tera', 'Pro', 'Nova', 'Kali', 'Sana', 'Dura', 'Alpha', 'Flex', 'Gen', 'Max', 'Rexa', 'Siam', 'Thai', 'Pura', 'Velo', 'Evo', 'Zeta', 'Omni', 'Cura', 'Lyra'];
const SUF = ['xin', 'ron', 'cal', 'fen', 'zine', 'mol', 'dex', 'vel', 'tab', 'cure', 'gen', 'lix', 'rid', 'zol', 'pan', 'tra', 'nex', 'dol', 'mox', 'cef'];
const MAKERS = ['บ. สยามเภสัช', 'บ. ไทยฟาร์มา', 'บ. เมดิแคร์ แล็บ', 'บ. ยาไทยเจริญ', 'บ. โอเรียนทัลเมด', 'บ. กรีนฟาร์ม', 'บ. ศรีเภสัชภัณฑ์', 'บ. เอเชียเมดิคอล'];
const usedBrand = new Set();
function brandName() {
  for (;;) {
    const n = pick(PRE) + pick(SUF);
    const cap = n.charAt(0).toUpperCase() + n.slice(1);
    if (!usedBrand.has(cap)) { usedBrand.add(cap); return cap; }
  }
}

// วันหมดอายุ (นับจากวันนี้) กระจายให้มีทั้งใกล้หมด 3/6/9 เดือน และอีกนาน
function expDays() {
  const r = R();
  if (r < 0.03) return -Math.floor(between(1, 60));           // หมดอายุแล้ว (ต้องถูกตัดออก)
  if (r < 0.23) return Math.floor(between(8, 90));            // <= 3 เดือน
  if (r < 0.38) return Math.floor(between(91, 180));          // <= 6 เดือน
  if (r < 0.50) return Math.floor(between(181, 270));         // <= 9 เดือน
  return Math.floor(between(271, 900));
}

const products = [];
let n = 1;
INGREDIENTS.forEach((ing, i) => {
  for (let k = 0; k < counts[i]; k++) {
    const cost = Math.max(3, Math.round(ing.base * between(0.6, 1.8)));
    const marginPct = between(0.12, 0.55);
    const price = Math.max(cost + 1, Math.round(cost / (1 - marginPct)));
    const outOfStock = R() < 0.06;
    products.push({
      id: 'P' + String(n++).padStart(3, '0'),
      brand: brandName(),
      ingredientId: ing.id,
      strength: ing.strength,
      form: ing.form,
      maker: pick(MAKERS),
      cost, price,
      stock: outOfStock ? 0 : Math.floor(between(3, 150)),
      expDays: expDays(),
      returnable: R() > 0.4, // ~40% คืนผู้ผลิตไม่ได้
    });
  }
});

// สมาชิกจำลอง (ที่มีข้อมูลแพ้ยา/โรคประจำตัว)
const A = {
  pen: { type: 'group', key: 'penicillin', label: 'Penicillin group' },
  nsaid: { type: 'group', key: 'nsaid', label: 'NSAIDs' },
  sulfa: { type: 'group', key: 'sulfa', label: 'Sulfonamide (sulfa) group' },
  macro: { type: 'group', key: 'macrolide', label: 'Macrolide group' },
  ceph: { type: 'group', key: 'cephalosporin', label: 'Cephalosporin group' },
  para: { type: 'ingredient', key: 'paracetamol', label: 'Paracetamol' },
  cet: { type: 'ingredient', key: 'cetirizine', label: 'Cetirizine' },
  omep: { type: 'ingredient', key: 'omeprazole', label: 'Omeprazole' },
};
const MEMBERS = [
  ['สมชาย ใจดี', 54, [A.pen], ['ความดันสูง']],
  ['สุดา รักสุข', 41, [A.nsaid], ['โรคกระเพาะ']],
  ['วิชัย มั่นคง', 67, [A.sulfa], ['โรคไต', 'ความดันสูง']],
  ['นภา แสงทอง', 29, [], ['ตั้งครรภ์']],
  ['ประสิทธิ์ เก่งกล้า', 35, [A.pen, A.nsaid], []],
  ['มาลี ศรีสวัสดิ์', 72, [], ['โรคหัวใจ', 'ความดันสูง']],
  ['อนันต์ พงษ์ไทย', 48, [A.macro], ['โรคตับ']],
  ['ปราณี วงศ์งาม', 38, [A.ceph], ['โรคหอบหืด']],
  ['กิตติ ทองดี', 59, [A.para], []],
  ['จันทร์เพ็ญ สว่างจิต', 26, [A.cet], []],
  ['ธนากร เรืองรอง', 63, [A.nsaid, A.sulfa], ['โรคไต']],
  ['รัตนา บุญมา', 45, [], []],
  ['ศักดิ์ชัย อินทร์แก้ว', 52, [A.omep], ['ต้อหิน']],
  ['พิมพ์ใจ ชูเกียรติ', 31, [A.pen], ['โรคหอบหืด']],
  ['วรพล สุขสันต์', 70, [A.nsaid], ['โรคกระเพาะ', 'โรคไต', 'ความดันสูง']],
  ['อรทัย พึ่งบุญ', 34, [A.sulfa, A.macro], ['ตั้งครรภ์']],
].map((m, i) => ({ id: 'M' + String(i + 1).padStart(3, '0'), name: m[0], age: m[1], allergies: m[2], conditions: m[3], history: [] }));

// ประวัติจ่ายยาก่อนหน้า: เลือกเฉพาะยาที่ไม่ขัดกับการแพ้ของสมาชิกคนนั้น
const conflicts = (ing, m) => m.allergies.some(a =>
  (a.type === 'ingredient' && a.key === ing.id) ||
  (a.type === 'group' && (ing.groups.includes(a.key) || ing.cross.includes(a.key))));
MEMBERS.forEach(m => {
  const safe = products.filter(p => {
    const ing = INGREDIENTS.find(x => x.id === p.ingredientId);
    return !conflicts(ing, m) && !ing.cautions.some(c => m.conditions.includes(c));
  });
  const cnt = 2 + Math.floor(R() * 2);
  for (let k = 0; k < cnt; k++) {
    const p = pick(safe);
    m.history.push({ daysAgo: Math.floor(between(10, 400)), productId: p.id });
  }
  m.history.sort((a, b) => a.daysAgo - b.daysAgo);
});

const out = { ingredients: INGREDIENTS, products, members: MEMBERS };
fs.writeFileSync(__dirname + '/data.json', JSON.stringify(out));
console.log('products:', products.length, 'members:', MEMBERS.length, 'ingredients:', INGREDIENTS.length);
