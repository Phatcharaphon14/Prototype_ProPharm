import { useMemo } from 'react'
import { Search } from 'lucide-react'
import Combobox, { norm } from '../common/Combobox.jsx'

const KIND_LABEL = { type: 'ประเภทยา', group: 'กลุ่มยา', generic: 'ชื่อสามัญ', alias: 'ชื่อพ้อง', brand: 'แบรนด์' }

// แถบค้นหายา (สีชมพู) — F1 โฟกัสช่องนี้
export default function DrugSearchBar({ query, onQuery, suggestions }) {
  const options = useMemo(() => {
    const seen = new Set()
    return suggestions
      .map((x) => (typeof x === 'string' ? { name: x, kind: 'generic' } : x))
      .filter((x) => !seen.has(x.name.toLowerCase()) && seen.add(x.name.toLowerCase()))
      .map((x) => ({ key: x.name, label: x.name, hint: KIND_LABEL[x.kind], search: norm(x.name) }))
  }, [suggestions])

  return (
    <section className="pos-search" aria-label="ค้นหายา">
      <Combobox
        id="q"
        value={query}
        onChange={onQuery}
        options={options}
        icon={<Search size={18} />}
        onPick={(o) => onQuery(o.label)}
        onClear={() => onQuery('')}
        placeholder="ชื่อยา กลุ่มยา หรือสแกนรหัสสินค้า"
        emptyText="ไม่พบในรายการแนะนำ — ระบบยังค้นจากสต็อกทั้งหมดให้"
      />
      <kbd className="pos-key">F1</kbd>
    </section>
  )
}
