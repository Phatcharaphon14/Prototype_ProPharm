from datetime import date, datetime

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Numeric, Text, func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Ingredient(Base):
    __tablename__ = "ingredients"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name_th: Mapped[str] = mapped_column(Text)
    name_en: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(Text)
    strength: Mapped[str] = mapped_column(Text)
    form: Mapped[str] = mapped_column(Text)
    class_id: Mapped[str | None] = mapped_column(ForeignKey("drug_classes.id"), nullable=True)  # ประเภทยา (ชั้นล่างสุดที่มี)
    usage: Mapped[str | None] = mapped_column(Text, nullable=True)  # วิธีใช้มาตรฐานผู้ใหญ่ (ร่าง รอเภสัชกรยืนยัน)

    groups: Mapped[list["IngredientGroup"]] = relationship(
        back_populates="ingredient", cascade="all, delete-orphan"
    )
    cautions: Mapped[list["IngredientCaution"]] = relationship(
        back_populates="ingredient", cascade="all, delete-orphan"
    )
    products: Mapped[list["Product"]] = relationship(back_populates="ingredient")


class IngredientGroup(Base):
    __tablename__ = "ingredient_groups"

    ingredient_id: Mapped[str] = mapped_column(ForeignKey("ingredients.id"), primary_key=True)
    group_key: Mapped[str] = mapped_column(Text, primary_key=True)
    is_cross: Mapped[bool] = mapped_column(Boolean, primary_key=True, default=False)

    ingredient: Mapped[Ingredient] = relationship(back_populates="groups")


class IngredientCaution(Base):
    __tablename__ = "ingredient_cautions"

    ingredient_id: Mapped[str] = mapped_column(ForeignKey("ingredients.id"), primary_key=True)
    condition: Mapped[str] = mapped_column(Text, primary_key=True)

    ingredient: Mapped[Ingredient] = relationship(back_populates="cautions")


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("cost >= 0", name="products_cost_check"),
        CheckConstraint("price > 0", name="products_price_check"),
        CheckConstraint("stock >= 0", name="products_stock_check"),
        Index("products_ingredient_idx", "ingredient_id"),
        Index("products_brand_idx", func.lower("brand")),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    brand: Mapped[str] = mapped_column(Text)
    ingredient_id: Mapped[str] = mapped_column(ForeignKey("ingredients.id"))
    strength: Mapped[str] = mapped_column(Text)
    form: Mapped[str] = mapped_column(Text)
    maker: Mapped[str] = mapped_column(Text)
    cost: Mapped[float] = mapped_column(Numeric(10, 2))
    price: Mapped[float] = mapped_column(Numeric(10, 2))
    stock: Mapped[int] = mapped_column(Integer)
    expiry_date: Mapped[date] = mapped_column(Date)
    returnable: Mapped[bool] = mapped_column(Boolean)
    name_full: Mapped[str | None] = mapped_column(Text, nullable=True)
    unit: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_mock: Mapped[bool] = mapped_column(Boolean, default=False)
    expiry_simulated: Mapped[bool] = mapped_column(Boolean, default=False)

    ingredient: Mapped[Ingredient] = relationship(back_populates="products")


class Member(Base):
    __tablename__ = "members"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    age: Mapped[int] = mapped_column(Integer)
    sex: Mapped[str | None] = mapped_column(Text, nullable=True)
    weight_kg: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True)
    height_cm: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True)
    phone: Mapped[str | None] = mapped_column(Text, nullable=True)

    current_meds: Mapped[list["MemberCurrentMed"]] = relationship(
        back_populates="member", cascade="all, delete-orphan"
    )
    allergies: Mapped[list["MemberAllergy"]] = relationship(
        back_populates="member", cascade="all, delete-orphan"
    )
    conditions: Mapped[list["MemberCondition"]] = relationship(
        back_populates="member", cascade="all, delete-orphan"
    )
    history: Mapped[list["DispenseHistory"]] = relationship(
        back_populates="member", cascade="all, delete-orphan"
    )


class MemberCurrentMed(Base):
    __tablename__ = "member_current_meds"

    member_id: Mapped[str] = mapped_column(ForeignKey("members.id"), primary_key=True)
    ingredient_id: Mapped[str] = mapped_column(ForeignKey("ingredients.id"), primary_key=True)

    member: Mapped[Member] = relationship(back_populates="current_meds")
    ingredient: Mapped[Ingredient] = relationship()


class MemberAllergy(Base):
    __tablename__ = "member_allergies"
    __table_args__ = (CheckConstraint("kind IN ('group', 'ingredient')", name="member_allergies_kind_check"),)

    member_id: Mapped[str] = mapped_column(ForeignKey("members.id"), primary_key=True)
    kind: Mapped[str] = mapped_column(Text, primary_key=True)
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    label: Mapped[str] = mapped_column(Text)

    member: Mapped[Member] = relationship(back_populates="allergies")


