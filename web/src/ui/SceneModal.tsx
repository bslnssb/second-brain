import { useEffect, useRef, useState } from 'react'
import { t } from '../lib/i18n'
import { sceneBrief, type SceneBrief } from '../api'

/**
 * 第 452 项：使用场景（方案 A —— 证据包 + 提示词）。
 *
 * 对标 Gety 的「做 PPT / 写邮件」，但 Memex 不内置大模型：
 * 这里只负责「检索 → 证据包 → 拼好提示词」，生成仍交给用户已连接的 AI 客户端。
 * 这样零模型成本、文件不出本机，代价是多一步粘贴。
 */

type SceneId = 'ppt' | 'email'

const SCENES: { id: SceneId; label: string; example: string }[] = [
  { id: 'ppt', label: 'sce_ppt', example: 'sce_eg_ppt' },
  { id: 'email', label: 'sce_email', example: 'sce_eg_email' },
]

async function copy(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text)
    return true
  } catch {
    try {
      const ta = document.createElement('textarea')
      ta.value = text
      ta.style.position = 'fixed'
      ta.style.opacity = '0'
      document.body.appendChild(ta)
      ta.select()
      const ok = document.execCommand('copy')
      document.body.removeChild(ta)
      return ok
    } catch {
      return false
    }
  }
}

function openPath(p: string) {
  const api = (window as unknown as { pywebview?: { api?: { open_path?: (p: string) => Promise<boolean> } } })
    .pywebview?.api
  try {
    void api?.open_path?.(p)
  } catch {
    /* 非桌面环境没有原生桥，忽略 */
  }
}

