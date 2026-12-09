function publishApiTrace(detail) {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('propharm:api-trace', { detail }))
  }
}

// เรียก FastAPI (ผ่าน proxy ตอน dev หรือ same-origin ตอน build)
async function request(path, { method = 'GET', params = {}, body } = {}) {
  const qs = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => v && qs.set(k, v))
  const url = `/api/${path}${qs.size ? `?${qs}` : ''}`
  const id = `${Date.now()}-${Math.random().toString(36).slice(2)}`
  const startedAt = performance.now()
  const requestInfo = { id, method, url, params, body: body ?? null }
  publishApiTrace({ phase: 'request', request: requestInfo })

  let res
  try {
    res = await fetch(url, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    })
  } catch (error) {
    publishApiTrace({
      phase: 'response',
      request: requestInfo,
      response: { ok: false, status: 0, durationMs: Math.round(performance.now() - startedAt), data: { message: error.message } },
    })
    throw error
  }

  let data = null
  try {
    data = await res.json()
  } catch {
    data = null
  }
  publishApiTrace({
    phase: 'response',
    request: requestInfo,
    response: { ok: res.ok, status: res.status, durationMs: Math.round(performance.now() - startedAt), data },
  })

  if (!res.ok) {
    const detail = data?.detail
    const err = new Error(typeof detail === 'string' ? detail : detail?.message || `HTTP ${res.status}`)
    err.status = res.status
    err.detail = detail // เช่น { message, reasons } เมื่อไม่ผ่านด่านความปลอดภัย
    throw err
  }
  return data
}

export const fetchMembers = () => request('members')
export const fetchMember = (id) => request(`members/${encodeURIComponent(id)}`) // รวมประวัติจ่ายยา
export const fetchSuggest = () => request('suggest')
export const searchDrug = (q) => request('search', { params: { q } })
export const fetchRecommend = (params) => request('recommend', { params })
export const postDispense = (body) => request('dispense', { method: 'POST', body })
export const fetchDispenseLog = () => request('dispense')
export const checkBasket = (body) => request('basket/check', { method: 'POST', body }) // ตรวจตะกร้า (ไม่เขียนข้อมูล)
export const postDispenseBatch = (body) => request('dispense/batch', { method: 'POST', body }) // จ่ายหลายตัว all-or-nothing
export const fetchRecommendSearch = (params) => request('recommend/search', { params }) // ค้นด้วยชื่อยา จัดอันดับข้ามตัวยา
export const fetchCwStatus = () => request('cw/status') // สถานะ sync จาก CW
export const startCwSync = () => request('cw/sync', { method: 'POST' }) // เริ่ม sync (งานเบื้องหลัง)
export const fetchPairs = (params) => request('pairs', { params }) // ยาคู่ตามอาการของยาในตะกร้า
