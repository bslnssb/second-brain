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
  /* 第 533 项：19 类摊开占两屏，加一层整块收起，状态记 localStorage。
     第 543 项：默认收起 —— 那时它还挤在「索引范围」卡里，展开就把别的东西顶没了。
     第 544 项：它已经独占「类型」一层，这一层里没有别的东西会被顶走，所以默认
     改成展开：点进「类型」就该看见那张表，而不是再点一次才看见。用户手动收过
     就尊重他的选择（记 '0'）。 */
  const [open, setOpen] = useState(() => {
    try {
      return localStorage.getItem('memex_ft_open') !== '0'
    } catch {
      return true
    }
  })
  const toggleOpen = () => {
    setOpen((v) => {
      const n = !v
      try {
        localStorage.setItem('memex_ft_open', n ? '1' : '0')
      } catch {
        /* 无痕模式等拿不到 localStorage，不影响本次会话 */
      }
      return n
    })
  }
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
  const offCount = groups.filter((g) => !g.on).length

  return (
    <div className="rounded-xl border border-line/60 bg-card/60 p-5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="flex items-center gap-2 text-[14px] font-semibold">
            <span>{t('ft_title')}</span>
            {/* 收起时标题旁给个摘要：多少类、多少文件、有没有关掉某类 —— 关过的那类
                不会因为折叠而「人间蒸发」，避免用户忘了自己关了什么。 */}
            {!open && groups.length ? (
              <span className="text-[11.5px] font-normal text-sub">
                {fill(t('ft_summary'), {
                  n: String(groups.length),
                  total: total.toLocaleString(),
                })}
                {offCount > 0 ? (
                  <span className="ml-1.5 text-amber-600">{fill(t('ft_off_n'), { n: String(offCount) })}</span>
                ) : null}
              </span>
            ) : null}
          </div>
          <div className="mt-0.5 text-[12.5px] leading-5 text-sub">
            {t('ft_desc').replace('{n}', total.toLocaleString())}
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-2 text-[12.5px]">
          {/* 第 533 项：整块收起 / 展开 */}
          <button
            type="button"
            onClick={toggleOpen}
            disabled={groups.length === 0}
            aria-expanded={open}
            className="flex items-center gap-1 rounded border border-line px-2 py-[2px] text-accent hover:bg-accent/10 disabled:opacity-50"
          >
            {open ? t('ft_collapse') : t('ft_expand')}
            <span className={`inline-block transition-transform ${open ? 'rotate-180' : ''}`}>▾</span>
          </button>
          <span className="text-line">|</span>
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

      <div
        className={`mt-3 overflow-hidden rounded-md border border-line bg-bg/40 ${open ? '' : 'hidden'}`}
      >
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
        {open ? <span>{t('ft_hint')}</span> : null}
        {msg ? <span className="text-green-600">{msg}</span> : null}
      </div>
    </div>
  )
}

/** 第 530 项：全卷实时索引（USN Journal）。
 *  Everything 的做法：按卷读 NTFS 的变更日志，关机期间的增删也能补回来。
 *  前提是管理员权限（读卷句柄需要），所以这里显示真实状态并给一个提权重启按钮 ——
 *  不做「看着是开的其实没生效」的假开关。 */
