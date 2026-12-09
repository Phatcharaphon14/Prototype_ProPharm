NSAID = ["nsaid"]
NS_CAUT = ["โรคไต", "โรคกระเพาะ", "ความดันสูง", "โรคหอบหืด", "ตั้งครรภ์"]
PREG, KID, LIV, HRT, GLC, DM, HTN, ASTH, GI = (
    "ตั้งครรภ์", "โรคไต", "โรคตับ", "โรคหัวใจ", "ต้อหิน", "เบาหวาน", "ความดันสูง", "โรคหอบหืด", "โรคกระเพาะ",
)


def I(id, en, th, cat, strengths, tier=1, groups=(), cross=(), cautions=(), kind="tab"):
    return {"id": id, "en": en, "th": th, "cat": cat, "strengths": list(strengths), "tier": tier,
            "groups": list(groups), "cross": list(cross), "cautions": list(cautions), "kind": kind}


NSAIDS = "แก้ปวด ลดอักเสบ (NSAIDs)"
MUSCLE = "คลายกล้ามเนื้อ"
ABX = "ยาปฏิชีวนะ"
FUNGAL = "ยาต้านเชื้อรา"
WORM = "ยาถ่ายพยาธิ"
VIRAL = "ยาต้านไวรัส"
AHIST = "แก้แพ้ ลดน้ำมูก"
PPI = "ลดกรด รักษากระเพาะ"
EMESIS = "แก้คลื่นไส้ อาเจียน"
SPASM = "แก้ปวดเกร็งท้อง"
LAXAT = "ยาระบาย"
DIARR = "แก้ท้องเสีย"
BP = "ความดันโลหิตสูง"
DIUR = "ขับปัสสาวะ"
HEART = "ยาโรคหัวใจ"
LIPID = "ลดไขมันในเลือด"
BLOOD = "ต้านเกล็ดเลือด/ต้านการแข็งตัวของเลือด"
GOUT = "รักษาโรคเกาต์"
DIAB = "เบาหวาน"
STER = "สเตียรอยด์"
URO = "ยาระบบทางเดินปัสสาวะ"
VIT = "วิตามิน/เกลือแร่"
DEPR = "ยาต้านซึมเศร้า"
SEIZ = "ยากันชัก"

