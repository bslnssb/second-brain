import { useEffect, useState } from 'react'
import { t } from '../lib/i18n'

/* 第 532 项：管理员模式引导条。
 *
 * 背景：普通权限下 Memex 也能用，只是实时索引只覆盖桌面/文档/下载这几个位置
 * （读 NTFS 卷的变更日志必须要管理员，Everything 装完也弹 UAC 就是这个原因）。
 * 问题是用户根本不知道有「满血」这档，一辈子停在普通模式，然后抱怨「D 盘的文件搜不到」。
 *
 * 做法照 Everything / Listary：
 *   - 不弹 UAC、不拦路，只在标题栏下面挂一条细横幅，说清「现在什么状态、提权多什么」；
 *   - 三个出口：现在重启 / 3 天后再提醒 / 7 天后再提醒，点了就落进 settings.json；
 *   - 不再提供「永久关闭」：最多只安静 7 天，避免用户忘了自己开过普通权限；
 *   - 已经是管理员、或 USN 已经跑起来时，这条永远不出现。
 */

const THREE_DAYS = 3 * 86400
const SEVEN_DAYS = 7 * 86400

const post = (body: Record<string, unknown>) =>
  fetch('/api/settings', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
    body: JSON.stringify(body),
  }).catch(() => null)

export function AdminBanner() {
  const [show, setShow] = useState(false)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let alive = true
    Promise.all([
      fetch('/api/usn', { headers: { 'Sec-Fetch-Site': 'same-origin' } })
        .then((r) => r.json())
        .catch(() => ({})),
      fetch('/api/settings', { headers: { 'Sec-Fetch-Site': 'same-origin' } })
        .then((r) => r.json())
        .catch(() => ({})),
    ]).then(([u, s]: [{ admin?: boolean; ready?: boolean }, { admin_nag?: string; admin_nag_at?: number }]) => {
      if (!alive) return
      if (u && (u.admin || u.ready)) return
      const nag = (s && s.admin_nag) || ''
      const at = Number((s && s.admin_nag_at) || 0)
      // 第 563 项：只认 3 天 / 7 天两种冷却；旧的 later 视为 7 天，
      // 旧的 done 没有永久豁免，会按 7 天冷却过期后重新出现。
      const cool = nag === 'later3' ? THREE_DAYS
        : (nag === 'later7' || nag === 'later') ? SEVEN_DAYS : 0
      if (cool && Date.now() / 1000 - at < cool) return
      setShow(true)
    })
    return () => {
      alive = false
    }
  }, [])

  if (!show) return null

  const goAdmin = () => {
    const api = (window as unknown as { pywebview?: { api?: { relaunch_admin?: () => Promise<unknown> } } })
      .pywebview?.api
    if (!api?.relaunch_admin) return
    setBusy(true)
    void api.relaunch_admin()
  }

  const later = (days: 3 | 7) => {
    setShow(false)
    void post({ admin_nag: days === 3 ? 'later3' : 'later7' })
  }

  return (
    <div className="sb-readable mx-4 mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg border border-amber-500/30 bg-amber-500/[0.07] px-3 py-1.5 text-[12px] leading-5">
      <span className="shrink-0 font-medium text-amber-700">{t('adm_bar_t')}</span>
      <span className="min-w-0 flex-1 text-ink/75">{t('adm_bar_d')}</span>
      <span className="flex shrink-0 items-center gap-1.5">
        <button
          type="button"
          disabled={busy}
          onClick={goAdmin}
          className="rounded border border-amber-600/40 px-2 py-0.5 text-[11.5px] text-amber-700 hover:bg-amber-500/10 disabled:opacity-50"
        >
          {busy ? '…' : t('adm_bar_now')}
        </button>
        <button
          type="button"
          onClick={() => later(3)}
          className="rounded px-1.5 py-0.5 text-[11.5px] text-sub hover:text-ink"
        >
          {t('adm_bar_later3')}
        </button>
        <button
          type="button"
          onClick={() => later(7)}
          className="rounded px-1.5 py-0.5 text-[11.5px] text-sub hover:text-ink"
        >
          {t('adm_bar_later')}
        </button>
      </span>
    </div>
  )
}
