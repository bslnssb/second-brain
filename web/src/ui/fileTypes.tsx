import { useEffect, useState } from 'react'
import { t } from '../lib/i18n'
import { fill, say } from './maintenance'

type Group = {
  id: string
  exts: string[]
  count: number
  on: boolean
  body: boolean
  ocr: boolean
  body_ok: boolean
  ocr_ok: boolean
}

/** 第 435 项：设置 → 文件搜索 → 「文件类型」表（照 Gety 的本地文件页）。
 *  左勾选 = 收不收进索引；右侧两个开关 = 抽不抽正文、扫描件要不要 OCR。
 *  正文/OCR 只在真支持的类型上可点 —— 不做假开关。 */
export function FileTypesSection() {
  const [groups, setGroups] = useState<Group[]>([])
  const [busy, setBusy] = useState('')
  const [msg, setMsg] = useState('')

  const load = () => {
    fetch('/api/file_types')
      .then((r) => r.json())
      .then((d) => {
        if (d?.ok && Array.isArray(d.groups)) setGroups(d.groups)
      })
      .catch(() => {})
  }

  useEffect(() => {
    load()
  }, [])

  const save = (next: Group[], id: string) => {
    setGroups(next)
    const g = next.find((x) => x.id === id)
    if (!g) return
    setBusy(id)
    fetch('/api/settings', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
      body: JSON.stringify({ file_types: { [g.id]: { on: g.on, body: g.body, ocr: g.ocr } } }),
    })
      .then((r) => r.json())
      .then((d) => {
        if (d?.ok) {
          setMsg(t('ft_saved'))
          window.setTimeout(() => setMsg(''), 2000)
        }
      })
      .catch(() => {})
      .finally(() => setBusy(''))
  }

  /** 第 438 项：关掉一类之后，把已入库的这类立刻删掉（只删这一类）。 */
  const purge = (g: Group) => {
    if (!g.count || busy) return
    setBusy('purge:' + g.id)
    fetch('/api/file_types/purge', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
      body: JSON.stringify({ id: g.id }),
    })
      .then((r) => r.json())
      .then((d) => {
        if (d?.ok) {
          setMsg(fill(t('ft_purged'), { n: Number(d.removed || 0).toLocaleString() }))
          load()
        } else {
          setMsg(say(d) || t('ft_purge_fail'))
        }
        window.setTimeout(() => setMsg(''), 4000)
      })
      .catch(() => setMsg(t('ft_purge_fail')))
      .finally(() => setBusy(''))
  }

  const setField = (id: string, field: 'on' | 'body' | 'ocr', v: boolean) => {
    const next = groups.map((g) => (g.id === id ? { ...g, [field]: v } : g))
    save(next, id)
  }

  const setAll = (on: boolean) => {
    if (!groups.length) return
    // 一条请求带上所有类型，别打 15 次
    const next = groups.map((g) => ({ ...g, on }))
    setGroups(next)
    const payload: Record<string, { on: boolean }> = {}
    for (const g of next) payload[g.id] = { on }
    setBusy('all')
    fetch('/api/settings', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
      body: JSON.stringify({ file_types: payload }),
    })
      .then((r) => r.json())
      .then((d) => {
        if (d?.ok) {
          setMsg(t('ft_saved'))
          window.setTimeout(() => setMsg(''), 2000)
        }
      })
      .catch(() => {})
      .finally(() => setBusy(''))
  }

  const total = groups.reduce((n, g) => n + g.count, 0)

  return (
    <div className="mt-4 rounded-lg border border-line/70 bg-card/50 p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <div className="text-[14px] font-semibold">{t('ft_title')}</div>
          <div className="mt-0.5 text-[12.5px] leading-5 text-sub">
            {t('ft_desc').replace('{n}', total.toLocaleString())}
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-2 text-[12.5px]">
          <button
            onClick={() => setAll(true)}
            disabled={busy === 'all' || groups.length === 0}
            className="text-accent hover:underline disabled:opacity-50"
          >
            {t('ft_all')}
          </button>
          <span className="text-line">|</span>
          <button
            onClick={() => setAll(false)}
            disabled={busy === 'all' || groups.length === 0}
            className="text-sub hover:underline disabled:opacity-50"
          >
            {t('ft_none')}
          </button>
        </div>
      </div>

      <div className="mt-3 overflow-hidden rounded-md border border-line bg-bg/40">
        <div className="flex items-center gap-2 border-b border-line/70 px-3 py-1.5 text-[11.5px] text-sub">
          <span className="w-[18px]" />
          <span className="flex-1">{t('ft_col_type')}</span>
          <span className="w-[64px] text-right">{t('ft_col_count')}</span>
          <span className="w-[46px] text-center">{t('ft_body')}</span>
          <span className="w-[38px] text-center">OCR</span>
          {/* 第 442 项：这一列以前没表头，按钮又只是淡蓝小字，用户以为「关了却没清理」 */}
          <span className="w-[64px] text-right">{t('ft_purge')}</span>
        </div>
        {groups.map((g) => (
          <div
            key={g.id}
            className="flex items-center gap-2 border-b border-line/50 px-3 py-2 text-[13px] last:border-b-0"
          >
            <input
              type="checkbox"
              checked={g.on}
              onChange={(e) => setField(g.id, 'on', e.target.checked)}
              className="h-[15px] w-[15px] shrink-0 cursor-pointer accent-[rgb(var(--sb-accent))]"
              aria-label={t('ft_t_' + g.id)}
            />
            <div className="min-w-0 flex-1">
              <span className="text-ink">{t('ft_t_' + g.id)}</span>
              <span className="ml-1.5 font-mono text-[11px] text-sub">
                {g.exts.slice(0, 6).join(' ')}
                {g.exts.length > 6 ? ' …' : ''}
              </span>
            </div>
            <span className="w-[64px] shrink-0 text-right text-[11.5px] text-sub">
              {g.count.toLocaleString()}
            </span>
            <span className="flex w-[46px] shrink-0 justify-center">
              {/* 第 440 项：不支持的类型不给假开关（灰着也像能点） */}
              {g.body_ok ? (
                <Switch
                  on={g.body && g.on}
                  disabled={!g.on}
                  title={t('ft_body')}
                  onClick={() => setField(g.id, 'body', !g.body)}
                />
              ) : null}
            </span>
            <span className="flex w-[38px] shrink-0 justify-center">
              {g.ocr_ok ? (
                <Switch
                  on={g.ocr && g.on}
                  disabled={!g.on}
                  title={t('ft_ocr')}
                  onClick={() => setField(g.id, 'ocr', !g.ocr)}
                />
              ) : null}
            </span>
            <span className="w-[64px] shrink-0 text-right">
              {!g.on && g.count > 0 ? (
                <button
                  type="button"
                  disabled={!!busy}
                  onClick={() => purge(g)}
                  title={fill(t('ft_purge_tip'), { n: g.count.toLocaleString() })}
                  className="whitespace-nowrap rounded border border-accent/40 px-1.5 py-[1px] text-[11px] leading-4 text-accent hover:bg-accent/10 disabled:opacity-50"
                >
                  {busy === 'purge:' + g.id ? '…' : t('ft_purge')}
                </button>
              ) : null}
            </span>
          </div>
        ))}
      </div>

      <div className="mt-1.5 flex flex-wrap items-center gap-x-3 text-[11px] leading-5 text-sub">
        <span>{t('ft_hint')}</span>
        {msg ? <span className="text-green-600">{msg}</span> : null}
      </div>
    </div>
  )
}

function Switch({
  on,
  disabled,
  title,
  onClick,
}: {
  on: boolean
  disabled?: boolean
  title?: string
  onClick: () => void
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      disabled={disabled}
      title={title}
      onClick={onClick}
      className={`relative h-[18px] w-[32px] rounded-full transition-colors ${
        on ? 'bg-accent' : 'bg-line'
      } ${disabled ? 'cursor-not-allowed opacity-40' : 'cursor-pointer'}`}
    >
      <span
        className={`absolute top-[2px] h-[14px] w-[14px] rounded-full bg-white transition-all ${
          on ? 'left-[16px]' : 'left-[2px]'
        }`}
      />
    </button>
  )
}