CATALOG = [
    # ---- NSAIDs / แก้ปวด ----
    I("ketoprofen", "Ketoprofen", "คีโตโพรเฟน", NSAIDS, ["50MG", "100MG", "200MG"], 1, NSAID, (), NS_CAUT),
    I("ketorolac", "Ketorolac", "คีโทโรแลค", NSAIDS, ["10MG"], 2, NSAID, (), [KID, GI, HRT, PREG, ASTH]),
    I("flurbiprofen", "Flurbiprofen", "ฟลูร์บิโพรเฟน", NSAIDS, ["100MG"], 2, NSAID, (), [KID, GI, PREG]),
    I("dexibuprofen", "Dexibuprofen", "เดกซิบูโพรเฟน", NSAIDS, ["200MG", "300MG"], 2, NSAID, (), NS_CAUT),
    I("etodolac", "Etodolac", "อีโทโดแลค", NSAIDS, ["200MG", "300MG", "400MG"], 2, NSAID, (), [KID, GI, HTN, PREG]),
    I("nabumetone", "Nabumetone", "นาบูมีโทน", NSAIDS, ["500MG", "750MG"], 2, NSAID, (), [KID, GI, PREG]),
    I("lornoxicam", "Lornoxicam", "ลอร์น็อกซิแคม", NSAIDS, ["4MG", "8MG"], 2, NSAID, (), [KID, GI, PREG, HRT]),
    # ---- คลายกล้ามเนื้อ ----
    I("orphenadrine", "Orphenadrine", "ออร์เฟนาดรีน", MUSCLE, ["100MG"], 1, (), (), [GLC, HRT]),
    I("methocarbamol", "Methocarbamol", "เมโทคาร์บามอล", MUSCLE, ["500MG"], 1, (), (), [KID]),
    I("chlorzoxazone", "Chlorzoxazone", "คลอร์โซซาโซน", MUSCLE, ["250MG"], 1, (), (), [LIV]),
    I("thiocolchicoside", "Thiocolchicoside", "ไทโอโคลชิโคไซด์", MUSCLE, ["4MG", "8MG"], 2, (), (), [PREG]),
    I("tizanidine", "Tizanidine", "ไทซานิดีน", MUSCLE, ["2MG", "4MG"], 2, (), (), [LIV, HTN]),
    # ---- ยาปฏิชีวนะ ----
    I("doxycycline", "Doxycycline", "ด็อกซีไซคลิน", ABX, ["100MG"], 1, ["tetracycline"], (), [PREG, LIV]),
    I("minocycline", "Minocycline", "ไมโนไซคลิน", ABX, ["50MG", "100MG"], 2, ["tetracycline"], (), [PREG, LIV]),
    I("cloxacillin", "Cloxacillin", "คล็อกซาซิลลิน", ABX, ["250MG", "500MG", "125MG/5ML"], 2, ["penicillin"], (), [LIV]),
    I("flucloxacillin", "Flucloxacillin", "ฟลูคล็อกซาซิลลิน", ABX, ["250MG", "500MG"], 2, ["penicillin"], (), [LIV]),
    I("amoxicillin_clavulanate", "Amoxicillin/Clavulanate", "อะม็อกซีซิลลิน/คลาวูลาเนต", ABX, ["625MG", "1000MG", "457MG/5ML"], 3, ["penicillin"], (), [LIV]),
    I("cefuroxime", "Cefuroxime", "เซฟูร็อกซิม", ABX, ["250MG", "500MG"], 3, ["cephalosporin"], ["penicillin"], [KID]),
    I("cefaclor", "Cefaclor", "เซฟาคลอร์", ABX, ["250MG", "500MG", "125MG/5ML"], 2, ["cephalosporin"], ["penicillin"], [KID]),
    I("cefdinir", "Cefdinir", "เซฟดินีร์", ABX, ["100MG", "300MG"], 3, ["cephalosporin"], ["penicillin"], [KID]),
    I("cefpodoxime", "Cefpodoxime", "เซฟโพโดซิม", ABX, ["100MG", "200MG"], 3, ["cephalosporin"], ["penicillin"], [KID]),
    I("cefadroxil", "Cefadroxil", "เซฟาดรอกซิล", ABX, ["500MG", "250MG/5ML"], 2, ["cephalosporin"], ["penicillin"], [KID]),
    I("ofloxacin", "Ofloxacin", "ออฟล็อกซาซิน", ABX, ["200MG", "400MG"], 2, ["quinolone"], (), [PREG, KID]),
    I("moxifloxacin", "Moxifloxacin", "มอกซิฟล็อกซาซิน", ABX, ["400MG"], 3, ["quinolone"], (), [PREG, HRT, LIV]),
    I("secnidazole", "Secnidazole", "เซกนิดาโซล", ABX, ["500MG", "1G"], 2, (), (), [LIV, PREG]),
    I("trimethoprim", "Trimethoprim", "ไตรเมโทพริม", ABX, ["100MG", "300MG"], 1, (), (), [KID, PREG]),
    I("fosfomycin", "Fosfomycin", "ฟอสโฟมัยซิน", ABX, ["3G"], 3, (), (), [KID], "sachet"),
    I("spiramycin", "Spiramycin", "สไปราไมซิน", ABX, ["3MIU"], 3, ["macrolide"], (), [LIV]),
    I("josamycin", "Josamycin", "โจซาไมซิน", ABX, ["500MG"], 3, ["macrolide"], (), [LIV]),
    # ---- ต้านเชื้อรา / พยาธิ / ไวรัส ----
    I("fluconazole", "Fluconazole", "ฟลูโคนาโซล", FUNGAL, ["50MG", "150MG", "200MG"], 2, (), (), [LIV, PREG, HRT]),
    I("ketoconazole", "Ketoconazole", "คีโตโคนาโซล", FUNGAL, ["200MG"], 2, (), (), [LIV, PREG]),
    I("terbinafine", "Terbinafine", "เทอร์บินาฟีน", FUNGAL, ["250MG"], 2, (), (), [LIV, PREG]),
    I("griseofulvin", "Griseofulvin", "กริซีโอฟูลวิน", FUNGAL, ["500MG"], 2, (), (), [LIV, PREG]),
    I("nystatin", "Nystatin", "นิสตาติน", FUNGAL, ["100000IU/ML"], 1, (), (), [], "liquid"),
    I("albendazole", "Albendazole", "อัลเบนดาโซล", WORM, ["400MG", "200MG/5ML"], 1, (), (), [PREG, LIV]),
    I("mebendazole", "Mebendazole", "เมเบนดาโซล", WORM, ["500MG", "100MG/5ML"], 1, (), (), [PREG]),
    I("ivermectin", "Ivermectin", "ไอเวอร์เมกติน", WORM, ["3MG", "6MG"], 2, (), (), [PREG]),
    I("praziquantel", "Praziquantel", "พราซิควอนเทล", WORM, ["600MG"], 3, (), (), [PREG]),
    I("pyrantel", "Pyrantel", "ไพแรนเทล", WORM, ["250MG", "50MG/ML"], 1, (), (), [PREG]),
    I("acyclovir", "Acyclovir", "อะไซโคลเวียร์", VIRAL, ["200MG", "400MG", "800MG"], 2, (), (), [KID]),
    I("valacyclovir", "Valacyclovir", "วาลาไซโคลเวียร์", VIRAL, ["500MG"], 3, (), (), [KID]),
    I("famciclovir", "Famciclovir", "แฟมไซโคลเวียร์", VIRAL, ["250MG"], 3, (), (), [KID]),
    I("oseltamivir", "Oseltamivir", "โอเซลทามิเวียร์", VIRAL, ["75MG", "30MG/5ML"], 3, (), (), [KID]),
    # ---- แก้แพ้ / หวัด / ไอ ----
    I("brompheniramine", "Brompheniramine", "โบรมเฟนิรามีน", AHIST, ["4MG", "2MG/5ML"], 1, (), (), [GLC, ASTH]),
    I("dexchlorpheniramine", "Dexchlorpheniramine", "เดกซ์คลอร์เฟนิรามีน", AHIST, ["2MG", "2MG/5ML"], 1, (), (), [GLC]),
    I("triprolidine", "Triprolidine", "ไตรโพรลิดีน", AHIST, ["2.5MG"], 1, (), (), [GLC]),
    I("promethazine", "Promethazine", "โพรเมทาซีน", AHIST, ["25MG", "5MG/5ML"], 1, (), (), [GLC, ASTH, PREG]),
    I("ketotifen", "Ketotifen", "คีโตติเฟน", AHIST, ["1MG", "1MG/5ML"], 2, (), (), [PREG]),
    I("bilastine", "Bilastine", "บิลาสทีน", AHIST, ["20MG"], 3, (), (), [KID]),
    I("rupatadine", "Rupatadine", "รูพาทาดีน", AHIST, ["10MG"], 3, (), (), [KID, HRT]),
    I("mequitazine", "Mequitazine", "เมควิทาซีน", AHIST, ["5MG"], 2, (), (), [GLC, HRT]),
    I("phenylephrine", "Phenylephrine", "ฟีนิลเอฟริน", "แก้คัดจมูก", ["10MG", "5MG/5ML"], 1, (), (), [HTN, HRT, GLC, DM, PREG]),
    I("butamirate", "Butamirate", "บิวตามิเรต", "แก้ไอ", ["50MG", "7.5MG/5ML"], 2),
    I("levodropropizine", "Levodropropizine", "เลโวโดรโพรพิซีน", "แก้ไอ", ["60MG", "30MG/5ML"], 2, (), (), [LIV, KID, PREG]),
    I("noscapine", "Noscapine", "โนสคาพีน", "แก้ไอ", ["15MG", "25MG"], 2, (), (), [PREG]),
    I("erdosteine", "Erdosteine", "เออร์โดสทีน", "ละลายเสมหะ", ["300MG"], 3, (), (), [LIV, KID]),
    # ---- ระบบหายใจ ----
    I("aminophylline", "Aminophylline", "อะมิโนฟิลลีน", "ขยายหลอดลม", ["100MG"], 1, (), (), [HRT, LIV]),
    I("ipratropium", "Ipratropium", "ไอพราโทรเพียม", "ขยายหลอดลม", ["20MCG"], 3, (), (), [GLC], "inh"),
    I("formoterol", "Formoterol", "ฟอร์โมเทอรอล", "ขยายหลอดลม", ["12MCG"], 3, (), (), [HRT, HTN, DM], "inh"),
    I("salmeterol", "Salmeterol", "ซัลเมเทอรอล", "ขยายหลอดลม", ["25MCG"], 3, (), (), [HRT, HTN, DM], "inh"),
    I("procaterol", "Procaterol", "โพรคาเทอรอล", "ขยายหลอดลม", ["50MCG"], 2, (), (), [HRT, HTN]),
    I("fenoterol", "Fenoterol", "เฟโนเทอรอล", "ขยายหลอดลม", ["100MCG"], 2, (), (), [HRT], "inh"),
    I("budesonide", "Budesonide", "บูเดโซไนด์", "ยาสูดพ่นควบคุมหอบหืด", ["200MCG", "100MCG"], 3, (), (), [], "inh"),
    I("fluticasone", "Fluticasone", "ฟลูติคาโซน", "ยาสูดพ่นควบคุมหอบหืด", ["125MCG", "50MCG"], 3, (), (), [], "inh"),
    # ---- ระบบทางเดินอาหาร ----
    I("esomeprazole", "Esomeprazole", "เอโซเมพราโซล", PPI, ["20MG", "40MG"], 3, (), (), [LIV]),
    I("lansoprazole", "Lansoprazole", "แลนโซพราโซล", PPI, ["30MG"], 2, (), (), [LIV]),
    I("pantoprazole", "Pantoprazole", "แพนโทพราโซล", PPI, ["20MG", "40MG"], 2, (), (), [LIV]),
    I("rabeprazole", "Rabeprazole", "ราบีพราโซล", PPI, ["10MG", "20MG"], 3, (), (), [LIV]),
    I("sucralfate", "Sucralfate", "ซูครัลเฟต", PPI, ["1G"], 2, (), (), [KID]),
    I("misoprostol", "Misoprostol", "ไมโซโพรสทอล", PPI, ["200MCG"], 2, (), (), [PREG]),
    I("calcium_carbonate", "Calcium carbonate", "แคลเซียมคาร์บอเนต", "ยาลดกรดชนิดเม็ด", ["500MG", "1250MG"], 1, (), (), [KID]),
    I("sodium_bicarbonate", "Sodium bicarbonate", "โซเดียมไบคาร์บอเนต", "ยาลดกรดชนิดเม็ด", ["300MG", "500MG"], 1, (), (), [HTN, HRT, KID]),
    I("magnesium_hydroxide", "Magnesium hydroxide", "แมกนีเซียมไฮดรอกไซด์", "ยาลดกรดชนิดน้ำ", ["400MG/5ML"], 1, (), (), [KID], "liquid"),
    I("metoclopramide", "Metoclopramide", "เมโทโคลพราไมด์", EMESIS, ["10MG", "5MG/5ML"], 1, (), (), [KID]),
    I("ondansetron", "Ondansetron", "ออนแดนเซตรอน", EMESIS, ["4MG", "8MG"], 2, (), (), [HRT, LIV]),
    I("meclizine", "Meclizine", "เมคลิซีน", "แก้เมารถ คลื่นไส้", ["25MG"], 1, (), (), [GLC]),
    I("mebeverine", "Mebeverine", "เมเบเวอรีน", SPASM, ["135MG", "200MG"], 2),
    I("alverine", "Alverine", "แอลเวอรีน", SPASM, ["60MG", "120MG"], 2),
    I("dicyclomine", "Dicyclomine", "ไดไซโคลมีน", SPASM, ["10MG", "20MG"], 1, (), (), [GLC, HRT]),
    I("bisacodyl", "Bisacodyl", "บิซาโคดิล", LAXAT, ["5MG"], 1, (), (), [PREG]),
    I("sodium_picosulfate", "Sodium picosulfate", "โซเดียมพิโคซัลเฟต", LAXAT, ["5MG/5ML"], 2, (), (), [], "liquid"),
    I("psyllium", "Psyllium husk", "ไซเลียมฮัสค์", LAXAT, ["3.4G"], 2, (), (), [], "sachet"),
    I("macrogol", "Macrogol", "แมโครกอล", LAXAT, ["13.8G"], 3, (), (), [KID], "sachet"),
    I("diosmectite", "Diosmectite", "ไดออสเมกไทต์", DIARR, ["3G"], 2, (), (), [], "sachet"),
    I("racecadotril", "Racecadotril", "ราเซคาโดทริล", DIARR, ["100MG", "30MG"], 3, (), (), [PREG]),
    I("activated_charcoal", "Activated charcoal", "ถ่านกัมมันต์", DIARR, ["260MG"], 1),
    I("ors", "Oral rehydration salts", "ผงเกลือแร่ (ORS)", "เกลือแร่", ["4.1G"], 1, (), (), [KID, HTN], "sachet"),
    I("ursodeoxycholic", "Ursodeoxycholic acid", "กรดอร์โซดีออกซีโคลิก", "บำรุงตับ/ทางเดินน้ำดี", ["250MG"], 3),
    I("pancreatin", "Pancreatin", "แพนครีเอติน", "ช่วยย่อย", ["300MG"], 2),
    # ---- ความดัน / หัวใจ / ไขมัน ----
    I("atenolol", "Atenolol", "อะทีโนลอล", BP, ["50MG", "100MG"], 1, (), (), [ASTH, HRT]),
    I("bisoprolol", "Bisoprolol", "บิโซโพรลอล", BP, ["2.5MG", "5MG"], 2, (), (), [ASTH]),
    I("metoprolol", "Metoprolol", "เมโทโพรลอล", BP, ["50MG", "100MG"], 2, (), (), [ASTH]),
    I("propranolol", "Propranolol", "โพรพราโนลอล", BP, ["10MG", "40MG"], 1, (), (), [ASTH, DM, HRT]),
    I("carvedilol", "Carvedilol", "คาร์วีดิลอล", BP, ["6.25MG", "25MG"], 2, (), (), [ASTH, LIV]),
    I("nifedipine", "Nifedipine", "นิเฟดิพีน", BP, ["10MG", "20MG", "30MG"], 1),
    I("felodipine", "Felodipine", "เฟโลดิพีน", BP, ["5MG"], 2),
    I("diltiazem", "Diltiazem", "ดิลไทอาเซม", BP, ["30MG", "60MG"], 1, (), (), [HRT]),
    I("verapamil", "Verapamil", "เวอราปามิล", BP, ["40MG", "80MG"], 1, (), (), [HRT]),
    I("captopril", "Captopril", "แคปโทพริล", BP, ["25MG"], 1, (), (), [PREG, KID]),
    I("lisinopril", "Lisinopril", "ไลซิโนพริล", BP, ["5MG", "10MG"], 1, (), (), [PREG, KID]),
    I("perindopril", "Perindopril", "เพอรินโดพริล", BP, ["4MG", "8MG"], 3, (), (), [PREG, KID]),
    I("ramipril", "Ramipril", "รามิพริล", BP, ["5MG", "10MG"], 3, (), (), [PREG, KID]),
    I("valsartan", "Valsartan", "วาลซาร์แทน", BP, ["80MG", "160MG"], 3, (), (), [PREG, KID]),
    I("telmisartan", "Telmisartan", "เทลมิซาร์แทน", BP, ["40MG", "80MG"], 3, (), (), [PREG, KID]),
    I("irbesartan", "Irbesartan", "เออร์เบซาร์แทน", BP, ["150MG", "300MG"], 3, (), (), [PREG, KID]),
    I("candesartan", "Candesartan", "แคนเดซาร์แทน", BP, ["8MG", "16MG"], 3, (), (), [PREG, KID]),
    I("olmesartan", "Olmesartan", "โอลเมซาร์แทน", BP, ["20MG", "40MG"], 3, (), (), [PREG, KID]),
    I("furosemide", "Furosemide", "ฟูโรซีไมด์", DIUR, ["40MG", "20MG"], 1, (), ["sulfa"], [KID, DM]),
    I("indapamide", "Indapamide", "อินดาพาไมด์", DIUR, ["1.5MG", "2.5MG"], 2, (), ["sulfa"], [KID, DM]),
    I("spironolactone", "Spironolactone", "สไปโรโนแลคโทน", DIUR, ["25MG", "100MG"], 2, (), (), [KID]),
    I("isosorbide_dinitrate", "Isosorbide dinitrate", "ไอโซซอร์ไบด์ไดไนเตรต", HEART, ["10MG"], 1),
    I("nitroglycerin", "Nitroglycerin", "ไนโตรกลีเซอริน", HEART, ["0.4MG"], 2),
    I("digoxin", "Digoxin", "ไดจอกซิน", HEART, ["0.25MG"], 2, (), (), [KID, HRT]),
    I("amiodarone", "Amiodarone", "อะมิโอดาโรน", HEART, ["200MG"], 2, (), (), [LIV, HRT, PREG]),
    I("hydralazine", "Hydralazine", "ไฮดราลาซีน", BP, ["25MG"], 1, (), (), [HRT]),
    I("methyldopa", "Methyldopa", "เมทิลโดปา", BP, ["250MG"], 1, (), (), [LIV]),
    I("clonidine", "Clonidine", "โคลนิดีน", BP, ["0.15MG"], 1),
    I("doxazosin", "Doxazosin", "ด็อกซาโซซิน", BP, ["2MG", "4MG"], 2),
    I("rosuvastatin", "Rosuvastatin", "โรสุวาสแตติน", LIPID, ["5MG", "10MG", "20MG"], 3, (), (), [PREG, LIV, KID]),
    I("pravastatin", "Pravastatin", "พราวาสแตติน", LIPID, ["20MG", "40MG"], 2, (), (), [PREG, LIV]),
    I("fenofibrate", "Fenofibrate", "เฟโนไฟเบรต", LIPID, ["160MG", "200MG"], 2, (), (), [LIV, KID]),
    I("gemfibrozil", "Gemfibrozil", "เจมไฟโบรซิล", LIPID, ["300MG", "600MG"], 1, (), (), [LIV, KID]),
    I("ezetimibe", "Ezetimibe", "เอเซทิมาย", LIPID, ["10MG"], 3, (), (), [LIV]),
    I("rivaroxaban", "Rivaroxaban", "ริวารอกซาบัน", BLOOD, ["10MG", "15MG", "20MG"], 3, (), (), [KID, LIV, PREG]),
    I("apixaban", "Apixaban", "อะพิซาบัน", BLOOD, ["2.5MG", "5MG"], 3, (), (), [KID, LIV, PREG]),
    I("dabigatran", "Dabigatran", "ดาบิกาทราน", BLOOD, ["110MG", "150MG"], 3, (), (), [KID, GI]),
    I("allopurinol", "Allopurinol", "อัลโลพิวรินอล", GOUT, ["100MG", "300MG"], 1, (), (), [KID]),
    I("febuxostat", "Febuxostat", "เฟบูโซสเตต", GOUT, ["40MG", "80MG"], 3, (), (), [LIV, HRT]),
    # ---- เบาหวาน ----
    I("glibenclamide", "Glibenclamide", "ไกลเบนคลาไมด์", DIAB, ["5MG"], 1, (), ["sulfa"], [KID, LIV]),
    I("glipizide", "Glipizide", "ไกลพิไซด์", DIAB, ["5MG"], 1, (), ["sulfa"], [KID, LIV]),
    I("gliclazide", "Gliclazide", "ไกลคลาไซด์", DIAB, ["80MG", "30MG"], 2, (), ["sulfa"], [KID, LIV]),
    I("glimepiride", "Glimepiride", "ไกลเมพิไรด์", DIAB, ["1MG", "2MG", "3MG"], 2, (), ["sulfa"], [KID, LIV]),
    I("pioglitazone", "Pioglitazone", "ไพโอกลิทาโซน", DIAB, ["15MG", "30MG"], 2, (), (), [HRT, LIV, PREG]),
    I("sitagliptin", "Sitagliptin", "ซิตากลิปติน", DIAB, ["50MG", "100MG"], 3, (), (), [KID]),
    I("vildagliptin", "Vildagliptin", "วิลดากลิปติน", DIAB, ["50MG"], 3, (), (), [KID, LIV]),
    I("linagliptin", "Linagliptin", "ลินากลิปติน", DIAB, ["5MG"], 3),
    I("empagliflozin", "Empagliflozin", "เอมพากลิโฟลซิน", DIAB, ["10MG", "25MG"], 3, (), (), [KID]),
    I("dapagliflozin", "Dapagliflozin", "ดาพากลิโฟลซิน", DIAB, ["10MG"], 3, (), (), [KID]),
    I("acarbose", "Acarbose", "อะคาร์โบส", DIAB, ["50MG", "100MG"], 2),
    I("repaglinide", "Repaglinide", "รีพากลินายด์", DIAB, ["0.5MG", "1MG", "2MG"], 3, (), (), [LIV]),
    # ---- ฮอร์โมน / สเตียรอยด์ ----
    I("levothyroxine", "Levothyroxine", "เลโวไทรอกซิน", "ยาต่อมไทรอยด์", ["50MCG", "100MCG"], 2, (), (), [HRT]),
    I("methimazole", "Methimazole", "เมไทมาโซล", "ยาต่อมไทรอยด์", ["5MG"], 1, (), (), [LIV, PREG]),
    I("dexamethasone", "Dexamethasone", "เดกซาเมทาโซน", STER, ["0.5MG", "4MG"], 1, (), (), [GI, DM, HTN, PREG]),
    I("hydrocortisone", "Hydrocortisone", "ไฮโดรคอร์ติโซน", STER, ["10MG", "20MG"], 1, (), (), [GI, DM, HTN, PREG]),
    I("methylprednisolone", "Methylprednisolone", "เมทิลเพรดนิโซโลน", STER, ["4MG", "16MG"], 2, (), (), [GI, DM, HTN, PREG]),
    I("betamethasone", "Betamethasone", "เบตาเมทาโซน", STER, ["0.5MG"], 1, (), (), [GI, DM, HTN, PREG]),
    # ---- เวียนศีรษะ / ไมเกรน / ระบบปัสสาวะ ----
    I("flunarizine", "Flunarizine", "ฟลูนาริซีน", "แก้เวียนศีรษะ", ["5MG", "10MG"], 1, (), (), [PREG]),
    I("cinnarizine", "Cinnarizine", "ซินนาริซีน", "แก้เวียนศีรษะ", ["25MG", "75MG"], 1, (), (), [PREG]),
    I("sumatriptan", "Sumatriptan", "ซูมาทริปแทน", "ยาไมเกรน", ["50MG", "100MG"], 3, (), (), [HTN, HRT, PREG]),
    I("tamsulosin", "Tamsulosin", "แทมซูโลซิน", URO, ["0.4MG"], 2),
    I("finasteride", "Finasteride", "ไฟนาสเตอไรด์", URO, ["5MG", "1MG"], 2, (), (), [PREG, LIV]),
    I("sildenafil", "Sildenafil", "ซิลเดนาฟิล", URO, ["50MG", "100MG"], 3, (), (), [HRT, HTN]),
    I("tadalafil", "Tadalafil", "ทาดาลาฟิล", URO, ["5MG", "20MG"], 3, (), (), [HRT]),
    I("oxybutynin", "Oxybutynin", "ออกซีบิวตินิน", URO, ["5MG"], 1, (), (), [GLC]),
    I("solifenacin", "Solifenacin", "โซลิเฟนาซิน", URO, ["5MG", "10MG"], 3, (), (), [GLC]),
    I("phenazopyridine", "Phenazopyridine", "ฟีนาโซไพริดีน", URO, ["100MG", "200MG"], 2, (), (), [KID]),
    I("flavoxate", "Flavoxate", "ฟลาวอกเซต", URO, ["100MG", "200MG"], 2, (), (), [GLC]),
    # ---- จิตเวช / ระบบประสาท ----
    I("fluoxetine", "Fluoxetine", "ฟลูออกซีทีน", DEPR, ["20MG"], 1, (), (), [PREG, LIV]),
    I("escitalopram", "Escitalopram", "เอสซิทาโลพราม", DEPR, ["10MG", "20MG"], 3, (), (), [PREG, LIV, HRT]),
    I("paroxetine", "Paroxetine", "พาร็อกซีทีน", DEPR, ["20MG"], 2, (), (), [PREG, LIV]),
    I("citalopram", "Citalopram", "ซิทาโลพราม", DEPR, ["20MG"], 2, (), (), [PREG, HRT]),
    I("mirtazapine", "Mirtazapine", "เมอร์ทาซาพีน", DEPR, ["15MG", "30MG"], 2, (), (), [LIV, KID]),
    I("carbamazepine", "Carbamazepine", "คาร์บามาเซพีน", SEIZ, ["200MG", "100MG/5ML"], 1, (), (), [LIV, PREG]),
    I("valproate", "Sodium valproate", "โซเดียมวาลโพรเอต", SEIZ, ["200MG", "500MG"], 2, (), (), [LIV, PREG]),
    I("phenytoin", "Phenytoin", "ฟีนิโทอิน", SEIZ, ["100MG"], 1, (), (), [LIV, PREG]),
    # ---- วิตามิน / เกลือแร่ ----
    I("cyanocobalamin", "Cyanocobalamin (B12)", "ไซยาโนโคบาลามิน (B12)", VIT, ["500MCG", "1000MCG"], 1),
    I("thiamine", "Thiamine (B1)", "ไทอามีน (B1)", VIT, ["100MG"], 1),
    I("pyridoxine", "Pyridoxine (B6)", "ไพริดอกซีน (B6)", VIT, ["50MG"], 1),
    I("ascorbic_acid", "Ascorbic acid (Vitamin C)", "กรดแอสคอร์บิก (วิตามินซี)", VIT, ["500MG", "1000MG"], 1),
    I("cholecalciferol", "Cholecalciferol (Vitamin D3)", "โคเลแคลซิเฟอรอล (วิตามินดี3)", VIT, ["1000IU", "20000IU"], 2),
    I("ferrous_fumarate", "Ferrous fumarate", "เฟอรัสฟูมาเรต (ธาตุเหล็ก)", VIT, ["200MG"], 1, (), (), [GI]),
    I("ferrous_sulfate", "Ferrous sulfate", "เฟอรัสซัลเฟต (ธาตุเหล็ก)", VIT, ["325MG", "200MG"], 1, (), (), [GI]),
    I("zinc_sulfate", "Zinc sulfate", "ซิงค์ซัลเฟต", VIT, ["20MG", "220MG"], 1),
    I("magnesium_oxide", "Magnesium oxide", "แมกนีเซียมออกไซด์", VIT, ["400MG"], 1, (), (), [KID]),
    I("potassium_chloride", "Potassium chloride", "โพแทสเซียมคลอไรด์", VIT, ["600MG"], 1, (), (), [KID, HRT]),
    I("multivitamin", "Multivitamin", "วิตามินรวม", VIT, ["-"], 2),
    I("vitamin_b_complex", "Vitamin B complex", "วิตามินบีรวม", VIT, ["-"], 1),
    I("calcium_vitamin_d", "Calcium + Vitamin D", "แคลเซียม + วิตามินดี", VIT, ["600MG"], 2, (), (), [KID]),

    # ---- เพิ่มตามตารางประเภทยาของลูกค้า (ยาพ่วง) ----
    I("sulindac", "Sulindac", "ซูลินแดก", NSAIDS, ["100MG", "200MG"], 2, NSAID, (), [KID, GI, HTN, PREG]),
    I("loxoprofen", "Loxoprofen", "ล็อกโซโพรเฟน", NSAIDS, ["60MG"], 2, NSAID, (), [KID, GI, ASTH, PREG]),
    I("floctafenine", "Floctafenine", "ฟล็อกตาเฟนีน", NSAIDS, ["200MG"], 3, NSAID, (), [KID, GI, HRT, PREG]),
    I("tenoxicam", "Tenoxicam", "เทน็อกซิแคม", NSAIDS, ["20MG"], 2, NSAID, (), [KID, GI, HTN, PREG]),
    I("dexlansoprazole", "Dexlansoprazole", "เดกซ์แลนโซพราโซล", PPI, ["30MG", "60MG"], 3, (), (), [LIV]),
]
