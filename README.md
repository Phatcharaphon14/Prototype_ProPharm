# ProPharm — prototype ระบบแนะนำยาทดแทน

ใส่ชื่อสามัญหรือชื่อแบรนด์ → ได้ 10 แบรนด์ที่ตัวยาเดียวกัน เรียงตามกำไรและความใกล้หมดอายุ
โดยตัดยาที่สมาชิกแพ้หรือมีข้อห้ามออกก่อนให้คะแนนเสมอ (ยังไม่ตัดตามโรคประจำตัว เพราะยังไม่มีข้อมูลอ้างอิง) (ข้อมูลทั้งหมดเป็นข้อมูลจำลอง)

```
backend/    FastAPI + PostgreSQL (Supabase)
  app/        main.py (API), recommendation.py (ตัดยา/ให้คะแนน — ฟังก์ชันล้วน),
              models.py (ORM SQLAlchemy = โครงสร้างตาราง), connection.py (engine/pool/session),
              repository.py (คำสั่งอ่านข้อมูลผ่าน ORM), service.py, pairs.py, cw_*.py (เชื่อม CW)
  database/   seed/ (สคริปต์โหลดข้อมูล), mapping/ (ตารางอ้างอิง: ตัวยา กฎ อาการ),
              mock/ (สร้างสินค้าจำลอง + CSV), import_csv.py, history.py, gen-data.js, data.json
  tests/      pytest
frontend/   Vite + React
  src/pages/              หน้าจอ (SearchPage, LogPage)
  src/components/pos/     ส่วนประกอบหน้าขาย (CustomerBar, DrugSearchBar, BillTable, RecommendationPanel/Card, PairSuggestions)
  src/components/common/  Combobox, ApiInspector     src/components/ui/  ปุ่ม/ฟอร์มพื้นฐาน
  src/lib/                api.js, modes.js (โหมดจัดอันดับ), format.js     src/styles/index.css
```

## ตั้งค่าครั้งแรก
```bash
cd backend
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
cp .env.example .env          # ใส่ DATABASE_URL (Supabase Session pooler)
node database/gen-data.js     # (ถ้าต้องการสร้างข้อมูลจำลองใหม่)
PYTHONUTF8=1 .venv/Scripts/python -m database.seed.seed   # สร้างตารางจากโมเดล ORM + โหลดข้อมูลจำลอง
cd ../frontend && npm install
```

## นำเข้าข้อมูลสินค้าจริง (CSV)
```bash
cd backend && .venv/Scripts/python -X utf8 -m database.import_csv "path/to/ProPharm_product.csv"
```
ใช้ “ราคาปลีก 1” เท่านั้น; ตัวยาสำคัญจับคู่จากชื่อสินค้า; วันหมดอายุ/เงื่อนไขคืนยาไม่มีในไฟล์ จึงสุ่มจำลอง
(ติดธง `expiry_simulated`) — รายละเอียดกติกาอยู่ในหัวไฟล์ `backend/database/import_csv.py`

## เพิ่มข้อมูลจำลอง (ยา + สมาชิก)
```bash
cd backend && .venv/Scripts/python -X utf8 -m database.seed.mock_data --members 300
```
เพิ่มยาจำลอง `MOCK-xxxx` ให้ทุกตัวยามีหลายแบรนด์ (ติดป้าย MOCK ในหน้าจอ), สมาชิกจำลองถึง 300 คน พร้อมแพ้ยา/โรคประจำตัว/ประวัติจ่ายยา
รันซ้ำได้ (สร้างของจำลองใหม่ ไม่แตะสินค้าจริง); ถ้ารัน `import_csv` ใหม่ ให้รันคำสั่งนี้ตามหลังอีกครั้ง

## รัน (dev)
```bash
cd backend  && .venv/Scripts/python -m uvicorn app.main:app --port 8000   # API
cd frontend && npm run dev                                                # http://localhost:5173
```
หรือ `npm run build` ใน `frontend/` แล้วเปิด `http://localhost:8000` (backend เสิร์ฟ `frontend/dist` ให้)

## ทดสอบ
```bash
cd backend && PYTHONUTF8=1 .venv/Scripts/python -m pytest
```

