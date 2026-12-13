import { useEffect, useRef, useState } from 'react'
import { t } from '../lib/i18n'

type AccelInfo = {
  ok?: boolean
  enabled?: boolean
  installed?: boolean
  can_enable?: boolean
  can_install?: boolean
  supported?: boolean
  platform_label?: string
  provider_label?: string
  pack?: string
  pack_mb?: number
  gpu?: { name?: string; vendor?: string; driver?: string }
  worker?: { running?: boolean; ready?: boolean; pack?: string }
  last_error?: string
}

/** 第 553 项：OCR 显卡加速。
 *  运行时包不随安装包走（DirectML 解压后 ~67MB），由用户单独下载 zip 后导入；
 *  worker 是独立进程，预热失败/驱动不支持时自动回 CPU，不影响正常 OCR。 */
export function OcrAccelSettings() {
  const [info, setInfo] = useState<AccelInfo | null>(null)
  const [busy, setBusy] = useState<'' | 'install' | 'test' | 'toggle' | 'remove'>('')
  const [msg, setMsg] = useState('')
  const [result, setResult] = useState('')
  const fileRef = useRef<HTMLInputElement | null>(null)

  const load = () => {
    fetch('/api/ocr_accel')
      .then((r) => r.json())
      .then((d) => {
        if (d && !d.err) setInfo(d)
      })
      .catch(() => {})
  }

  useEffect(() => {
    load()
    const timer = window.setInterval(load, info?.worker?.running && !info?.worker?.ready ? 2000 : 5000)
    return () => window.clearInterval(timer)
  }, [info?.worker?.running, info?.worker?.ready])

  const post = async (url: string, body?: unknown) => {
    const r = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
      body: JSON.stringify(body || {}),
    })
    return r.json()
  }

  const toggle = async () => {
    setMsg('')
    setBusy('toggle')
    try {
      const d = await post('/api/ocr_accel', { on: !info?.enabled })
      if (!d?.ok) {
        setMsg(t('ocr_accel_fail').replace('{e}', String(d?.err || '')))
      } else if (d.accel) setInfo(d.accel)
    } catch (e) {
      setMsg(t('ocr_accel_fail').replace('{e}', String(e).slice(0, 120)))
    } finally {
      setBusy('')
    }
  }

  const install = async (f: File | null) => {
    if (!f) return
    setMsg('')
    setResult('')
    setBusy('install')
    try {
      const r = await fetch('/api/ocr_accel/install', {
        method: 'POST',
        headers: { 'Sec-Fetch-Site': 'same-origin', 'Content-Type': 'application/zip' },
        body: f,
      })
      const d = await r.json()
      if (!d?.ok) setMsg(t('ocr_accel_fail').replace('{e}', String(d?.err || `HTTP ${r.status}`)))
      else if (d.accel) setInfo(d.accel)
    } catch (e) {
      setMsg(t('ocr_accel_fail').replace('{e}', String(e).slice(0, 120)))
    } finally {
      setBusy('')
      if (fileRef.current) fileRef.current.value = ''
    }
  }

  const test = async () => {
    setMsg('')
    setResult('')
    setBusy('test')
    try {
      const d = await post('/api/ocr_accel/test')
      if (!d?.ok) setMsg(t('ocr_accel_fail').replace('{e}', String(d?.err || '')))
      else {
        setResult(
          t('ocr_accel_result')
            .replace('{ms}', String(Math.round(Number(d.ms) || 0)))
            .replace('{n}', String(d.n || 0)),
        )
      }
    } catch (e) {
      setMsg(t('ocr_accel_fail').replace('{e}', String(e).slice(0, 120)))
    } finally {
      setBusy('')
    }
  }

  const remove = async () => {
    if (!window.confirm(t('ocr_accel_remove_confirm'))) return
    setMsg('')
    setResult('')
    setBusy('remove')
    try {
      const d = await post('/api/ocr_accel/remove')
      if (!d?.ok) setMsg(t('ocr_accel_fail').replace('{e}', String(d?.err || '')))
      else if (d.accel) setInfo(d.accel)
    } catch (e) {
      setMsg(t('ocr_accel_fail').replace('{e}', String(e).slice(0, 120)))
    } finally {
      setBusy('')
    }
  }

  const gpu = info?.gpu?.name || ''
  const supported = info?.supported !== false
  const badge = [info?.platform_label, gpu].filter(Boolean).join(' · ')
  const ready = !!info?.worker?.ready
  const warming = !!info?.worker?.running && !ready
  const state = !supported
    ? ''
    : !info?.installed
      ? t('ocr_accel_missing')
      : warming
        ? t('ocr_accel_warming')
        : ready
          ? t('ocr_accel_ready')
          : t('ocr_accel_idle')

  return (
    <div data-ocr-accel className="mt-3 rounded-xl border border-line/60 bg-card/60 p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <div className="text-[14px] font-semibold">{t('ocr_accel_title')}</div>
            {badge ? (
              <span className="rounded-full border border-line/60 px-2 py-0.5 text-[10.5px] text-sub">
                {badge}
              </span>
            ) : null}
          </div>
          <div className="mt-1 max-w-[760px] text-[12px] leading-5 text-sub">{t('ocr_accel_note')}</div>
          <div className="mt-1 text-[11.5px] text-sub">
            {state}
            {info?.installed && info?.pack_mb
              ? ` · ${t('ocr_accel_size').replace('{mb}', String(info.pack_mb))}`
              : ''}
          </div>
          {msg ? <div className="mt-1 text-[11.5px] text-amber-600">{msg}</div> : null}
          {result ? <div className="mt-1 text-[11.5px] text-emerald-600">{result}</div> : null}
          {info?.last_error ? (
            <div className="mt-1 max-w-[760px] break-words text-[11px] text-sub">
              {t('ocr_accel_last_error').replace('{e}', String(info.last_error).slice(0, 200))}
            </div>
          ) : null}
        </div>
        <div className="flex shrink-0 flex-wrap items-center gap-2">
          <button
            onClick={() => void toggle()}
            disabled={busy !== '' || !info?.installed}
            className={`rounded-md border px-3 py-1.5 text-[12.5px] disabled:opacity-50 ${
              info?.enabled
                ? 'border-emerald-500 text-emerald-600'
                : 'border-line text-sub hover:border-accent hover:text-accent'
            }`}
          >
            {info?.enabled ? t('ocr_accel_on') : t('ocr_accel_off')}
          </button>
          <input
            ref={fileRef}
            type="file"
            accept=".zip,application/zip"
            className="hidden"
            onChange={(e) => void install(e.target.files?.[0] || null)}
          />
          <button
            onClick={() => fileRef.current?.click()}
            disabled={busy !== '' || !supported}
            className="rounded-md border border-line px-3 py-1.5 text-[12.5px] text-sub hover:border-accent hover:text-accent disabled:opacity-50"
          >
            {busy === 'install' ? t('ocr_accel_installing') : t('ocr_accel_install')}
          </button>
        </div>
      </div>

      {!supported ? (
        <div className="mt-3 rounded-lg border border-dashed border-line/70 bg-bg/30 px-3 py-2 text-[11.5px] leading-5 text-sub">
          {t('ocr_accel_unsupported')}
        </div>
      ) : info?.installed ? (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button
            onClick={() => void test()}
            disabled={busy !== '' || warming || !info?.enabled}
            className="rounded-md border border-line px-3 py-1.5 text-[12px] text-sub hover:border-accent hover:text-accent disabled:opacity-50"
          >
            {busy === 'test' ? t('ocr_accel_testing') : t('ocr_accel_test')}
          </button>
          <button
            onClick={() => void remove()}
            disabled={busy !== ''}
            className="rounded-md border border-line px-3 py-1.5 text-[12px] text-sub hover:border-red-400 hover:text-red-500 disabled:opacity-50"
          >
            {t('ocr_accel_remove')}
          </button>
          <span className="text-[11px] leading-5 text-sub">{t('ocr_accel_pack_hint')}</span>
        </div>
      ) : (
        <div className="mt-3 rounded-lg border border-dashed border-line/70 bg-bg/30 px-3 py-2 text-[11.5px] leading-5 text-sub">
          {t('ocr_accel_install_hint')}
        </div>
      )}
    </div>
  )
}
