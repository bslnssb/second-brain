import { useEffect, useState } from 'react'
import { t } from '../lib/i18n'

/* 第 571 项：安全模式横幅。
 *
 * 背景：连续 3 次启动没活到窗口稳定时，boot_guard 会进安全模式
 * （关硬件加速、跳过拼音回填/语义索引/启动清理）。这时界面是能用的，
 * 但用户必须知道「为什么现在有点不一样」，以及怎么退出去 ——
 * 否则下次开机又是安全模式，他会以为是永久降级。
 *
 * 只做两件事：说清发生了什么、给一个「退出并重启」的出口。
 * 不提供「一直用安全模式」的选项：那是把故障藏起来，不是修好它。
 */
export function SafeModeBanner() {
  const [show, setShow] = useState(false)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let alive = true
    fetch('/api/boot_guard', { headers: { 'Sec-Fetch-Site': 'same-origin' } })
      .then((r) => r.json())
      .catch(() => ({}))
      .then((d: { safe?: boolean }) => {
        if (alive && d && d.safe) setShow(true)
      })
    return () => {
      alive = false
    }
  }, [])

  if (!show) return null

  const go = async () => {
    setBusy(true)
    try {
      await fetch('/api/boot_guard', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
        body: JSON.stringify({ clear: true }),
      })
    } catch {
      /* 清不掉也要能重启，下面照样走 */
    }
    const api = (window as unknown as { pywebview?: { api?: { restart_app?: () => Promise<unknown> } } })
      .pywebview?.api
    if (api?.restart_app) {
      void api.restart_app()
      return
    }
    setBusy(false)
    location.reload()
  }

  return (
    <div className="sb-readable mx-4 mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg border border-rose-500/30 bg-rose-500/[0.06] px-3 py-1.5 text-[12px] leading-5">
      <span className="shrink-0 font-medium text-rose-700">{t('safemode_t')}</span>
      <span className="min-w-0 flex-1 text-ink/75">{t('safemode_d')}</span>
      <span className="flex shrink-0 items-center gap-1.5">
        <button
          type="button"
          disabled={busy}
          onClick={go}
          className="rounded border border-rose-600/40 px-2 py-0.5 text-[11.5px] text-rose-700 hover:bg-rose-500/10 disabled:opacity-50"
        >
          {busy ? '…' : t('safemode_exit')}
        </button>
      </span>
    </div>
  )
}
