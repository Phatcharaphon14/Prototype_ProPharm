import { useEffect, useState } from 'react'
import { ChevronRight } from 'lucide-react'

const pretty = (value) => JSON.stringify(value, null, 2)

export default function ApiInspector() {
  const [trace, setTrace] = useState(null)

  useEffect(() => {
    const update = (event) => setTrace(event.detail)
    window.addEventListener('propharm:api-trace', update)
    return () => window.removeEventListener('propharm:api-trace', update)
  }, [])

  return (
    <details className="card api-inspector">
      <summary>
        <span className="api-title"><ChevronRight size={18} className="api-chev" aria-hidden="true" /> Request / Response</span>
        {trace?.response && (
          <span className={`api-status ${trace.response.ok ? 'ok' : 'error'}`}>
            {trace.response.status || 'Network error'} · {trace.response.durationMs} ms
          </span>
        )}
      </summary>

      {!trace ? (
        <p className="meta api-empty">ข้อมูลจะแสดงเมื่อมีการเรียก API</p>
      ) : (
        <div className="api-grid">
          <section>
            <div className="api-heading">
              <b>Request</b>
              <code>{trace.request.method} {trace.request.url}</code>
            </div>
            <pre>{pretty({
              params: trace.request.params,
              body: trace.request.body,
            })}</pre>
          </section>
          <section>
            <div className="api-heading">
              <b>Response</b>
              {!trace.response && <span className="api-pending">กำลังรอ…</span>}
            </div>
            <pre>{trace.response ? pretty(trace.response.data) : 'Waiting for response...'}</pre>
          </section>
        </div>
      )}
    </details>
  )
}