## ลำดับเตรียมข้อมูล (ครั้งแรก)
```bash
cd backend
.venv/Scripts/python -X utf8 -m database.seed.seed          # ตาราง + สมาชิก/ตัวยาจำลองชุดแรก (ลบของเดิมทั้งหมด)
.venv/Scripts/python -X utf8 -m database.import_csv "path/to/ProPharm_product.csv"   # สินค้าจริง (ความมั่นใจสูง)
.venv/Scripts/python -X utf8 -m database.seed.seed_rules    # ปฏิกิริยาระหว่างยา + ข้อจำกัดตามอายุ (ร่าง ต้องให้เภสัชกรตรวจ)
.venv/Scripts/python -X utf8 -m database.seed.mock_data     # ยา/สมาชิกจำลองจำนวนมาก (เพศ น้ำหนัก ส่วนสูง ยาที่ใช้อยู่ ประวัติ)
```

## สิ่งที่ระบบตรวจและแสดง
- **ตัดออกทั้งตัวยา (ไม่ขึ้นกับโหมด):** แพ้ยา/แพ้ข้ามกลุ่ม, ปฏิกิริยาระหว่างยาระดับรุนแรงกับยาที่ใช้อยู่, ข้อห้ามตามอายุ
- **เตือนแต่ไม่ตัด:** ปฏิกิริยาระดับปานกลาง, ข้อควรระวังผู้สูงอายุ, ขนาดยาอ้างอิงตามน้ำหนัก (พาราเซตามอล/ไอบูโพรเฟนในเด็ก)
- **ราคาต่อหน่วย:** แปลงเป็นบาทต่อเม็ด/ต่อ mL และเทียบเฉพาะภายในชนิดยาเดียวกัน (ยาเม็ด/ยาน้ำ)
- **ตัวเลือกทดแทน:** ถ้าตัวยาที่ค้นถูกตัด จะเสนอตัวยาอื่นในกลุ่มการรักษาเดียวกันที่ปลอดภัยกับผู้ป่วย
- **เลือกจ่ายยา:** บันทึกลงตาราง `dispense_logs` (เซิร์ฟเวอร์ตรวจความปลอดภัยซ้ำ) ดูได้ที่แท็บ “ประวัติการเลือกจ่าย”
- ไม่มีระบบล็อกอิน (ต้นแบบ) ใช้ช่อง “ชื่อผู้จ่ายยา” แบบกรอกเอง ไม่บังคับ

## เพิ่มตัวยาใหม่ (แคตตาล็อก ~180 ตัว) + แบรนด์จำลอง
```bash
cd backend
.venv/Scripts/python -X utf8 -m database.seed.seed_ingredients   # เพิ่มตัวยาจาก database/mapping/catalog_more.py (ไม่แก้ทับของเดิม)
.venv/Scripts/python -X utf8 -m database.seed.mock_data          # สร้างแบรนด์จำลองให้ทุกตัวยา + สมาชิก + ประวัติ
```
กลุ่มแพ้ยา/โรคที่ต้องระวังของตัวยาใหม่เป็นร่างโดย AI ต้องให้เภสัชกรตรวจ

## สินค้าจำลองรูปแบบเดียวกับไฟล์จริง (อัปเดต)
สินค้าจำลองสร้างเป็นไฟล์ CSV **คอลัมน์และวิธีพิมพ์เหมือน `ProPharm_product.csv`** แล้วนำเข้าผ่าน `import_csv` ตัวเดียวกับไฟล์จริง
(แยกจากสินค้าจริงด้วยคอลัมน์ `products.is_mock`; รหัสสินค้าจำลอง `P-20001` ขึ้นไป)
```bash
cd backend
.venv/Scripts/python -X utf8 -m database.mock.mock_products           # สร้างไฟล์ใน database/mock/ + นำเข้า (สินค้าจริงไม่ถูกแตะ)
.venv/Scripts/python -X utf8 -m database.mock.mock_products --no-import   # สร้างไฟล์อย่างเดียว
.venv/Scripts/python -X utf8 -m database.seed.mock_data               # สมาชิกจำลอง + ประวัติจ่ายยา (เพิ่ม --products เพื่อสร้างสินค้าใหม่ด้วย)
```
ไฟล์ที่ได้: `ProPharm_product_mock.csv` (สินค้า), `ingredient_map_mock.csv` (จับคู่ตัวยา), `ProPharm_AI_Data_mock - Sheet12.csv` (รายการขายรูปแบบ Sheet12)

