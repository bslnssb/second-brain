import { useEffect, useState } from 'react'
import { t } from '../lib/i18n'

type SemInfo = {
  ok?: boolean
  available?: boolean
  enabled?: boolean
  status?: string
  phase?: string
  done?: number
  total?: number
  files?: number
  chunks?: number
  error?: string
}

/** 第 489 项：本地语义检索从「AI 接入」挪到「文件搜索 → 搜索设置」。
 *  它不只服务 AI：主窗口、快搜窗和 AI 的 SearchLocalFiles 都会用，
 *  放在 AI 接入里会让人误以为是 AI 专属能力。 */
export function SemanticSettings() {
  const [sem, setSem] = useState<SemInfo | null>(null)
  const [msg, setMsg] = useState('')

  const load = () => {
    fetch('/api/semantic/status')
      .then((r) => r.json())
      .then((d) => {
        if (d && !d.err) setSem(d)
      })
      .catch(() => {})
  }

  const toggle = async () => {
    const want = !(sem?.enabled ?? true)
    setMsg('')
    try {
      const r = await fetch('/api/semantic', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
        body: JSON.stringify({ on: want }),
      })
      const d = await r.json()
      if (!d?.ok) {
        setMsg(t('ai_sem_fail').replace('{e}', String(d?.err || `HTTP ${r.status}`)))
        return
      }
      setSem(d.semantic || { enabled: want })
    } catch (e) {
      setMsg(t('ai_sem_fail').replace('{e}', String(e).slice(0, 120)))
    }
  }

  useEffect(() => {
    load()
    const timer = window.setInterval(load, 5000)
    return () => window.clearInterval(timer)
  }, [])

  const statusText = () => {
    if (!sem) return ''
    if (sem.status === 'building') {
      return t('ai_sem_building')
        .replace('{done}', String(sem.done || 0))
        .replace('{total}', String(sem.total || 0))
    }
    if (sem.status === 'ready') {
      return t('ai_sem_ready')
        .replace('{files}', String(sem.files || 0))
        .replace('{chunks}', String(sem.chunks || 0))
    }
    if (sem.status === 'error') {
      return t('ai_sem_error').replace('{e}', String(sem.error || '').slice(0, 120))
    }
    if (sem.available === false || sem.status === 'unavailable') return t('ai_sem_unavailable')
    return t('ai_sem_idle')
  }

  return (
    <div data-semantic className="rounded-lg border border-line/70 bg-card/50 p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="text-[14px] font-semibold">{t('ai_sem_title')}</div>
          <div className="mt-1 max-w-[720px] text-[12px] leading-5 text-sub">{t('ai_sem_note')}</div>
          <div className="mt-1 text-[11.5px] text-sub">{statusText()}</div>
          {msg ? <div className="mt-1 text-[11.5px] text-amber-600">{msg}</div> : null}
        </div>
        <button
          onClick={() => void toggle()}
          className={`shrink-0 rounded-md border px-3 py-1.5 text-[12.5px] ${
            sem?.enabled
              ? 'border-emerald-500 text-emerald-600'
              : 'border-line text-sub hover:border-accent hover:text-accent'
          }`}
        >
          {sem?.enabled ? t('ai_sem_on') : t('ai_sem_off')}
        </button>
      </div>
    </div>
  )
}
