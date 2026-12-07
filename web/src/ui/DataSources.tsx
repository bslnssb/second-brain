import { useEffect, useState } from 'react'
import { t } from '../lib/i18n'

/** 第 459 项：设置 → 数据来源（第 481 项从 AI 接入挪出，单开一页）。 */
type Conn = {
  id: string
  name: string
  url: string
  on: boolean
  items_path: string
  title_field: string
  url_field: string
  snippet_field: string
  path_field: string
  token_set?: boolean
  token?: string
}

type Cfg = { on: boolean; browser: boolean; nas: boolean; custom: Conn[] }

type Preset = {
  id: string
  name: string
  desc: string
  found: string[]
  exists: boolean
  indexed: boolean
  exts: string
  readonly: boolean
}

type Info = {
  ok: boolean
  config: Cfg
  browsers: { browser: string; profile: string; mtime: number }[]
  nas_roots: string[]
}

const EMPTY: Info = {
  ok: false,
  config: { on: true, browser: true, nas: true, custom: [] },
  browsers: [],
  nas_roots: [],
}

const BLANK: Conn = {
  id: '',
  name: '',
  url: '',
  on: true,
  items_path: 'items',
  title_field: 'title',
  url_field: 'url',
  snippet_field: 'snippet',
  path_field: 'path',
  token: '',
}

function Switch({ on, onClick, label }: { on: boolean; onClick: () => void; label: string }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      aria-label={label}
      onClick={onClick}
      className={`relative h-5 w-9 shrink-0 rounded-full border transition-colors ${
        on ? 'border-accent bg-accent' : 'border-line bg-line/40'
      }`}
    >
      <span
        className={`absolute top-[2px] h-3.5 w-3.5 rounded-full bg-white shadow transition-all ${
          on ? 'left-[18px]' : 'left-[2px]'
        }`}
      />
    </button>
  )
}