## ตารางสินค้า
`products` คือตารางที่ระบบแนะนำยาใช้ (แปลงจาก CSV: ตัดชื่อเป็นอังกฤษ, ราคาปลีก 1, ตัวยา, วันหมดอายุจำลอง) ไม่เก็บสำเนาแถวดิบของ CSV ใน Supabase แล้ว


## ลำดับชั้นยา ยาพ่วง และตะกร้า
- โหลดข้อมูล: `python -X utf8 -m database.seed.seed_classes` (หลัง seed_ingredients) — กลุ่ม/ประเภทยา ชื่อพ้อง และกฎยาพ่วง (ร่างจาก AI รอเภสัชกรยืนยัน) อยู่ที่ `backend/database/mapping/drug_classes.py`
- ยาพ่วงอิงระดับ "ประเภท" เท่านั้น (ไม่พ่วงทั้งกลุ่ม) และต้องผ่านด่านความปลอดภัยเหมือนยาหลัก
- API: `GET /api/recommend?...&basket=id1,id2`, `POST /api/basket/check`, `POST /api/dispense/batch` (all-or-nothing)
- ยังไม่ทำ: ปุ่ม "ซื้อฝาก" (รอลูกค้ายืนยันขอบเขต), ยาที่ขายคู่กัน (ต้องมีข้อมูลระดับบิล)

## หน้าแนะนำยา (ค้นด้วยอาการ)
- โหลดข้อมูล: `python -X utf8 -m database.seed.seed_symptoms` — อาการ 16 รายการ, ความสัมพันธ์อาการ-ตัวยา, วิธีใช้ผู้ใหญ่ และเบอร์โทรจำลองของผู้ป่วย (ข้อมูลอยู่ที่ `backend/database/mapping/symptoms.py`, **ร่างโดย AI รอเภสัชกรตรวจสอบ**)
- API: `GET /api/symptoms`, `GET /api/recommend/search?symptoms=a,b&q=&member_id=&mode=&basket=`
- จัดอันดับสินค้าข้ามตัวยา คะแนนเต็ม 100 แยกส่วน กำไร/ใกล้หมดอายุ/ราคา (ปุ่ม "ทำไมได้คะแนนนี้"); ด่านความปลอดภัยตัดตัวยาก่อนให้คะแนนทุกกลยุทธ์
- หน้าจอแสดง 3 กลยุทธ์: Max Profit (`profit`), Low Cost (`lowcost`), Clearance (`clearance`) — โหมด `maxprofit` ยังอยู่ใน backend แต่ไม่แสดงในหน้านี้
- Aspirin ไม่อยู่ในรายการแก้ปวด/ลดไข้ เพราะสินค้าจริงเป็นขนาด 81 มก. (ยาต้านเกล็ดเลือด)

## จัดประเภทยา (drug_classes) และ view ตารางยาภาพรวม

- `drug_classes` มี 2 ระดับ: **กลุ่มการรักษา** 13 กลุ่ม -> **ประเภทยา** (ทุกตัวยา 270 ตัวอยู่ใน 1 ประเภท) ข้อมูลอยู่ที่ `backend/database/mapping/drug_classes.py` โหลดด้วย `python -X utf8 -m database.seed.seed_classes` (หยุดและแจ้งชื่อถ้ามีตัวยาที่ยังไม่ได้จัดประเภท)
- ประเภทของลูกค้า (NSAIDs, COX-2, PPIs, Muscle Relaxant, Antihistamines รุ่น 1/2, Mucolytics) คงตามตารางลูกค้าเป๊ะ ตัวยานอกตารางแยกไว้ที่ประเภท `*_other` (ยังไม่มีกฎยาพ่วง รอตัดสินว่าจะรวมหรือไม่)
- ตัวยาทดแทนเมื่อถูกตัดความปลอดภัย: เลือกจากกลุ่มการรักษาเดียวกัน (ประเภทเดียวกันก่อน)
- view `drug_catalog` (ORM: `DrugCatalog`) 1 แถว = 1 สินค้า: ชื่อแบรนด์, ชื่อยา, จำนวนในคลัง, กลุ่ม/ประเภทยา, อาการที่รักษา, ราคาทุน, ราคาปลีก 1, หน่วยฐาน, วันหมดอายุ — สร้างใน `create_schema()`
