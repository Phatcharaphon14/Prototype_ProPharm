"""ตารางกฎความปลอดภัยเพิ่มเติม — ร่างโดย AI จากความรู้ทั่วไปทางเภสัชวิทยา **ต้องให้เภสัชกรตรวจก่อนใช้งานจริง**
(ไม่ใช่ฐานข้อมูลปฏิกิริยาระหว่างยามาตรฐาน และไม่ครอบคลุมทุกคู่ยา)

ปฏิกิริยาระหว่างยา: (A, B, ระดับ, หมายเหตุ)
  A/B = ("ingredient", id) หรือ ("group", กลุ่มยา)   ระดับ major = ตัดออกจากรายการ / moderate = เตือน
ข้อจำกัดตามอายุ: (ขอบเขต, อายุต่ำสุด, อายุสูงสุด, ระดับ, หมายเหตุ)
  ใช้เมื่ออายุ < อายุต่ำสุด หรือ >= อายุสูงสุด   ระดับ block = ตัดออก / warn = เตือน
"""

I, G = "ingredient", "group"

INTERACTIONS = [
    # ---- warfarin (เลือดออกง่าย) ----
    ((I, "warfarin"), (G, "nsaid"), "major", "เพิ่มความเสี่ยงเลือดออก (warfarin + NSAIDs/aspirin)"),
    ((I, "warfarin"), (I, "metronidazole"), "major", "metronidazole เพิ่มฤทธิ์ warfarin มาก เสี่ยงเลือดออก"),
    ((I, "warfarin"), (I, "clarithromycin"), "major", "clarithromycin เพิ่มฤทธิ์ warfarin เสี่ยงเลือดออก"),
    ((I, "warfarin"), (I, "erythromycin"), "major", "erythromycin เพิ่มฤทธิ์ warfarin เสี่ยงเลือดออก"),
    ((I, "warfarin"), (I, "cotrimoxazole"), "major", "cotrimoxazole เพิ่มฤทธิ์ warfarin เสี่ยงเลือดออก"),
    ((I, "warfarin"), (I, "itraconazole"), "major", "itraconazole เพิ่มฤทธิ์ warfarin เสี่ยงเลือดออก"),
    ((I, "warfarin"), (G, "quinolone"), "moderate", "ยากลุ่ม quinolone อาจเพิ่มฤทธิ์ warfarin ควรติดตามค่า INR"),
    ((I, "warfarin"), (I, "paracetamol"), "moderate", "paracetamol ขนาดสูงต่อเนื่องอาจเพิ่มฤทธิ์ warfarin"),
    # ---- ต้านเกล็ดเลือด ----
    ((I, "clopidogrel"), (I, "omeprazole"), "moderate", "omeprazole ลดฤทธิ์ clopidogrel"),
    ((I, "clopidogrel"), (G, "nsaid"), "moderate", "เพิ่มความเสี่ยงเลือดออกในทางเดินอาหาร"),
    # ---- NSAIDs กับยาอื่น ----
    ((G, "nsaid"), (I, "enalapril"), "moderate", "NSAIDs ลดฤทธิ์ยาลดความดันและเสี่ยงไตเสื่อม"),
    ((G, "nsaid"), (I, "losartan"), "moderate", "NSAIDs ลดฤทธิ์ยาลดความดันและเสี่ยงไตเสื่อม"),
    ((G, "nsaid"), (I, "hctz"), "moderate", "NSAIDs + ยาขับปัสสาวะ เสี่ยงไตเสื่อม"),
    ((G, "nsaid"), (I, "prednisolone"), "moderate", "เพิ่มความเสี่ยงแผลและเลือดออกในกระเพาะ"),
    ((G, "nsaid"), (I, "sertraline"), "moderate", "เพิ่มความเสี่ยงเลือดออกในทางเดินอาหาร"),
    # ---- statin / ยาต้านเชื้อรา / macrolide ----
    ((I, "simvastatin"), (I, "clarithromycin"), "major", "เพิ่มระดับ simvastatin มาก เสี่ยงกล้ามเนื้อสลาย"),
    ((I, "simvastatin"), (I, "erythromycin"), "major", "เพิ่มระดับ simvastatin เสี่ยงกล้ามเนื้อสลาย"),
    ((I, "simvastatin"), (I, "itraconazole"), "major", "เพิ่มระดับ simvastatin มาก เสี่ยงกล้ามเนื้อสลาย"),
    ((I, "atorvastatin"), (I, "clarithromycin"), "moderate", "เพิ่มระดับ atorvastatin เสี่ยงปวดกล้ามเนื้อ"),
    ((I, "atorvastatin"), (I, "itraconazole"), "moderate", "เพิ่มระดับ atorvastatin เสี่ยงปวดกล้ามเนื้อ"),
    ((I, "colchicine"), (I, "clarithromycin"), "major", "เพิ่มพิษของ colchicine"),
    ((I, "colchicine"), (I, "erythromycin"), "moderate", "เพิ่มพิษของ colchicine"),
    # ---- theophylline ----
    ((I, "theophylline"), (I, "ciprofloxacin"), "major", "เพิ่มระดับ theophylline เสี่ยงชัก/หัวใจเต้นผิดจังหวะ"),
    ((I, "theophylline"), (I, "clarithromycin"), "major", "เพิ่มระดับ theophylline"),
    ((I, "theophylline"), (I, "erythromycin"), "major", "เพิ่มระดับ theophylline"),
    # ---- QT / หัวใจ ----
    ((I, "domperidone"), (I, "clarithromycin"), "major", "เสี่ยงหัวใจเต้นผิดจังหวะ (QT ยาว)"),
    ((I, "domperidone"), (I, "erythromycin"), "major", "เสี่ยงหัวใจเต้นผิดจังหวะ (QT ยาว)"),
    ((I, "domperidone"), (I, "itraconazole"), "major", "เสี่ยงหัวใจเต้นผิดจังหวะ (QT ยาว)"),
    # ---- ความดัน / ยาคัดจมูก ----
    ((I, "pseudoephedrine"), (I, "enalapril"), "moderate", "pseudoephedrine ทำให้ความดันสูงขึ้น ลดฤทธิ์ยาลดความดัน"),
    ((I, "pseudoephedrine"), (I, "losartan"), "moderate", "pseudoephedrine ทำให้ความดันสูงขึ้น ลดฤทธิ์ยาลดความดัน"),
    ((I, "pseudoephedrine"), (I, "amlodipine"), "moderate", "pseudoephedrine ทำให้ความดันสูงขึ้น ลดฤทธิ์ยาลดความดัน"),
    ((I, "pseudoephedrine"), (I, "hctz"), "moderate", "pseudoephedrine ทำให้ความดันสูงขึ้น ลดฤทธิ์ยาลดความดัน"),
    # ---- ยากล่อมประสาท / ง่วงซึม ----
    ((I, "amitriptyline"), (I, "sertraline"), "moderate", "เสี่ยง serotonin syndrome และระดับ amitriptyline สูงขึ้น"),
    ((I, "amitriptyline"), (I, "diphenhydramine"), "moderate", "ฤทธิ์ง่วงซึม/ปากแห้ง/ปัสสาวะลำบากรวมกัน"),
    ((I, "amitriptyline"), (I, "hydroxyzine"), "moderate", "ฤทธิ์ง่วงซึม/ปากแห้งรวมกัน"),
    ((I, "amitriptyline"), (I, "chlorpheniramine"), "moderate", "ฤทธิ์ง่วงซึม/ปากแห้งรวมกัน"),
    ((I, "amitriptyline"), (I, "cyproheptadine"), "moderate", "ฤทธิ์ง่วงซึม/ปากแห้งรวมกัน"),
    # ---- ยาลดกรดจับยา (ควรกินห่างกัน) ----
    ((G, "tetracycline"), (I, "antacid"), "moderate", "ยาลดกรดจับ tetracycline ลดการดูดซึม ควรกินห่างกัน 2-3 ชั่วโมง"),
    ((G, "quinolone"), (I, "antacid"), "moderate", "ยาลดกรดจับ quinolone ลดการดูดซึม ควรกินห่างกัน 2 ชั่วโมง"),
]

