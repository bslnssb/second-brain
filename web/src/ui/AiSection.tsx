import { useEffect, useMemo, useState } from 'react'
import { t } from '../lib/i18n'

/** 一个 AI 客户端集成（后端 settings.json 的 ai_integrations 一项）。 */
type AiItem = {
  id: string
  name: string
  created: number
  key_masked: string
  key: string
}

type AiInfo = {
  ok: boolean
  items: AiItem[]
  mcp_url: string
  rest_url: string
}

type Template = 'claude' | 'cursor' | 'vscode' | 'cherry' | 'curl'

const EMPTY: AiInfo = { ok: false, items: [], mcp_url: 'http://127.0.0.1:8765/mcp', rest_url: 'http://127.0.0.1:8765/api/v1' }

function copyText(text: string) {
  try {
    navigator.clipboard.writeText(text)
    return
  } catch {
    /* WebView2 偶尔没有 clipboard 权限，退回 execCommand */
  }
  const ta = document.createElement('textarea')
  ta.value = text
  ta.style.position = 'fixed'
  ta.style.opacity = '0'
  document.body.appendChild(ta)
  ta.select()
  try { document.execCommand('copy') } catch { /* ignore */ }
  ta.remove()
}

function cfgText(kind: Template, item: AiItem | undefined, info: AiInfo) {
  const key = item?.key || t('ai_need_key')
  const mcp = info.mcp_url
  const rest = info.rest_url
  if (kind === 'claude') {
    return `claude mcp add --transport http memex ${mcp} --header "Authorization: Bearer ${key}"`
  }
  if (kind === 'vscode') {
    return JSON.stringify(
      { servers: { memex: { type: 'http', url: mcp, headers: { Authorization: `Bearer ${key}` } } } },
      null,
      2,
    )
  }
  if (kind === 'curl') {
    return `curl -X POST "${rest}/search" ^\n  -H "Authorization: Bearer ${key}" ^\n  -H "Content-Type: application/json" ^\n  -d "{\\"query\\":\\"交接文档\\",\\"limit\\":5}"`
  }
  return JSON.stringify(
    { mcpServers: { memex: { type: 'http', url: mcp, headers: { Authorization: `Bearer ${key}` } } } },
    null,
    2,
  )
}