class MemberCondition(Base):
    __tablename__ = "member_conditions"

    member_id: Mapped[str] = mapped_column(ForeignKey("members.id"), primary_key=True)
    condition: Mapped[str] = mapped_column(Text, primary_key=True)

    member: Mapped[Member] = relationship(back_populates="conditions")


class DispenseHistory(Base):
    __tablename__ = "dispense_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    member_id: Mapped[str] = mapped_column(ForeignKey("members.id"))
    product_id: Mapped[str] = mapped_column(Text)  # รหัสสินค้า (products หรือ cw_products) ไม่มี FK เพราะมาได้สองแหล่ง
    dispensed_on: Mapped[date] = mapped_column(Date)
    quantity: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    # สำเนาข้อมูลสินค้า ณ วันที่จ่าย (สินค้า CW ถูกแทนที่ทุกครั้งที่ sync จึงอ้างอิงตารางสินค้าไม่ได้)
    ingredient_id: Mapped[str | None] = mapped_column(ForeignKey("ingredients.id"), nullable=True)
    brand: Mapped[str | None] = mapped_column(Text, nullable=True)
    strength: Mapped[str | None] = mapped_column(Text, nullable=True)

    member: Mapped[Member] = relationship(back_populates="history")
    ingredient: Mapped["Ingredient | None"] = relationship(foreign_keys=[ingredient_id])
    product: Mapped["Product | None"] = relationship(
        primaryjoin="DispenseHistory.product_id == Product.id", foreign_keys=[product_id], viewonly=True
    )


