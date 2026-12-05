import { useEffect, useRef, useState } from 'react'
import { t } from '../lib/i18n'

/** 第 459 项：主窗口的「外部来源」结果区。 */
type SrcItem = {
  title: string
  url?: string
  path?: string
  snippet?: string
  source?: string
  browser?: string
  profile?: string
  visits?: number
  mtime?: number
}

type SrcGroup = {
  id: string
  kind: 'browser' | 'nas' | 'custom' | string
  name: string
  items: SrcItem[]
}

type Props = {
  q: string
  enabled: boolean
  onCount: (n: number) => void
  onOpenPath: (p: string) => void
  toast: (s: string) => void
}

function badge(kind: string) {
  if (kind === 'browser') return 'bg-sky-500/10 text-sky-600 border-sky-500/30'
  if (kind === 'nas') return 'bg-amber-500/10 text-amber-600 border-amber-500/30'
  return 'bg-violet-500/10 text-violet-600 border-violet-500/30'
}

function groupName(g: SrcGroup) {
  if (g.kind === 'browser') return t('ds_group_browser')
  if (g.kind === 'nas') return t('ds_group_nas')
  return g.name || t('ds_custom')
}

function when(ts?: number) {
  if (!ts) return ''
  try {
    return new Date(ts * 1000).toLocaleDateString()
  } catch {
    return ''
  }
}

export function SourceHits({ q, enabled, onCount, onOpenPath, toast }: Props) {
  const [groups, setGroups] = useState<SrcGroup[]>([])
  const [rev, setRev] = useState(0)
  const lastCount = useRef(0)

  useEffect(() => {
    const onCfg = () => setRev((x) => x + 1)
    window.addEventListener('sb-data-sources', onCfg)
    return () => window.removeEventListener('sb-data-sources', onCfg)
  }, [])

  useEffect(() => {
    const text = q.trim()
    if (!enabled || !text) {
      setGroups([])
      if (lastCount.current !== 0) {
        lastCount.current = 0
        onCount(0)
      }
      return
    }
    setGroups([])
    if (lastCount.current !== 0) {
      lastCount.current = 0
      onCount(0)
    }
    const ac = new AbortController()
    const timer = window.setTimeout(() => {
      fetch(`/api/data_sources/search?q=${encodeURIComponent(text)}&n=4`, { signal: ac.signal })
        .then((r) => r.json())
        .then((d) => {
          if (!d?.ok || !Array.isArray(d.groups)) return
          const gs: SrcGroup[] = d.groups.filter((g: SrcGroup) => g && Array.isArray(g.items) && g.items.length)
          setGroups(gs)
          const n = gs.reduce((a, g) => a + g.items.length, 0)
          if (lastCount.current !== n) {
            lastCount.current = n
            onCount(n)
          }
        })
        .catch(() => {
          if (ac.signal.aborted) return
          setGroups([])
          if (lastCount.current !== 0) {
            lastCount.current = 0
            onCount(0)
          }
        })
    }, 350)
    return () => {
      window.clearTimeout(timer)
      ac.abort()
    }
  }, [q, enabled, rev, onCount])

  if (!groups.length) return null

  const open = async (it: SrcItem) => {
    if (it.url) {
      try {
        const r = await fetch(`/api/open_external?u=${encodeURIComponent(it.url)}`)
        const d = await r.json()
        if (!d?.ok) toast(t('ds_open_fail'))
      } catch {
        toast(t('ds_open_fail'))
      }
      return
    }
    if (it.path) onOpenPath(it.path)
  }

  return (
    <div className="mx-2 mt-2 rounded-lg border border-line bg-card/70" data-source-hits="1">
      <div className="flex items-center gap-2 border-b border-line/70 px-3 py-1.5 text-[11px] text-sub">
        <span className="font-medium text-ink">{t('ds_hits')}</span>
        <span>{groups.length}</span>
      </div>
      <div className="divide-y divide-line/60">
        {groups.map((g) => (
          <div key={g.id} className="px-2 py-1.5" data-source-group={g.kind}>
            <div className="mb-1 flex items-center gap-2">
              <span className={`rounded border px-1.5 py-0.5 text-[10.5px] ${badge(g.kind)}`}>
                {groupName(g)}
              </span>
              <span className="text-[10.5px] text-sub/70">{g.items.length}</span>
            </div>
            <div className="space-y-0.5">
              {g.items.map((it, i) => (
                <button
                  key={(it.url || it.path || '') + i}
                  type="button"
                  onClick={() => void open(it)}
                  className="flex w-full items-baseline gap-2 rounded px-1.5 py-1 text-left hover:bg-line/20"
                >
                  <span className="min-w-0 flex-1 truncate text-[12.5px] text-ink" title={it.title}>
                    {it.title}
                  </span>
                  {it.snippet ? (
                    <span className="hidden max-w-[42%] truncate text-[10.5px] text-sub/80 sm:inline" title={it.snippet}>
                      {it.snippet}
                    </span>
                  ) : null}
                  <span className="shrink-0 text-[10px] text-sub/60">
                    {it.browser || when(it.mtime)}
                  </span>
                </button>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