/** 设置 → AI 接入：把本机索引以 MCP / REST 交给外部 AI 客户端。 */
export function AiSection() {
  const [info, setInfo] = useState<AiInfo>(EMPTY)
  const [busy, setBusy] = useState('')
  const [name, setName] = useState('')
  const [selected, setSelected] = useState('')
  const [kind, setKind] = useState<Template>('claude')
  const [test, setTest] = useState<{ busy: boolean; ok?: boolean; text?: string }>({ busy: false })
  const [copied, setCopied] = useState('')

  const load = () => {
    fetch('/api/ai_integrations')
      .then((r) => r.json())
      .then((d) => {
        if (!d?.ok) return
        setInfo(d)
        setSelected((prev) => (prev && d.items.some((x: AiItem) => x.id === prev) ? prev : (d.items[0]?.id || '')))
      })
      .catch(() => {})
  }

  useEffect(load, [])

  const current = useMemo(() => info.items.find((x) => x.id === selected) || info.items[0], [info.items, selected])

  const create = async () => {
    setBusy('create')
    try {
      const r = await fetch('/api/ai_integrations', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
        body: JSON.stringify({ op: 'create', name: name.trim() || 'AI 接入' }),
      })
      const d = await r.json()
      if (d?.ok) {
        setInfo((prev) => ({ ...prev, items: d.items, ok: true }))
        setSelected(d.item?.id || '')
        setName('')
      }
    } finally {
      setBusy('')
    }
  }

  const remove = async (id: string) => {
    if (!window.confirm(t('ai_delete_ask'))) return
    setBusy('del:' + id)
    try {
      const r = await fetch('/api/ai_integrations', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
        body: JSON.stringify({ op: 'delete', id }),
      })
      const d = await r.json()
      if (d?.ok) setInfo((prev) => ({ ...prev, items: d.items }))
    } finally {
      setBusy('')
    }
  }

  const doCopy = (what: string, text: string) => {
    copyText(text)
    setCopied(what)
    window.setTimeout(() => setCopied(''), 1500)
  }

  const testConn = async () => {
    setTest({ busy: true })
    try {
      const r = await fetch(info.mcp_url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${current?.key || ''}`,
        },
        body: JSON.stringify({
          jsonrpc: '2.0', id: 1, method: 'initialize',
          params: { protocolVersion: '2025-06-18', clientInfo: { name: 'memex-settings' } },
        }),
      })
      const d = await r.json()
      if (d?.result?.serverInfo) {
        setTest({ busy: false, ok: true, text: `${d.result.serverInfo.name} · ${d.result.protocolVersion}` })
      } else {
        setTest({ busy: false, ok: false, text: d?.error?.message || `HTTP ${r.status}` })
      }
    } catch (e) {
      setTest({ busy: false, ok: false, text: String(e).slice(0, 120) })
    }
  }

  return (
    <div className="space-y-4 text-[14px]">
      <div>
        <div className="text-[16px] font-semibold">{t('ai_title')}</div>
        <div className="mt-1 text-[13px] leading-5 text-sub">{t('ai_desc')}</div>
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        <div className="rounded-lg border border-line bg-card px-4 py-3">
          <div className="mb-1 flex items-center justify-between">
            <span className="font-medium">MCP</span>
            <span className="rounded bg-accent/12 px-1.5 py-0.5 text-[11px] text-accent">127.0.0.1</span>
          </div>
          <code className="block break-all text-[12px] text-sub">{info.mcp_url}</code>
        </div>
        <div className="rounded-lg border border-line bg-card px-4 py-3">
          <div className="mb-1 flex items-center justify-between">
            <span className="font-medium">REST</span>
            <span className="rounded bg-accent/12 px-1.5 py-0.5 text-[11px] text-accent">Bearer</span>
          </div>
          <code className="block break-all text-[12px] text-sub">{info.rest_url}</code>
        </div>
      </div>

      <div className="rounded-lg border border-line bg-card p-4">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <span className="font-medium">{t('ai_keys')}</span>
          <div className="flex gap-2">
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder={t('ai_name_ph')}
              className="w-[150px] rounded-md border border-line bg-bg px-2 py-1.5 text-[13px] outline-none focus:border-accent"
            />
            <button
              onClick={create}
              disabled={busy === 'create'}
              className="rounded-md bg-accent px-3 py-1.5 text-[13px] text-white disabled:opacity-50"
            >
              {busy === 'create' ? t('ai_working') : t('ai_new')}
            </button>
          </div>
        </div>

        {info.items.length === 0 ? (
          <div className="py-4 text-[13px] text-sub">{t('ai_empty')}</div>
        ) : (
          <div className="space-y-2">
            {info.items.map((it) => (
              <div
                key={it.id}
                onClick={() => setSelected(it.id)}
                className={`flex cursor-pointer flex-wrap items-center gap-2 rounded-md border px-3 py-2 ${
                  it.id === current?.id ? 'border-accent bg-accent/10' : 'border-line hover:bg-line/20'
                }`}
              >
                <span className="min-w-[90px] font-medium">{it.name}</span>
                <code className="text-[12px] text-sub">{it.key_masked}</code>
                <span className="text-[11px] text-sub">
                  {new Date(it.created * 1000).toLocaleDateString()}
                </span>
                <div className="ml-auto flex gap-2">
                  <button
                    onClick={(e) => { e.stopPropagation(); doCopy('k' + it.id, cfgText(kind, it, info)) }}
                    className="rounded border border-line px-2 py-1 text-[12px] hover:border-accent hover:text-accent"
                  >
                    {copied === 'k' + it.id ? t('ai_copied') : t('ai_copy_cfg')}
                  </button>
                  <button
                    onClick={(e) => { e.stopPropagation(); remove(it.id) }}
                    disabled={busy === 'del:' + it.id}
                    className="rounded border border-line px-2 py-1 text-[12px] text-sub hover:border-red-400 hover:text-red-500"
                  >
                    {t('ai_delete')}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="rounded-lg border border-line bg-card p-4">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <span className="font-medium">{t('ai_config')}</span>
          <div className="flex flex-wrap gap-1">
            {([
              ['claude', 'Claude Code'],
              ['cursor', 'Cursor'],
              ['vscode', 'VS Code'],
              ['cherry', 'Cherry Studio'],
              ['curl', 'REST / curl'],
            ] as [Template, string][]).map(([id, label]) => (
              <button
                key={id}
                onClick={() => setKind(id)}
                className={`rounded-md px-2 py-1 text-[12px] ${
                  kind === id ? 'bg-accent text-white' : 'border border-line text-sub hover:text-ink'
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
        <textarea
          readOnly
          value={cfgText(kind, current, info)}
          rows={kind === 'claude' || kind === 'curl' ? 3 : 9}
          className="w-full resize-y rounded-md border border-line bg-bg px-3 py-2 font-mono text-[12px] leading-5 outline-none"
        />
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <button
            onClick={() => doCopy('cfg', cfgText(kind, current, info))}
            className="rounded-md bg-accent px-3 py-1.5 text-[13px] text-white"
          >
            {copied === 'cfg' ? t('ai_copied') : t('ai_copy')}
          </button>
          <button
            onClick={testConn}
            disabled={!current || test.busy}
            className="rounded-md border border-line px-3 py-1.5 text-[13px] hover:border-accent disabled:opacity-50"
          >
            {test.busy ? t('ai_testing') : t('ai_test')}
          </button>
          {test.text && (
            <span className={`text-[12px] ${test.ok ? 'text-green-600' : 'text-red-500'}`}>
              {test.ok ? '✓ ' : '✗ '}{test.text}
            </span>
          )}
        </div>
        <div className="mt-2 text-[12px] leading-5 text-sub">{t('ai_note')}</div>
      </div>
    </div>
  )
}