export function UsnSection() {
  const [st, setSt] = useState<{ admin?: boolean; ready?: boolean; vols?: string[] }>({})
  const [busy, setBusy] = useState(false)
  // 第 534 项：开机即管理员（计划任务）。状态以 /api/admin_autostart 为准，
  // 它读的是提权进程落盘的结果 —— 任务文件普通权限查不到。
  const [boot, setBoot] = useState<{ on?: boolean; admin?: boolean; err?: string; stale?: boolean }>({})
  const [bootBusy, setBootBusy] = useState(false)

  const loadBoot = () =>
    fetch('/api/admin_autostart', { headers: { 'Sec-Fetch-Site': 'same-origin' } })
      .then((r) => r.json())
      .then((d) => setBoot(d || {}))
      .catch(() => {})

  useEffect(() => {
    fetch('/api/usn', { headers: { 'Sec-Fetch-Site': 'same-origin' } })
      .then((r) => r.json())
      .then((d) => setSt(d || {}))
      .catch(() => {})
    void loadBoot()
  }, [])

  const goAdmin = () => {
    const api = (window as unknown as { pywebview?: { api?: { relaunch_admin?: () => Promise<unknown> } } })
      .pywebview?.api
    if (!api?.relaunch_admin) return
    setBusy(true)
    void api.relaunch_admin()
  }

  const toggleBoot = async (want: boolean) => {
    setBootBusy(true)
    try {
      const r0 = await fetch('/api/admin_autostart', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Sec-Fetch-Site': 'same-origin',
        },
        body: JSON.stringify({ on: want }),
      })
      const d0 = await r0.json().catch(() => ({}))
      // UAC 被点「否」/ 没有 UI 进程：立刻收手，不用傻等 20 秒轮询
      if (d0 && d0.ok === false) return
      // UAC 之后是另一个进程写结果，这里轮询等它（最多 20 秒）
      for (let i = 0; i < 20; i++) {
        await new Promise((r) => setTimeout(r, 1000))
        const r = await fetch('/api/admin_autostart', {
          headers: { 'Sec-Fetch-Site': 'same-origin' },
        })
        const d = await r.json().catch(() => ({}))
        setBoot(d || {})
        if (!!d?.on === want) break
      }
    } catch {
      /* 网络错误：保持旧状态，用户可再点一次 */
    } finally {
      setBootBusy(false)
    }
  }

  const on = !!st.ready
  const bootOn = !!boot.on
  return (
    <div className="mt-4 rounded-xl border border-line/60 bg-card/60 p-5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="flex items-center gap-2 text-[14px] font-semibold">
            {t('usn_title')}
            <span
              className={`rounded px-1.5 py-[1px] text-[11px] ${
                on ? 'bg-green-600/10 text-green-700' : 'bg-amber-500/10 text-amber-700'
              }`}
            >
              {on ? t('usn_on') : t('usn_off')}
            </span>
          </div>
          <div className="mt-1 text-[12.5px] leading-5 text-sub">
            {on
              ? fill(t('usn_vols'), { v: (st.vols || []).join(' ') })
              : st.admin
                ? t('usn_noadmin_journal')
                : t('usn_needadmin')}
          </div>
          {/* 第 532 项：说清「点一次只对这次管用」——不然用户提权后重启又见提示会以为坏了 */}
          {!on && !st.admin ? (
            <div className="mt-1 text-[11.5px] leading-5 text-sub/80">{t('usn_once')}</div>
          ) : null}
        </div>
        {!on ? (
          <button
            type="button"
            disabled={busy}
            onClick={goAdmin}
            className="shrink-0 whitespace-nowrap rounded border border-accent/40 px-2 py-1 text-[12.5px] text-accent hover:bg-accent/10 disabled:opacity-50"
          >
            {busy ? '…' : t('usn_btn')}
          </button>
        ) : null}
      </div>

      {/* 第 534 项：上面那个按钮只管这一次，长期方案是计划任务 —— 登录时直接
          以管理员拉起，不再有 UAC。文案要让人一眼分清这两个的区别。 */}
      <div className="mt-3 border-t border-line/60 pt-3">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="flex items-center gap-2 text-[13px] font-medium">
              {t('adm_boot_t')}
              <span
                className={`rounded px-1.5 py-[1px] text-[11px] ${
                  bootOn ? 'bg-green-600/10 text-green-700' : 'bg-sub/10 text-sub'
                }`}
              >
                {bootBusy ? t('adm_boot_wait') : bootOn ? t('adm_boot_on') : t('adm_boot_off')}
              </span>
            </div>
            <div className="mt-1 text-[11.5px] leading-5 text-sub/80">
              {t('adm_boot_d')}
              {boot.err ? (
                <span className="ml-1 text-amber-700">{String(boot.err).slice(0, 120)}</span>
              ) : null}
            </div>
            {/* 管理员进程收不到普通权限 Explorer 的拖放（UIPI），这条必须在点之前说清 */}
            <div className="mt-1 text-[11px] leading-5 text-amber-700/80">{t('adm_boot_drag')}</div>
          </div>
          <button
            type="button"
            disabled={bootBusy}
            onClick={() => void toggleBoot(!bootOn)}
            aria-pressed={bootOn}
            className={`shrink-0 whitespace-nowrap rounded border px-2 py-1 text-[12.5px] disabled:opacity-50 ${
              bootOn
                ? 'border-line text-sub hover:bg-sub/5'
                : 'border-accent/40 text-accent hover:bg-accent/10'
            }`}
          >
            {bootBusy ? '…' : bootOn ? t('adm_boot_del') : t('adm_boot_set')}
          </button>
        </div>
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