class DrugInteraction(Base):
    __tablename__ = "drug_interactions"
    __table_args__ = (CheckConstraint("severity IN ('major', 'moderate')", name="drug_interactions_severity_check"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    a_kind: Mapped[str] = mapped_column(Text)
    a_key: Mapped[str] = mapped_column(Text)
    b_kind: Mapped[str] = mapped_column(Text)
    b_key: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(Text)
    note: Mapped[str] = mapped_column(Text)


class AgeRule(Base):
    __tablename__ = "age_rules"
    __table_args__ = (CheckConstraint("level IN ('block', 'warn')", name="age_rules_level_check"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scope_kind: Mapped[str] = mapped_column(Text)
    scope_key: Mapped[str] = mapped_column(Text)
    min_age: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True)
    max_age: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True)
    level: Mapped[str] = mapped_column(Text)
    note: Mapped[str] = mapped_column(Text)


class DispenseLog(Base):
    __tablename__ = "dispense_logs"
    __table_args__ = (Index("dispense_logs_ts_idx", "ts"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    dispensed_by: Mapped[str | None] = mapped_column(Text, nullable=True)
    member_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    searched_ingredient_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    ingredient_id: Mapped[str] = mapped_column(Text)
    product_id: Mapped[str] = mapped_column(Text)
    brand: Mapped[str] = mapped_column(Text)
    mode: Mapped[str] = mapped_column(Text)
    expiry_window: Mapped[str] = mapped_column(Text)
    form_filter: Mapped[str] = mapped_column(Text)
    rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score: Mapped[float | None] = mapped_column(Numeric(6, 4), nullable=True)
    warnings: Mapped[str | None] = mapped_column(Text, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)


class DrugClass(Base):
    __tablename__ = "drug_classes"
    __table_args__ = (CheckConstraint("level IN ('group', 'type')", name="drug_classes_level_check"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name_en: Mapped[str] = mapped_column(Text)
    name_th: Mapped[str | None] = mapped_column(Text, nullable=True)
    level: Mapped[str] = mapped_column(Text)
    parent_id: Mapped[str | None] = mapped_column(ForeignKey("drug_classes.id"), nullable=True)
    sort: Mapped[int] = mapped_column(Integer, default=0)


class IngredientAlias(Base):
    __tablename__ = "ingredient_aliases"

    ingredient_id: Mapped[str] = mapped_column(ForeignKey("ingredients.id"), primary_key=True)
    alias: Mapped[str] = mapped_column(Text, primary_key=True)


class Symptom(Base):
    __tablename__ = "symptoms"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name_th: Mapped[str] = mapped_column(Text)
    sort: Mapped[int] = mapped_column(Integer, default=0)
    quick: Mapped[bool] = mapped_column(Boolean, default=False)


class SymptomIngredient(Base):
    __tablename__ = "symptom_ingredients"

    symptom_id: Mapped[str] = mapped_column(ForeignKey("symptoms.id"), primary_key=True)
    ingredient_id: Mapped[str] = mapped_column(ForeignKey("ingredients.id"), primary_key=True)


class AddonRule(Base):
    __tablename__ = "addon_rules"
    __table_args__ = (
        CheckConstraint("main_class_id <> addon_class_id", name="addon_rules_distinct_check"),
        Index("addon_rules_unique_idx", "main_class_id", "addon_class_id", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    main_class_id: Mapped[str] = mapped_column(ForeignKey("drug_classes.id"))
    addon_class_id: Mapped[str] = mapped_column(ForeignKey("drug_classes.id"))
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    priority: Mapped[int] = mapped_column(Integer, default=1)
    reason: Mapped[str] = mapped_column(Text)


class CwProduct(Base):
    """สินค้าจาก CW หลังแปลงให้อยู่ในรูปเดียวกับ Product (ชื่อคอลัมน์ตรงกัน เพื่อใช้ product_dict ร่วมกัน)
    แยกตารางจาก products เพื่อไม่ทับข้อมูลเดิม; ingredient_id ว่าง = ยังจับคู่ตัวยาไม่ได้"""
    __tablename__ = "cw_products"
    __table_args__ = (Index("cw_products_ingredient_idx", "ingredient_id"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True)  # รหัส Product_Code ของ CW เช่น P-11
    cw_id: Mapped[str] = mapped_column(Text)  # Id ภายในของ CW (ใช้ยิง unit/lot)
    brand: Mapped[str] = mapped_column(Text)
    name_full: Mapped[str | None] = mapped_column(Text, nullable=True)
    generic_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    ingredient_id: Mapped[str | None] = mapped_column(ForeignKey("ingredients.id"), nullable=True)
    strength: Mapped[str] = mapped_column(Text, default="-")
    form: Mapped[str] = mapped_column(Text, default="-")
    maker: Mapped[str] = mapped_column(Text, default="ไม่ระบุ")
    unit: Mapped[str | None] = mapped_column(Text, nullable=True)  # หน่วยฐาน
    cost: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)  # Cost_Avg ต่อหน่วยฐาน
    price: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)  # ราคาปลีก 1 ของหน่วยฐาน
    stock: Mapped[int] = mapped_column(Integer, default=0)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)  # lot ที่หมดอายุเร็วสุดที่ยังมีของ
    returnable: Mapped[bool] = mapped_column(Boolean, default=False)  # CW ไม่มีข้อมูล
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_mock: Mapped[bool] = mapped_column(Boolean, default=False)
    expiry_simulated: Mapped[bool] = mapped_column(Boolean, default=False)
    map_confidence: Mapped[str | None] = mapped_column(Text, nullable=True)  # ความมั่นใจการจับคู่ตัวยา (สูง/กลาง)
    skip_reason: Mapped[str | None] = mapped_column(Text, nullable=True)  # เหตุผลที่ไม่เข้าผลแนะนำ
    synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CwProductUnit(Base):
    __tablename__ = "cw_product_units"
    __table_args__ = (Index("cw_product_units_product_idx", "product_code"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True)  # Id หน่วยของ CW
    product_code: Mapped[str] = mapped_column(ForeignKey("cw_products.id", ondelete="CASCADE"))
    unit_name: Mapped[str] = mapped_column(Text)
    base_qty: Mapped[float] = mapped_column(Numeric(12, 4))
    price_rt1: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    is_default_rt: Mapped[bool] = mapped_column(Boolean, default=False)
    barcode: Mapped[str | None] = mapped_column(Text, nullable=True)


class CwProductLot(Base):
    __tablename__ = "cw_product_lots"
    __table_args__ = (Index("cw_product_lots_product_idx", "product_code"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True)  # Id lot ของ CW
    product_code: Mapped[str] = mapped_column(ForeignKey("cw_products.id", ondelete="CASCADE"))
    lot_no: Mapped[str | None] = mapped_column(Text, nullable=True)
    unit_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    qty_bal: Mapped[float] = mapped_column(Numeric(12, 4), default=0)
    exp_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class CwSyncRun(Base):
    __tablename__ = "cw_sync_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(Text, default="running")  # running | ok | error
    stats: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON สรุป
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


RLS_TABLES = [t.name for t in Base.metadata.sorted_tables]


# ---------- view: ตารางยาภาพรวม (อ่านอย่างเดียว) ----------
class ViewBase(DeclarativeBase):
    """แยก metadata ออกจากตารางจริง เพื่อไม่ให้ create_all สร้างเป็นตาราง"""


class DrugCatalog(ViewBase):
    """1 แถว = 1 สินค้า: ชื่อแบรนด์/ชื่อยา, จำนวนในคลัง, ประเภทยา, อาการที่รักษา, ราคาทุน, ราคาปลีก 1, หน่วยฐาน, วันหมดอายุ
    นิยามอยู่ใน connection.CATALOG_VIEW_SQL"""
    __tablename__ = "drug_catalog"

    product_id: Mapped[str] = mapped_column(Text, primary_key=True)
    brand: Mapped[str] = mapped_column(Text)
    generic_name: Mapped[str] = mapped_column(Text)
    stock: Mapped[int] = mapped_column(Integer)
    class_group: Mapped[str | None] = mapped_column(Text, nullable=True)
    class_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    symptoms: Mapped[str | None] = mapped_column(Text, nullable=True)
    cost: Mapped[float] = mapped_column(Numeric(10, 2))
    price: Mapped[float] = mapped_column(Numeric(10, 2))
    unit: Mapped[str | None] = mapped_column(Text, nullable=True)
    expiry_date: Mapped[date] = mapped_column(Date)