export function DataSources() {
  const [info, setInfo] = useState<Info>(EMPTY)
  const [saving, setSaving] = useState(false)
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null)
  const [form, setForm] = useState<Conn | null>(null)
  const [editing, setEditing] = useState('')
  const [presets, setPresets] = useState<Preset[]>([])
  const [adding, setAdding] = useState('')

  const load = () => {
    fetch('/api/data_sources')
      .then((r) => r.json())
      .then((d) => {
        if (!d?.ok) return
        setInfo({
          ok: true,
          config: d.config || EMPTY.config,
          browsers: Array.isArray(d.browsers) ? d.browsers : [],
          nas_roots: Array.isArray(d.nas_roots) ? d.nas_roots : [],
        })
      })
      .catch(() => {})
    fetch('/api/connector_presets')
      .then((r) => r.json())
      .then((d: { ok?: boolean; presets?: Preset[] }) => {
        // 第 481 项：微信目录已自动纳入，不再作为连接器卡片；旧版后端仍可能回
        // wechat，这里直接滤掉，避免前端升级后还冒出一张「微信文件」卡片。
        if (d?.ok) setPresets((Array.isArray(d.presets) ? d.presets : []).filter((p) => p.id !== 'wechat'))
      })
      .catch(() => {})
  }

  useEffect(load, [])

  const save = async (next: Cfg): Promise<boolean> => {
    setSaving(true)
    setMsg(null)
    try {
      const r = await fetch('/api/data_sources', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
        body: JSON.stringify({ config: next }),
      })
      const d = await r.json()
      if (!d?.ok) {
        setMsg({ ok: false, text: t('ds_save_fail').replace('{e}', String(d?.err || `HTTP ${r.status}`)) })
        return false
      }
      setInfo((old) => ({ ...old, config: d.config, ok: true }))
      setMsg({ ok: true, text: t('ds_saved') })
      try {
        window.dispatchEvent(new Event('sb-data-sources'))
      } catch {
        /* ignore */
      }
      return true
    } catch (e) {
      setMsg({ ok: false, text: t('ds_save_fail').replace('{e}', String(e).slice(0, 160)) })
      return false
    } finally {
      setSaving(false)
    }
  }

  const toggle = (key: 'on' | 'browser' | 'nas') => {
    void save({ ...info.config, [key]: !info.config[key] })
  }

  const toggleConn = (id: string) => {
    const custom = info.config.custom.map((c) => (c.id === id ? { ...c, on: !c.on } : c))
    void save({ ...info.config, custom })
  }

  const startAdd = () => {
    setEditing('')
    setForm({ ...BLANK })
    setMsg(null)
  }

  const startEdit = (c: Conn) => {
    setEditing(c.id)
    setForm({ ...c, token: '' })
    setMsg(null)
  }

  const remove = (c: Conn) => {
    if (!window.confirm(t('ds_del_confirm'))) return
    void save({ ...info.config, custom: info.config.custom.filter((x) => x.id !== c.id) })
  }

  const submit = async () => {
    if (!form) return
    const name = form.name.trim()
    const url = form.url.trim()
    const low = url.toLowerCase()
    if (!name || !url.includes('{query}') || !(low.startsWith('http://') || low.startsWith('https://'))) {
      setMsg({ ok: false, text: t('ds_bad') })
      return
    }
    const one: Conn = {
      ...form,
      id: form.id || 'c_' + Math.random().toString(36).slice(2, 10),
      name,
      url,
      token: form.token?.trim() || '',
    }
    let custom: Conn[]
    if (editing) {
      custom = info.config.custom.map((c) => (c.id === editing ? one : c))
    } else {
      custom = [...info.config.custom, one]
    }
    if (await save({ ...info.config, custom })) {
      setForm(null)
      setEditing('')
    }
  }

  const addPreset = async (p: Preset) => {
    setAdding(p.id)
    setMsg(null)
    try {
      const r = await fetch('/api/connector_presets', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
        body: JSON.stringify({ id: p.id }),
      })
      const d = (await r.json()) as { ok?: boolean; err?: string; added?: string[] }
      if (!d?.ok) {
        setMsg({ ok: false, text: d?.err || t('ds_preset_add_fail') })
      } else {
        setMsg({
          ok: true,
          text: d.added?.length
            ? t('ds_preset_add_ok').replace('{n}', String(d.added.length))
            : t('ds_preset_add_none'),
        })
        load()
      }
    } catch (e) {
      setMsg({ ok: false, text: String(e).slice(0, 160) })
    } finally {
      setAdding('')
    }
  }

  // 第 474 项：后端预设只给中文名/说明，界面按 id 取五语言文案；缺键时回落到后端中文。
  const presetText = (p: Preset, field: 'name' | 'desc') => {
    const key = `ds_preset_${p.id}_${field}`
    const val = t(key)
    return val === key ? p[field] : val
  }

  const browsers = Array.from(new Set(info.browsers.map((b) => b.browser)))

  return (
    <div className="rounded-xl border border-line bg-card p-4" data-data-sources="1">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="font-medium">{t('ds_title')}</div>
          <div className="mt-1 max-w-[680px] text-[12px] leading-5 text-sub">{t('ds_desc')}</div>
        </div>
        <div className="flex shrink-0 items-center gap-2 text-[12px] text-sub">
          <span>{t('ds_master')}</span>
          <Switch on={info.config.on} onClick={() => toggle('on')} label={t('ds_master')} />
        </div>
      </div>
      <div className="mt-1 text-[11px] leading-5 text-sub/80">{t('ds_master_note')}</div>

      <div className="mt-3 grid gap-3 md:grid-cols-2">
        <div className="rounded-lg border border-line bg-bg/50 p-3">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[13px] font-medium">{t('ds_browser')}</span>
            <Switch on={info.config.browser} onClick={() => toggle('browser')} label={t('ds_browser')} />
          </div>
          <div className="mt-1 text-[11.5px] leading-5 text-sub">{t('ds_browser_note')}</div>
          <div className="mt-1 text-[11.5px] text-sub/80">
            {browsers.length > 0
              ? t('ds_browser_found').replace('{n}', String(info.browsers.length)) + ' · ' + browsers.join(' / ')
              : t('ds_browser_none')}
          </div>
        </div>
        <div className="rounded-lg border border-line bg-bg/50 p-3">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[13px] font-medium">{t('ds_nas')}</span>
            <Switch on={info.config.nas} onClick={() => toggle('nas')} label={t('ds_nas')} />
          </div>
          <div className="mt-1 text-[11.5px] leading-5 text-sub">{t('ds_nas_note')}</div>
          <div className="mt-1 truncate text-[11.5px] text-sub/80" title={info.nas_roots.join('\n')}>
            {info.nas_roots.length > 0
              ? t('ds_nas_found').replace('{n}', String(info.nas_roots.length)) + ' · ' + info.nas_roots.join(' · ')
              : t('ds_nas_none')}
          </div>
        </div>
      </div>

      {presets.length > 0 && (
        <div className="mt-4">
          <div className="text-[13px] font-medium">{t('ds_preset_section')}</div>
          <div className="mt-1 text-[11.5px] leading-5 text-sub">{t('ds_preset_note')}</div>
          <div className="mt-2 grid gap-2 md:grid-cols-2">
            {presets.map((p) => (
              <div key={p.id} className="rounded-lg border border-line bg-bg/50 p-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[12.5px] font-medium">{presetText(p, 'name')}</span>
                  <span className={`text-[10.5px] ${p.indexed ? 'text-emerald-600' : p.exists ? 'text-accent' : 'text-sub'}`}>
                    {p.indexed ? t('ds_preset_indexed') : p.exists ? t('ds_preset_found') : t('ds_preset_missing')}
                  </span>
                </div>
                <div className="mt-1 text-[11px] leading-4 text-sub">{presetText(p, 'desc')}</div>
                <div className="mt-1 truncate text-[10.5px] text-sub/80" title={p.found.join('\n')}>
                  {p.found.length ? p.found.join(' · ') : t('ds_preset_nodir')}
                </div>
                <div className="mt-2 flex items-center justify-between gap-2">
                  <span className="text-[10.5px] text-sub/80">{t('ds_preset_readonly')} · {p.exts}</span>
                  <button
                    type="button"
                    disabled={!p.exists || p.indexed || adding === p.id}
                    onClick={() => void addPreset(p)}
                    className="rounded border border-line px-2 py-0.5 text-[11px] text-accent hover:border-accent disabled:opacity-40"
                  >
                    {adding === p.id
                      ? t('ds_preset_adding')
                      : p.indexed
                        ? t('ds_preset_added')
                        : t('ds_preset_add')}
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="mt-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <span className="text-[13px] font-medium">{t('ds_custom')}</span>
            <span className="ml-2 text-[11.5px] text-sub">{t('ds_custom_note')}</span>
          </div>
          <button
            type="button"
            onClick={startAdd}
            disabled={saving || !!form}
            className="rounded-md border border-line px-2.5 py-1 text-[12px] text-accent hover:border-accent disabled:opacity-50"
          >
            + {t('ds_add')}
          </button>
        </div>

        {info.config.custom.length === 0 ? (
          <div className="py-3 text-[12px] text-sub">{t('ds_empty')}</div>
        ) : (
          <div className="mt-2 space-y-2">
            {info.config.custom.map((c) => (
              <div key={c.id} className="flex flex-wrap items-center gap-2 rounded-md border border-line bg-bg/40 px-3 py-2">
                <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${c.on ? 'bg-emerald-500' : 'bg-sub/40'}`} />
                <span className="min-w-[90px] text-[12.5px] font-medium">{c.name}</span>
                <span className="min-w-0 flex-1 truncate font-mono text-[11.5px] text-sub" title={c.url}>
                  {c.url}
                </span>
                {c.token_set ? (
                  <span className="rounded bg-line/40 px-1.5 py-0.5 text-[10.5px] text-sub">{t('ds_token_set')}</span>
                ) : null}
                <button
                  type="button"
                  onClick={() => toggleConn(c.id)}
                  disabled={saving}
                  className={`text-[11.5px] ${c.on ? 'text-emerald-600' : 'text-sub'} hover:underline disabled:opacity-50`}
                >
                  {c.on ? t('ds_on') : t('ds_off')}
                </button>
                <button
                  type="button"
                  onClick={() => startEdit(c)}
                  disabled={saving || !!form}
                  className="text-[11.5px] text-accent hover:underline disabled:opacity-50"
                >
                  {t('ds_edit')}
                </button>
                <button
                  type="button"
                  onClick={() => remove(c)}
                  disabled={saving || !!form}
                  className="text-[11.5px] text-red-500 hover:underline disabled:opacity-50"
                >
                  {t('ds_delete')}
                </button>
              </div>
            ))}
          </div>
        )}

        {form ? (
          <div className="mt-3 rounded-lg border border-accent/40 bg-bg/60 p-3">
            <div className="grid gap-2 md:grid-cols-2">
              <label className="text-[11.5px] text-sub">
                {t('ds_name')}
                <input
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  className="mt-1 w-full rounded-md border border-line bg-card px-2 py-1.5 text-[12.5px] text-ink outline-none focus:border-accent"
                />
              </label>
              <label className="text-[11.5px] text-sub">
                {t('ds_token')}
                <input
                  type="password"
                  value={form.token || ''}
                  onChange={(e) => setForm({ ...form, token: e.target.value })}
                  placeholder={form.token_set ? t('ds_token_keep') : ''}
                  className="mt-1 w-full rounded-md border border-line bg-card px-2 py-1.5 text-[12.5px] text-ink outline-none focus:border-accent"
                />
              </label>
            </div>
            <label className="mt-2 block text-[11.5px] text-sub">
              {t('ds_url')}
              <input
                value={form.url}
                onChange={(e) => setForm({ ...form, url: e.target.value })}
                placeholder="https://example.com/search?q={query}"
                className="mt-1 w-full rounded-md border border-line bg-card px-2 py-1.5 font-mono text-[12px] text-ink outline-none focus:border-accent"
              />
            </label>
            <div className="mt-2 text-[11px] text-sub/80">{t('ds_fields')}</div>
            <div className="mt-1 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
              {([
                ['items_path', t('ds_items')],
                ['title_field', t('ds_title_field')],
                ['url_field', t('ds_url_field')],
                ['snippet_field', t('ds_snippet_field')],
                ['path_field', t('ds_path_field')],
              ] as [keyof Conn, string][]).map(([k, label]) => (
                <label key={k} className="text-[11px] text-sub">
                  {label}
                  <input
                    value={String(form[k] ?? '')}
                    onChange={(e) => setForm({ ...form, [k]: e.target.value })}
                    className="mt-1 w-full rounded-md border border-line bg-card px-2 py-1 font-mono text-[11.5px] text-ink outline-none focus:border-accent"
                  />
                </label>
              ))}
            </div>
            <div className="mt-3 flex items-center gap-2">
              <button
                type="button"
                onClick={() => void submit()}
                disabled={saving}
                className="rounded-md bg-accent px-3 py-1.5 text-[12px] text-white disabled:opacity-50"
              >
                {t('ds_save')}
              </button>
              <button
                type="button"
                onClick={() => {
                  setForm(null)
                  setEditing('')
                }}
                className="rounded-md border border-line px-3 py-1.5 text-[12px] text-sub hover:border-accent"
              >
                {t('ds_cancel')}
              </button>
            </div>
          </div>
        ) : null}

        {msg ? (
          <div className={`mt-2 text-[11.5px] ${msg.ok ? 'text-emerald-600' : 'text-red-500'}`}>{msg.text}</div>
        ) : null}
      </div>
    </div>
  )
}