AGE_RULES = [
    ((I, "aspirin"), 16, None, "block", "เด็กอายุต่ำกว่า 16 ปี เสี่ยง Reye's syndrome"),
    ((G, "quinolone"), 18, None, "block", "ยากลุ่ม quinolone ไม่แนะนำในอายุต่ำกว่า 18 ปี"),
    ((I, "tetracycline"), 8, None, "block", "เด็กอายุต่ำกว่า 8 ปี ทำให้ฟันเหลือง/กระดูกผิดปกติ"),
    ((I, "etoricoxib"), 16, None, "block", "ไม่แนะนำในอายุต่ำกว่า 16 ปี"),
    ((I, "celecoxib"), 18, None, "block", "ไม่แนะนำในอายุต่ำกว่า 18 ปี"),
    ((I, "dextromethorphan"), 4, None, "block", "ไม่แนะนำในเด็กอายุต่ำกว่า 4 ปี"),
    ((I, "pseudoephedrine"), 4, None, "block", "ไม่แนะนำในเด็กอายุต่ำกว่า 4 ปี"),
    ((I, "loperamide"), 6, None, "block", "ห้ามใช้ในเด็กอายุต่ำกว่า 6 ปี"),
    ((I, "diphenhydramine"), 2, None, "block", "ห้ามใช้ในเด็กอายุต่ำกว่า 2 ปี"),
    ((G, "nsaid"), None, 65, "warn", "ผู้สูงอายุ ≥ 65 ปี เสี่ยงไต/กระเพาะ/ความดัน ใช้ขนาดต่ำสุดและระยะสั้น"),
    ((I, "diphenhydramine"), None, 65, "warn", "ผู้สูงอายุ ≥ 65 ปี ระวังสับสน ง่วงซึม ปัสสาวะลำบาก (anticholinergic)"),
    ((I, "hydroxyzine"), None, 65, "warn", "ผู้สูงอายุ ≥ 65 ปี ระวังสับสน ง่วงซึม ล้ม (anticholinergic)"),
    ((I, "chlorpheniramine"), None, 65, "warn", "ผู้สูงอายุ ≥ 65 ปี ระวังสับสน ง่วงซึม (anticholinergic)"),
    ((I, "cyproheptadine"), None, 65, "warn", "ผู้สูงอายุ ≥ 65 ปี ระวังสับสน ง่วงซึม (anticholinergic)"),
    ((I, "amitriptyline"), None, 65, "warn", "ผู้สูงอายุ ≥ 65 ปี ระวังสับสน หัวใจเต้นผิดจังหวะ (anticholinergic)"),
]
