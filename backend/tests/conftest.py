import os

# เทสต์ไม่ยิง CW จริง: ปิดการเช็คสต็อกสดตอนจ่ายยา (ตัวทดสอบเฉพาะเปิดเองด้วย monkeypatch)
os.environ["CW_LIVE_CHECK"] = "0"
os.environ["CW_SYNC_ON_START"] = "0"