export function SceneModal({
  isOpen,
  onClose,
  onToast,
}: {
  isOpen: boolean
  onClose: () => void
  onToast: (msg: string) => void
}) {
  const [scene, setScene] = useState<SceneId>('ppt')
  const [topic, setTopic] = useState('')
  const [busy, setBusy] = useState(false)
  const [res, setRes] = useState<SceneBrief | null>(null)
  const [err, setErr] = useState('')
  const [showPrompt, setShowPrompt] = useState(false)
  const areaRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    if (!isOpen) return
    setErr('')
    setTimeout(() => areaRef.current?.focus(), 80)
  }, [isOpen])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && isOpen) onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [isOpen, onClose])

  if (!isOpen) return null

  const run = async () => {
    const q = topic.trim()
    if (!q || busy) return
    setBusy(true)
    setErr('')
    setRes(null)
    try {
      const r = await sceneBrief(q, scene, 12)
      if (!r || !r.ok) {
        setErr((r && (r as unknown as { message?: string }).message) || t('sce_fail'))
      } else {
        setRes(r)
        setShowPrompt(false)
      }
    } catch {
      setErr(t('sce_fail'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4 backdrop-blur-[2px]"
      onClick={onClose}
    >
      <div
        className="flex max-h-[86vh] w-full max-w-[760px] flex-col overflow-hidden rounded-xl border border-line bg-card text-ink shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-line bg-bg/40 px-4 py-3">
          <div className="flex items-center gap-2">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="text-accent" aria-hidden="true">
              <path d="M12 3l1.8 4.7L18.5 9.5 13.8 11.3 12 16l-1.8-4.7L5.5 9.5l4.7-1.8L12 3z" />
              <path d="M19 15l.9 2.1L22 18l-2.1.9L19 21l-.9-2.1L16 18l2.1-.9L19 15z" />
            </svg>
            <span className="text-[15px] font-semibold">{t('sce_title')}</span>
          </div>
          <button className="rounded px-2 py-1 text-sub hover:bg-line/40 hover:text-ink" onClick={onClose}>
            ✕
          </button>
        </div>

        <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto px-4 py-4">
          <div className="flex items-center gap-2">
            {SCENES.map((s) => (
              <button
                key={s.id}
                className={`rounded-full px-3.5 py-1.5 text-[13px] transition-colors ${
                  scene === s.id ? 'bg-accent text-white' : 'bg-line/40 text-ink hover:bg-line/70'
                }`}
                onClick={() => setScene(s.id)}
                data-act={`scene-${s.id}`}
              >
                {t(s.label)}
              </button>
            ))}
            <span className="ml-1 text-[12px] text-sub">{t('sce_note')}</span>
          </div>

          <textarea
            ref={areaRef}
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
                e.preventDefault()
                void run()
              }
            }}
            placeholder={t(SCENES.find((s) => s.id === scene)?.example || 'sce_eg_ppt')}
            className="h-[86px] w-full resize-none rounded-lg border border-line bg-bg/60 px-3 py-2 text-[13.5px] leading-6 outline-none focus:border-accent"
            data-act="scene-topic"
          />

          <div className="flex items-center gap-2">
            <button
              onClick={() => void run()}
              disabled={busy || !topic.trim()}
              className="rounded-lg bg-accent px-4 py-1.5 text-[13px] font-medium text-white disabled:opacity-50"
              data-act="scene-run"
            >
              {busy ? t('sce_running') : t('sce_run')}
            </button>
            {res && <span className="text-[12.5px] text-sub">{t('sce_found').replace('{n}', String(res.stats.files))}</span>}
            {err && <span className="text-[12.5px] text-red-500">{err}</span>}
          </div>

          {res && (
            <div className="flex flex-col gap-3">
              {res.groups.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {res.groups.map((g) => (
                    <span key={g.name} className="rounded bg-line/50 px-2 py-0.5 text-[11.5px] text-sub">
                      {g.name} <b className="text-ink">{g.count}</b>
                    </span>
                  ))}
                </div>
              )}

              {res.stats.files === 0 ? (
                <div className="rounded-lg border border-line bg-bg/40 px-3 py-6 text-center text-[13px] text-sub">
                  {t('sce_empty')}
                </div>
              ) : (
                <div className="max-h-[240px] overflow-y-auto rounded-lg border border-line">
                  {res.files.map((f) => (
                    <div
                      key={f.path}
                      className="flex cursor-pointer items-start gap-2 border-b border-line/60 px-3 py-2 last:border-b-0 hover:bg-line/25"
                      onClick={() => openPath(f.path)}
                      title={f.path}
                    >
                      <span className="mt-0.5 w-6 shrink-0 text-right text-[11px] text-sub">[{f.i}]</span>
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-[13px] text-ink">{f.title}</span>
                        <span className="block truncate text-[11.5px] text-sub">{f.folder}</span>
                      </span>
                      <span className="shrink-0 rounded bg-line/60 px-1.5 py-0.5 text-[10.5px] text-sub">{f.group}</span>
                    </div>
                  ))}
                </div>
              )}

              {res.stats.files > 0 && (
                <div className="flex items-center gap-2">
                  <button
                    className="rounded-lg border border-line px-3 py-1.5 text-[12.5px] hover:bg-line/40"
                    onClick={async () => onToast((await copy(res.prompt)) ? t('sce_copied') : t('sce_copy_fail'))}
                    data-act="scene-copy-prompt"
                  >
                    {t('sce_copy_prompt')}
                  </button>
                  <button
                    className="rounded-lg border border-line px-3 py-1.5 text-[12.5px] hover:bg-line/40"
                    onClick={async () => onToast((await copy(res.brief)) ? t('sce_copied') : t('sce_copy_fail'))}
                    data-act="scene-copy-brief"
                  >
                    {t('sce_copy_brief')}
                  </button>
                  <button
                    className="ml-auto text-[12px] text-sub hover:text-ink"
                    onClick={() => setShowPrompt((v) => !v)}
                  >
                    {showPrompt ? t('sce_hide_preview') : t('sce_preview')}
                  </button>
                </div>
              )}

              {showPrompt && (
                <pre className="max-h-[220px] overflow-auto whitespace-pre-wrap rounded-lg bg-bg/70 p-3 text-[11.5px] leading-5 text-sub">
                  {res.prompt}
                </pre>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
