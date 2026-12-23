import { useEffect, useState } from 'react'
import { t } from '../lib/i18n'

type PermState = { granted?: boolean; needed?: boolean; optional?: boolean }
type PermStatus = {
  ok?: boolean
  full_disk_access?: PermState
  screen_recording?: PermState
  accessibility?: PermState
}

type Bridge = {
  permission_status?: () => Promise<PermStatus>
  open_full_disk_access?: () => Promise<boolean> | boolean
  request_screen_recording?: () => Promise<PermState> | PermState
  open_screen_recording?: () => Promise<boolean> | boolean
  open_accessibility?: () => Promise<boolean> | boolean
}

const bridge = () => (window as unknown as { pywebview?: { api?: Bridge } }).pywebview?.api

/** macOS 首次引导 / 设置页共用的权限检查表。 */
export function MacPermissionChecklist({ compact = false }: { compact?: boolean }) {
  const [st, setSt] = useState<PermStatus | null>(null)
  const [checking, setChecking] = useState(false)

  const refresh = async () => {
    const api = bridge()
    if (!api?.permission_status) {
      setSt(null)
      return
    }
    setChecking(true)
    try {
      setSt(await api.permission_status())
    } catch {
      setSt(null)
    } finally {
      setChecking(false)
    }
  }

  useEffect(() => {
    void refresh()
    const id = window.setInterval(() => void refresh(), 4000)
    return () => window.clearInterval(id)
  }, [])

  if (!st) return null

  const rows: Array<{
    key: string
    title: string
    desc: string
    state: PermState | undefined
    optional?: boolean
    open: () => void
  }> = [
    {
      key: 'fda',
      title: t('mac_perm_fda'),
      desc: t('mac_perm_fda_desc'),
      state: st.full_disk_access,
      open: () => void bridge()?.open_full_disk_access?.(),
    },
    {
      key: 'screen',
      title: t('mac_perm_screen'),
      desc: t('mac_perm_screen_desc'),
      state: st.screen_recording,
      open: () => {
        const api = bridge()
        if (api?.request_screen_recording) void api.request_screen_recording()
        else void api?.open_screen_recording?.()
      },
    },
    {
      key: 'ax',
      title: t('mac_perm_ax'),
      desc: t('mac_perm_ax_desc'),
      state: st.accessibility,
      optional: true,
      open: () => void bridge()?.open_accessibility?.(),
    },
  ]

  const requiredDone = rows.every((r) => r.optional || r.state?.granted)

  return (
    <section
      className={`rounded-xl border border-line bg-card/40 ${compact ? 'p-3' : 'p-4'}`}
      data-mac-permissions
    >
      <div className="flex items-center gap-2">
        <span className="text-[13px] font-medium text-ink">{t('mac_perm_title')}</span>
        {requiredDone && (
          <span className="rounded-full bg-emerald-500/10 px-2 py-0.5 text-[10.5px] text-emerald-600">
            {t('mac_perm_all_good')}
          </span>
        )}
        <button
          type="button"
          onClick={() => void refresh()}
          disabled={checking}
          className="ml-auto rounded-md border border-line px-2 py-1 text-[11px] text-sub hover:border-accent hover:text-accent disabled:opacity-60"
        >
          {t('mac_perm_recheck')}
        </button>
      </div>
      {!compact && <div className="mt-1 text-[11.5px] leading-5 text-sub">{t('mac_perm_intro')}</div>}
      <div className="mt-2 space-y-2">
        {rows.map((r) => {
          const granted = !!r.state?.granted
          const need = !!r.state?.needed && !r.optional
          return (
            <div
              key={r.key}
              className="flex items-start gap-2 rounded-lg border border-line/60 bg-bg/40 px-2.5 py-2"
            >
              <span
                className={`mt-1 inline-block h-2 w-2 shrink-0 rounded-full ${
                  granted ? 'bg-emerald-500' : r.optional ? 'bg-sub/50' : 'bg-amber-500'
                }`}
              />
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-1.5 text-[12px] font-medium text-ink">
                  <span>{r.title}</span>
                  <span
                    className={`rounded px-1.5 py-[1px] text-[10px] ${
                      granted
                        ? 'bg-emerald-500/10 text-emerald-600'
                        : r.optional
                          ? 'bg-line/60 text-sub'
                          : 'bg-amber-500/10 text-amber-700'
                    }`}
                  >
                    {granted
                      ? t('mac_perm_granted')
                      : r.optional
                        ? t('mac_perm_optional')
                        : t('mac_perm_need')}
                  </span>
                </div>
                <div className="mt-0.5 text-[11px] leading-4 text-sub">{r.desc}</div>
              </div>
              {!granted && (r.optional ? false : need || !!r.state?.needed) && (
                <button
                  type="button"
                  onClick={r.open}
                  className="shrink-0 rounded-md border border-accent/50 bg-accent/10 px-2 py-1 text-[11px] text-accent hover:bg-accent/20"
                >
                  {t('mac_perm_open')}
                </button>
              )}
            </div>
          )
        })}
      </div>
      {!compact && (
        <div className="mt-2 text-[10.5px] leading-4 text-sub">{t('mac_perm_settings_hint')}</div>
      )}
    </section>
  )
}