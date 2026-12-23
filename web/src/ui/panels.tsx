import { useEffect, useMemo, useRef, useState, type ChangeEvent, type DragEvent, type MouseEvent as ReactMouseEvent } from 'react'
import { createPortal } from 'react-dom'
import {
  getAutostart,
  getErrlog,
  errOp,
  getUsage,
  usageOp,
  type UsageStatus,
  downloadSettingsBackup,
  restoreSettingsBackup,
  type ErrState,
  getConfig,
  getLicense,
  getPing,
  getSettings,
  getStats,
  getTimeline,
  getPreviewDiag,
  getPreviewDiagList,
  clearPreviewCache,
  type PreviewDiag,
  saveSettings,
  saveHotkeyMode,
  saveDetailHotkeyMode,
  saveHotkeyActions,
  resetSettings,
  setAutostart,
  getDiagnose,
  getHealth,
  getVerify,
  runVerify,
  getLibsets,
  getSaved,
  libsetOp,
  retryDiagnose,
  diagnoseFile,
  pickFile,
  savedOp,
  searchAllLibs,
  type AllHit,
  type Diagnose,
  type FileDiagResult,
  type Health,
  type HealthItem,
  type VerifyState,
  type LibSet,
  type SavedItem,
  type ConfigInfo,
  type LicenseState,
  type Ping,
  type Settings,
  type Stats,
  type TimelineGroup,
  activateLicense,
  applyUpdate,
  checkUpdate,
  clearLicense,
  copyText,
  openPath,
  openUrl,
  pickFolder,
  saveConfig,
  updateStatus,
  type UpdateInfo,
} from '../api'
import { baseName, dayLabel, dirName, fmtSize, fmtTime, midName, shortPath } from '../lib/hits'
// 第 332 项：详情灯箱 ← → 先翻页、翻到头才换文件
import { resolveStep } from '../lib/paging'
import { IconCheck, IconClose, IconCoffee, IconDoc, IconFile, IconFolder, IconFolderSearch, IconGear, IconGlobe, IconHelp, IconImage, IconInfo, IconKeyboard, IconList, IconMini, IconPlug, IconRobot, IconTerminal, IconTranslate, IconZip } from './icons'
import { CMD_GROUP_LABEL, disabledCommands, setCommandEnabled, visibleCommands, type CmdGroup } from '../lib/commands'
import { AiSection } from './AiSection'
import { ThemeOrn } from './themeOrn'
import { DataSources } from './DataSources'
import { FileTypesSection, UsnSection } from './fileTypes'
import { SemanticSettings } from './SemanticSettings'
import { OcrAccelSettings } from './OcrAccelSettings'
import { PerfPanel } from './perf'
import { Maintenance } from './maintenance'
import { AppearanceSection, Wallpaper } from './appearance'
import { useTitlebarDrag } from './titlebar'
import type { WallState } from '../api'
import { t, LANGS, setLang, getLang } from '../lib/i18n'
import { MacPermissionChecklist } from './macPermissions'
import { transLangLabel } from '../lib/transLangNames'
// 第 270 项：删掉的内置搜索引警要能一键补回（普通用户不会手填三栏加回来）
import { missingDefaultEngines, restoreDefaultEngines } from '../lib/websearch'
// 第 379 项：docx/xlsx 的真版面预览（原始文件字节 + 前端渲染）
import {
  canInline,
  canLayout,
  INLINE_MAX_BYTES,
  readPptxSlides,
  readSheets,
  renderDocxInline,
  type SheetTable,
  type SlideText,
} from './docview'
import { DocViewModal } from './docmodal'
/* 第 522 项：设置搜索用的「分区 -> 文案键」表，由 tmp/gen_set_keys.py 生成 */
import { SET_KEYS } from './setKeys'

/* ---------------------------------- 设置 ---------------------------------- */

type Props = {
  open: boolean
  onClose: () => void
  /** 主题配色 id（第 191 项）：auto / light / dark + 12 套独立配色 */
  palette: string
  onPalette: (id: string) => void
  /** 全局壁纸状态（第 191 项）：图片本身在后端，这里只有开关与两个滑杆 */
  wall: WallState
  onWall: (w: WallState) => void
  /** 第 364 项：设置页也吃壁纸时，抽屉底不能再是不透明实色，否则整窗被盖死 */
  wallOn?: boolean
  /** 维护任务跑完时通知外面刷新页脚数字 */
  onRefreshed?: () => void
  /** 「更多设置」里打开整本 OCR 面板（主工具栏不再放这个低频按钮） */
  onOpenOcr?: () => void
  ocrRunning?: boolean
  /** 点「已保存的搜索」时把关键词送回主界面 */
  onPickSearch?: (q: string) => void
  currentQ?: string
  /** 第 301 项：设置里的「关于」分区点「赞助」时打开独立赞助弹窗（二维码仍在那边） */
  onOpenSupport?: () => void
  /** 第 301 项：从托盘 / 侧栏 / 页脚版本号 / ?panel=about 进来时直接落在「关于」分区 */
  startSec?: SecId
  /** 第 358 项：「使用帮助」页里的两个按钮 —— 为什么搜不到 / 重看新手教程 */
  onOpenWhy?: () => void
  onReplayTour?: () => void
  /** macOS：隐藏 Windows 专属分区/开关，不画“点了没反应”的按钮 */
  isMac?: boolean
  /** 第 327 项：任何设置一落盘就回调一次，主界面据此立刻更新（左栏三块开关要用） */
  onSettings?: (p: Settings) => void
}

/** 第 299 项：网络代理。三种模式（跟随系统 / 不使用 / 自定义），外加"测试连接"。
 *
 *  为什么不只做一个下拉框：
 *  - 用户以前只有 settings.json 里的 trans_proxy，界面上根本没入口，想直连要手改文件；
 *  - 「跟随系统代理」和「不使用代理」看起来都是"不填东西"，但行为完全相反，
 *    所以每一种都要有一句人话说明，不能靠用户猜；
 *  - 自定义支持 host / host:port / 带账号密码的整串，前端不做格式猜测，
 *    拼不拼得起来由后端 netproxy.build_url 决定，拼不起来就当场说"不完整"。
 */
export function ProxySection({
  mode,
  host,
  port,
  pacUrl,
  onSave,
}: {
  mode: string
  host: string
  port: number
  pacUrl?: string
  onSave: (p: Settings) => void
}) {
  const [m, setM] = useState(mode || 'system')
  const [h, setH] = useState(host || '')
  const [p, setP] = useState(String(port || 7890))
  const [pac, setPac] = useState(pacUrl || '')
  const [now, setNow] = useState<{ mode?: string; url?: string; system?: string } | null>(null)
  const [msg, setMsg] = useState('')
  const [bad, setBad] = useState(false)
  /** 第 511 项：只是提示（还没落盘 / 还没填完），不是成功也不是失败 —— 用中性色 */
  const [hint, setHint] = useState(false)
  const [busy, setBusy] = useState(false)

  const load = () => {
    fetch('/api/proxy', { headers: { 'Sec-Fetch-Site': 'same-origin' } })
      .then((r) => r.json())
      .then((d) => setNow(d as { mode?: string; url?: string; system?: string }))
      .catch(() => {})
  }

  useEffect(() => {
    load()
  }, [])

  useEffect(() => {
    setM(mode || 'system')
    setH(host || '')
    setP(String(port || 7890))
    setPac(pacUrl || '')
  }, [mode, host, port, pacUrl])

  /** 第 511 项：切模式**不再立刻落盘**。
   *  原来点一下「自定义」就立刻把 proxy_mode=custom 写进 settings.json，而地址还是
   *  上一次留下的（本机就是 127.0.0.1:9）—— 那一瞬间整个应用直接断网。
   *  现在：需要填地址的模式（自定义 / SOCKS / PAC）只切界面，等点「保存地址」时
   *  把**模式和地址一起**存；不需要地址的模式（跟随系统 / 不使用 / WPAD）仍然立刻生效。 */
  const NEED_ADDR = ['custom', 'socks', 'pac']

  const pick = (id: string) => {
    setM(id)
    setBad(false)
    if (NEED_ADDR.includes(id)) {
      setHint(true)
      setMsg(t('proxy_need_save'))
      return
    }
    setHint(false)
    setMsg('')
    onSave({ proxy_mode: id })
    window.setTimeout(load, 500)
  }

  const apply = () => {
    if (m === 'pac') {
      if (!pac.trim()) {
        setBad(true)
        setHint(false)
        setMsg(t('proxy_need_save'))
        return
      }
      onSave({ proxy_mode: 'pac', proxy_pac_url: pac.trim() })
    } else {
      const port = Number(p) || 0
      if (!h.trim() || port < 1 || port > 65535) {
        setBad(true)
        setHint(false)
        setMsg(t('proxy_need_save'))
        return
      }
      onSave({ proxy_mode: m, proxy_host: h.trim(), proxy_port: port })
    }
    setBad(false)
    setHint(false)
    setMsg('')
    window.setTimeout(load, 500)
  }

  const test = async () => {
    if (busy) return
    setBusy(true)
    setMsg('')
    setHint(false)
    try {
      const r = await fetch('/api/proxy/test', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Sec-Fetch-Site': 'same-origin',
          Origin: window.location.origin,
        },
        body: JSON.stringify({ draft: { mode: m, host: h.trim(), port: Number(p) || 0, pac_url: pac.trim() } }),
      })
      const d = (await r.json()) as {
        ok?: boolean; code?: string; ms?: number; via?: string; status?: number
      }
      if (d.ok) {
        setBad(false)
        setMsg(
          t('proxy_test_ok')
            .replace('{ms}', String(d.ms || 0))
            .replace('{v}', d.via || t('proxy_direct')),
        )
      } else {
        setBad(true)
        const code = d.code || 'network'
        const why =
          code === 'bad'
            ? t('proxy_test_bad')
            : code === 'http'
              ? t('proxy_why_http').replace('{status}', String(d.status || 0))
              : t('proxy_why_' + code) === 'proxy_why_' + code
                ? t('proxy_why_network')
                : t('proxy_why_' + code)
        setMsg(code === 'bad' ? why : t('proxy_test_fail').replace('{why}', why))
      }
      load()
    } catch {
      setBad(true)
      setMsg(t('proxy_test_fail').replace('{why}', t('proxy_why_network')))
    } finally {
      setBusy(false)
    }
  }

  const modes = [
    { id: 'system', name: t('proxy_system'), tip: t('proxy_system_tip') },
    { id: 'none', name: t('proxy_none'), tip: t('proxy_none_tip') },
    { id: 'custom', name: t('proxy_custom'), tip: t('proxy_custom_tip') },
    { id: 'pac', name: t('proxy_pac'), tip: t('proxy_pac_tip') },
    { id: 'wpad', name: t('proxy_wpad'), tip: t('proxy_wpad_tip') },
    { id: 'socks', name: t('proxy_socks'), tip: t('proxy_socks_tip') },
  ]
  const nowUrl = now?.url || ''
  const nowText = nowUrl
    ? t('proxy_now').replace('{v}', nowUrl)
    : now?.mode === 'system'
      ? t('proxy_now_sysnone')
      : t('proxy_now_none')

  return (
    <>
      <div className="pt-1 text-[13px] uppercase tracking-wide text-sub">{t('nav_network')}</div>
      <div className="pt-2 text-[13px] leading-6 text-sub">{t('proxy_desc')}</div>

      <div className="mt-4 rounded-lg border border-line bg-card p-4">
        <div className="text-[14px] font-medium text-ink">{t('proxy_mode')}</div>
        <div className="mt-3 grid gap-2 xl:grid-cols-2">
          {modes.map((x) => {
            const on = m === x.id
            return (
              <button
                key={x.id}
                role="radio"
                aria-checked={on}
                onClick={() => pick(x.id)}
                className={`flex w-full items-start gap-3 rounded-lg border px-3 py-2.5 text-left transition-colors ${
                  on ? 'border-accent bg-accent/8' : 'border-line bg-bg/40 hover:border-sub/60'
                }`}
              >
                <span
                  className={`mt-[3px] inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-full border ${
                    on ? 'border-accent' : 'border-sub/50'
                  }`}
                >
                  {on && <span className="h-2 w-2 rounded-full bg-accent" />}
                </span>
                <span className="min-w-0">
                  <span className={`block text-[13.5px] ${on ? 'font-medium text-ink' : 'text-ink/90'}`}>
                    {x.name}
                  </span>
                  <span className="mt-0.5 block text-[12px] leading-5 text-sub">{x.tip}</span>
                </span>
              </button>
            )
          })}
        </div>

        {/* 自定义地址 / SOCKS：只在对应模式给输入框，避免用户以为"跟随系统"还要再填一遍 */}
        <div className={`mt-3 rounded-lg border border-line/70 bg-bg/30 p-3 ${m === 'custom' || m === 'socks' ? '' : 'opacity-50'}`}>
          <div className="flex flex-wrap items-end gap-2">
            <label className="min-w-0 flex-1">
              <span className="mb-1 block text-[12.5px] text-sub">{m === 'socks' ? t('proxy_socks_addr') : t('proxy_host')}</span>
              <input
                value={h}
                disabled={m !== 'custom' && m !== 'socks'}
                onChange={(e) => setH(e.target.value)}
                placeholder={m === 'socks' ? t('proxy_socks_hint') : t('proxy_host_hint')}
                spellCheck={false}
                className="w-full rounded-md border border-line bg-bg/60 px-3 py-2 text-[13px] text-ink outline-none focus:border-accent disabled:cursor-not-allowed"
              />
            </label>
            <label className="w-[92px] shrink-0">
              <span className="mb-1 block text-[12.5px] text-sub">{t('proxy_port')}</span>
              <input
                value={p}
                disabled={m !== 'custom' && m !== 'socks'}
                inputMode="numeric"
                onChange={(e) => setP(e.target.value.replace(/[^0-9]/g, '').slice(0, 5))}
                className="w-full rounded-md border border-line bg-bg/60 px-3 py-2 text-[13px] text-ink outline-none focus:border-accent disabled:cursor-not-allowed"
              />
            </label>
            <button
              onClick={apply}
              disabled={m !== 'custom' && m !== 'socks'}
              className="rounded-md border border-line px-3 py-2 text-[13px] text-ink hover:border-accent hover:text-accent disabled:opacity-40"
            >
              {t('proxy_apply')}
            </button>
          </div>
          <div className="mt-1.5 text-[11.5px] leading-5 text-sub/70">
            {m === 'socks' ? t('proxy_socks_hint') : t('proxy_host_hint')}
          </div>
        </div>

        {/* PAC 脚本地址：WinHTTP 解析 FindProxyForURL；支持 http(s) 托管脚本 */}
        {m === 'pac' && (
          <div className="mt-3 rounded-lg border border-line/70 bg-bg/30 p-3">
            <div className="flex flex-wrap items-end gap-2">
              <label className="min-w-0 flex-1">
                <span className="mb-1 block text-[12.5px] text-sub">{t('proxy_pac_url')}</span>
                <input
                  value={pac}
                  onChange={(e) => setPac(e.target.value)}
                  placeholder="http://127.0.0.1:7890/pac"
                  spellCheck={false}
                  className="w-full rounded-md border border-line bg-bg/60 px-3 py-2 text-[13px] text-ink outline-none focus:border-accent"
                />
              </label>
              <button
                onClick={apply}
                className="rounded-md border border-line px-3 py-2 text-[13px] text-ink hover:border-accent hover:text-accent"
              >
                {t('proxy_apply')}
              </button>
            </div>
            <div className="mt-1.5 text-[11.5px] leading-5 text-sub/70">{t('proxy_pac_url_hint')}</div>
          </div>
        )}

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button
            onClick={test}
            disabled={busy}
            className="rounded-md border border-line px-3 py-2 text-[13px] text-ink hover:border-accent hover:text-accent disabled:opacity-50"
          >
            {busy ? t('proxy_testing') : t('proxy_test')}
          </button>
          <span className="text-[12.5px] text-sub">{nowText}</span>
        </div>
        {msg && (
          <div
            role="status"
            className={`mt-2 rounded-md border px-3 py-2 text-[12.5px] leading-5 ${
              bad
                ? 'border-red-400/40 bg-red-500/5 text-red-500'
                : hint
                  ? 'border-line bg-bg/60 text-sub'
                  : 'border-green-500/40 bg-green-500/5 text-green-600'
            }`}
          >
            {msg}
          </div>
        )}
      </div>
    </>
  )
}

/** 第 207 项：设置页的分类（对标 Listary 选项窗口的左侧导航） */
export type SecId =
  | 'general'
  | 'appearance'
  | 'hotkey'
  | 'commands'
  | 'files'
  | 'sidebar'
  | 'mini'
  | 'web'
  | 'network'
  | 'ai'
  | 'sources'
  | 'translate'
  | 'help'
  | 'about'

/** 第 429 项：语言名保留原生写法，中文界面额外补中文备注（Italiano → 意大利语 Italiano）；
 *  auto 那项走 i18n（译成界面语言）。用函数而不是常量：切语言要跟着重渲染。 */
const transLangOptions = () => [
  { code: 'auto', label: t('trans_auto_opt') },
  { code: 'zh-CN', label: '中文 (简体)' },
  { code: 'en', label: 'English' },
  { code: 'ja', label: '日本語' },
  { code: 'ko', label: '한국어' },
  { code: 'fr', label: 'Français' },
  { code: 'de', label: 'Deutsch' },
  { code: 'es', label: 'Español' },
  { code: 'ru', label: 'Русский' },
  { code: 'pt', label: 'Português' },
  { code: 'it', label: 'Italiano' },
  { code: 'ar', label: 'العربية' },
  { code: 'th', label: 'ไทย' },
  { code: 'vi', label: 'Tiếng Việt' },
]

/** 第 268 项：聚合翻译的引擎清单。id 必须和 translator.ENGINES 里的 id 一字不差，
 *  用户勾选状态就按 id 存进 settings.json 的 trans_engines。
 *  第 278 项：名字和说明改存 i18n 键 —— 界面语言一变，这里跟着变（原来写死中文）。 */
const TRANS_ENGINES = [
  { id: 'edge', nameKey: 'te_edge', noteKey: 'te_edge_note' },
  { id: 'google', nameKey: 'te_google', noteKey: 'te_google_note' },
  { id: 'mymemory', nameKey: 'te_mymemory', noteKey: 'te_mymemory_note' },
  // 第 570 项：'tencent'（腾讯交互翻译）整条移除 —— 官方 transmart 主机 80/443 全不通、
  // 产品页也变成错误页了。留一行「永远被跳过」的引擎比少一家更糟，老配置由后端静默丢弃。
  { id: 'youdao', nameKey: 'te_youdao', noteKey: 'te_youdao_note' },
  { id: 'baidu', nameKey: 'te_baidu', noteKey: 'te_baidu_note' },
  { id: 'iciba', nameKey: 'te_iciba', noteKey: 'te_iciba_note' },
  // 第 274 项：自带密钥的三家 —— id 与 translator.ENGINES 一致，密钥存在本机 settings.json
  { id: 'google_api', nameKey: 'te_google_api', noteKey: 'te_byok_note' },
  { id: 'deepseek', nameKey: 'te_deepseek', noteKey: 'te_byok_note' },
  { id: 'deepl', nameKey: 'te_deepl', noteKey: 'te_byok_note' },
  { id: 'openai', nameKey: 'te_openai', noteKey: 'te_byok_note' },
  { id: 'baidu_api', nameKey: 'te_baidu_api', noteKey: 'te_byok_note' },
]

/** 第 278 项：结果/被跳过里的引擎名按界面语言显示 —— 优先用后端给的 engine_id，
 *  拿不到 id 才退回后端原标签，永远不显示空白。 */
function engineLabel(r: { engine?: string; engine_id?: string }): string {
  const hit = TRANS_ENGINES.find((e) => e.id === (r.engine_id || ''))
  if (hit) return t(hit.nameKey)
  return r.engine || r.engine_id || ''
}

/** 第 295 项：被跳过的原因。后端给的是中文（含秒数），这里按 code 换成界面语言；
 *  拿不到 code 才退回后端原文。原来只显示引擎名，用户根本看不出"为什么没有它"。 */
function whyLabel(s: { code?: string; reason?: string; secs?: number }): string {
  const code = s.code || ''
  const key = code ? `trans_why_${code}` : ''
  const txt = key ? t(key) : ''
  const out = (txt && txt !== key ? txt : (s.reason || '')).replace('{s}', String(s.secs ?? ''))
  return out
}

/** 第 278 项：结果右上角小徽标（extra）按界面语言显示；不是固定文案的（模型名）原样透传。 */
function extraLabel(r: { extra?: string; extra_code?: string }): string {
  return r.extra_code ? t(`tx_${r.extra_code}`) : (r.extra || '')
}

/** 第 274 项：自带密钥的字段定义（后端 /api/byok 的 specs 与此对应）。
 *  第 278 项：名称/提示/字段标签全部走 i18n。
 *  第 570 项：连接地址（base）单独渲染成一栏，不再挤进 model；model 恢复成「模型名」。 */
const BYOK_FORMS = [
  { id: 'google_api', nameKey: 'te_google_api', hintKey: 'byok_hint_google', fields: [{ k: 'key', labelKey: 'te_field_api_key' }] },
  { id: 'deepseek', nameKey: 'te_deepseek', hintKey: 'te_deepseek_hint', fields: [{ k: 'key', labelKey: 'te_field_api_key' }, { k: 'model', labelKey: 'te_field_model', def: 'deepseek-chat' }] },
  { id: 'deepl', nameKey: 'te_deepl', hintKey: 'byok_hint_deepl', fields: [{ k: 'key', labelKey: 'te_field_api_key' }] },
  { id: 'openai', nameKey: 'te_openai', hintKey: 'byok_hint_openai', fields: [{ k: 'key', labelKey: 'te_field_api_key' }, { k: 'model', labelKey: 'te_field_model', def: 'gpt-4o-mini' }] },
  { id: 'baidu_api', nameKey: 'te_baidu_api', hintKey: 'byok_hint_baidu', fields: [{ k: 'appid', labelKey: 'te_field_appid' }, { k: 'secret', labelKey: 'byok_field_secret' }] },
]

/** 第 570 项：后端 /api/byok 下发的每家连接信息 —— 界面按它显示「请求：POST …」，
 *  跟 translator.byok_base() 是同一份口径，不在这边另编一套地址。 */
type ByokSpec = {
  id: string
  base?: string
  base_default?: string
  path?: string
  url?: string
  required?: string[]
}

/** 与 translator._join_url 同规则：去尾斜杠；已经带着 path 就不再拼一次。 */
export function joinUrl(base: string, path: string): string {
  const b = String(base || '').trim().replace(/\/+$/, '')
  if (!b) return ''
  const p = String(path || '').trim()
  if (!p) return b
  if (b.endsWith(p)) return b
  return b + (p.startsWith('/') ? p : '/' + p)
}

/** 第 570 项：界面上那条「请求：POST …」。留空就落回官方默认地址，
 *  DeepL 按 key 后缀挑免费/付费域名 —— 和后端 byok_base 一致。 */
export function byokPreviewUrl(
  id: string,
  spec: ByokSpec | undefined,
  draftBase: string,
  savedBase: string,
  key: string
): string {
  let b = String(draftBase || '').trim() || String(savedBase || '').trim()
  if (!b && id === 'deepl') {
    b = String(key || '').trim().endsWith(':fx') ? 'https://api-free.deepl.com' : 'https://api.deepl.com'
  }
  if (!b) b = spec?.base_default || ''
  return joinUrl(b, spec?.path || '')
}

/** 第 422 项：一张密钥卡的测试状态。code 由后端给，界面负责翻成当前语言。
 *  第 570 项：多了 url —— 这次到底 POST 到哪条地址（失败时最有用）。 */
type ByokTestState = {
  busy: boolean
  ok?: boolean
  code?: string
  ms?: number
  status?: number
  detail?: string
  url?: string
}

/** 第 422 项：测试失败时把后端 code 翻成人话；原始细节只作为补充，密钥永不回显。 */
function byokErrText(st: ByokTestState): string {
  const key =
    st.code === 'empty' ? 'byok_test_empty'
    : st.code === 'auth' ? 'byok_err_auth'
    : st.code === 'quota' ? 'byok_err_quota'
    : st.code === 'model' ? 'byok_err_model'
    : st.code === 'network' ? 'byok_err_network'
    : st.code === 'timeout' ? 'byok_err_timeout'
    : st.code === 'url' ? 'byok_err_path'
    : st.code === 'bad' ? 'byok_err_bad'
    : 'byok_err_http'
  let text = t(key)
  if (key === 'byok_err_http') text = text.replace('{status}', String(st.status || '?'))
  if (st.detail && st.code !== 'empty') text = `${text} · ${st.detail}`
  return text
}

export function TranslateSection({
  targetLang,
  onTargetLang,
  live,
  onLive,
  engines,
  onEngines,
  byokReady,
}: {
  targetLang: string
  onTargetLang: (v: string) => void
  live: boolean
  onLive: (v: boolean) => void
  engines: string[]
  onEngines: (v: string[]) => void
  /** 第 274 项：后端 /api/settings 下发的「哪几家自带密钥已配好」 */
  byokReady?: Record<string, boolean>
}) {
  const [testTxt, setTestTxt] = useState('')
  const [testing, setTesting] = useState(false)
  // 第 274 项：自带密钥的输入草稿与掩码（密钥本身后端不回显）
  const [byokDraft, setByokDraft] = useState<Record<string, Record<string, string>>>({})
  const [byokMasked, setByokMasked] = useState<Record<string, Record<string, string>>>({})
  const [saveBusy, setSaveBusy] = useState('')
  /** 第 422 项：每张卡的「测试连接」状态（成功/失败/进行中），不落盘。 */
  const [byokTest, setByokTest] = useState<Record<string, ByokTestState>>({})
  /** 第 570 项：每家的连接信息（默认地址 / 接口路径），由 /api/byok 下发。
   *  原来前端自己拼地址，填了中转站就对不上 —— 现在显示与请求同一份。 */
  const [byokSpecs, setByokSpecs] = useState<Record<string, ByokSpec>>({})
  /** 第 570 项：不再有「第二块密钥卡」，改成引擎行内的展开态（点「配置」开）。
   *  已配好密钥的那几家自动展开，省得用户找不到自己填的地址。 */
  const [byokPanels, setByokPanels] = useState<Record<string, boolean>>({})
  const byokReadyCount = Object.values(byokReady || {}).filter(Boolean).length
  useEffect(() => {
    if (byokReadyCount <= 0) return
    setByokPanels((prev) => {
      const next = { ...prev }
      for (const [id, ok] of Object.entries(byokReady || {})) if (ok) next[id] = true
      return next
    })
    // byokReady 是父级每次渲染的新对象，只跟「配好几家」这个数走
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [byokReadyCount])

  useEffect(() => {
    fetch('/api/byok')
      .then((r) => r.json())
      .then((d) => {
        if (!d?.ok) return
        setByokMasked(d.masked || {})
        const map: Record<string, ByokSpec> = {}
        for (const s of (Array.isArray(d.specs) ? d.specs : []) as ByokSpec[]) map[s.id] = s
        setByokSpecs(map)
      })
      .catch(() => {})
  }, [])

  const saveByok = async (id: string, clear: boolean) => {
    setSaveBusy(id)
    try {
      const res = await fetch('/api/byok', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
        body: JSON.stringify({ provider: id, fields: byokDraft[id] || {}, clear }),
      })
      const d = await res.json()
      if (d?.ok) {
        setByokMasked(d.masked || {})
        if (Array.isArray(d.specs)) {
          const map: Record<string, ByokSpec> = {}
          for (const s of d.specs as ByokSpec[]) map[s.id] = s
          setByokSpecs(map)
        }
        setByokDraft((prev) => ({ ...prev, [id]: {} }))
        // 后端会把配好的这家自动加进 trans_engines；这里同步一下，省得等轮询
        if (!clear && d.ready?.[id] && !enabledIds.includes(id)) {
          onEngines([...enabledIds, id])
        }
      }
    } catch {
      /* 保存失败就保持原样，用户再点一次 */
    } finally {
      setSaveBusy('')
    }
  }
  const openByokGuide = (id: string, kind: 'keys' | 'docs') => {
    // 第 422 项：桌面端由后端用系统浏览器打开；地址固定映射在 translator.BYOK_GUIDES，
    // 前端不传 URL，避免给页面一个「打开任意链接」的入口。
    fetch(`/api/byok/guide?p=${encodeURIComponent(id)}&k=${kind}`).catch(() => {})
  }

  const testByok = async (id: string) => {
    setByokTest((prev) => ({ ...prev, [id]: { busy: true } }))
    try {
      const res = await fetch('/api/byok/test', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
        body: JSON.stringify({ provider: id, fields: byokDraft[id] || {} }),
      })
      const d = await res.json()
      setByokTest((prev) => ({
        ...prev,
        [id]: {
          busy: false,
          ok: !!d?.ok,
          code: d?.code,
          ms: typeof d?.ms === 'number' ? d.ms : undefined,
          status: typeof d?.status === 'number' ? d.status : undefined,
          detail: typeof d?.detail === 'string' ? d.detail : '',
          // 第 570 项：后端回的是「它真打的那条地址」，不是前端猜的
          url: typeof d?.url === 'string' ? d.url : '',
        },
      }))
    } catch {
      setByokTest((prev) => ({ ...prev, [id]: { busy: false, ok: false, code: 'network' } }))
    }
  }

  const [results, setResults] = useState<{ engine: string; engine_id?: string; text: string; extra?: string; extra_code?: string }[]>([])
  // 第 271 项：后端会说明哪几家这次没参与（限流冷却 / 本机连不上 / 只用于词语），
  // 不然用户只看到一条结果，不知道另外四家是被自己省掉了还是坏了。
  const [skipped, setSkipped] = useState<
    { engine: string; reason: string; code?: string; secs?: number }[]
  >([])
  // 第 295 项：后端告诉界面当前走的是哪个代理（空 = 直连），出问题时一眼能对上
  const [proxy, setProxy] = useState('')
  // 第 341 项：后端判定「配的代理连不上、已自动直连」时带回代理地址
  const [bypass, setBypass] = useState('')

  // 第 346 项：缺省只开**前四个**（Google / MyMemory / 腾讯 / 有道），与后端
  // translator.DEFAULT_ENGINES 一致。原来缺省全开：十一引擎一起打，等的是最慢那家，
  // 后几个「自带密钥」的没密钥本来也打不通。顺序永远按 TRANS_ENGINES 排，
  // 用户点掉一个之后剩下那几个不会跳位置。
  const DEFAULT_ENGINE_IDS = TRANS_ENGINES.slice(0, 4).map((e) => e.id)
  const onSet = new Set(
    (Array.isArray(engines) && engines.length ? engines : DEFAULT_ENGINE_IDS).filter((id) =>
      TRANS_ENGINES.some((e) => e.id === id)
    )
  )
  const enabledIds = TRANS_ENGINES.filter((e) => onSet.has(e.id)).map((e) => e.id)
  const toggle = (id: string) => {
    const next = onSet.has(id) ? enabledIds.filter((x) => x !== id) : [...enabledIds, id]
    // 前端也守住"至少一个"：全关的后端会自动归回全开，那和用户点下去的结果相反，更迷惑。
    if (!next.length) return
    onEngines(next)
  }

  const runTest = async (txt = testTxt) => {
    const q = txt.trim()
    if (!q) return
    setTesting(true)
    try {
      const res = await fetch('/api/translate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
        body: JSON.stringify({ text: q, to: targetLang }),
      })
      const data = await res.json()
      if (data && data.ok) {
        setResults(data.results || [])
      } else {
        setResults([])
      }
      setSkipped(Array.isArray(data?.skipped) ? data.skipped : [])
      setProxy(typeof data?.proxy === 'string' ? data.proxy : '')
      setBypass(typeof data?.proxy_bypass === 'string' ? data.proxy_bypass : '')
    } catch {
      setResults([])
      setSkipped([])
      setProxy('')
      setBypass('')
    } finally {
      setTesting(false)
    }
  }

  return (
    <>
      <div className="pt-1 text-[13px] uppercase tracking-wide text-sub">{t('nav_translate')}</div>
      <div className="pt-2 text-[13px] leading-6 text-sub">{t('trans_desc')}</div>
      {/* 第 295 项：Google 那家要过代理才通，先说清楚"代理从哪来"，省得又以为只有一家能翻 */}
      <div className="pt-1 text-[12px] leading-5 text-sub/70">{t('trans_proxy_tip')}</div>

      <div className="mt-5 space-y-4">
        {/* 默认目标语言 */}
        <div className="rounded-lg border border-line bg-card p-4">
          <div className="flex items-center justify-between">
            <div>
              <div className="text-[14px] font-medium text-ink">{t('trans_lang_target')}</div>
              <div className="text-[12.5px] text-sub mt-0.5">{t('trans_lang_target_tip')}</div>
            </div>
            <select
              value={targetLang || 'auto'}
              onChange={(e) => onTargetLang(e.target.value)}
              className="rounded-md border border-line bg-bg/50 px-3 py-1.5 text-[13px] text-ink outline-none focus:border-accent max-w-[190px]"
            >
              {transLangOptions().map((opt) => (
                <option key={opt.code} value={opt.code}>
                  {opt.code === 'auto' ? t('trans_lang_auto') : transLangLabel(opt.code, opt.label)}
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* 边打边译 */}
        <div className="rounded-lg border border-line bg-card p-4">
          <div className="flex items-center justify-between">
            <div>
              <div className="text-[14px] font-medium text-ink">{t('trans_live')}</div>
              <div className="text-[12.5px] text-sub mt-0.5">{t('trans_live_tip')}</div>
            </div>
            <button
              type="button"
              onClick={() => onLive(!live)}
              className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none ${
                live ? 'bg-accent' : 'bg-line'
              }`}
            >
              <span
                className={`pointer-events-none inline-block h-5 w-5 transform rounded-full bg-white shadow ring-0 transition duration-200 ease-in-out ${
                  live ? 'translate-x-5' : 'translate-x-0'
                }`}
              />
            </button>
          </div>
        </div>

        {/* 第 268 项：逐引擎开关。第 570 项：把「引擎网格」和「自带密钥」两块并成一块 ——
            点每行的「配置」就地展开连接地址 + 密钥 + 实际请求地址，不再有第二份重复列表。 */}
        <div className="rounded-lg border border-line bg-card p-4">
          <div className="text-[14px] font-medium text-ink">{t('trans_engines')}</div>
          <div className="text-[12.5px] text-sub mt-0.5 leading-5">{t('trans_engines_tip')}</div>
          <div className="mt-3 space-y-1.5 text-[12.5px]">
            {TRANS_ENGINES.map((e) => {
              const on = onSet.has(e.id)
              const isLast = on && enabledIds.length === 1
              const nm = t(e.nameKey)
              const form = BYOK_FORMS.find((f) => f.id === e.id)
              const keyReady = !!byokReady?.[e.id]
              const open = !!byokPanels[e.id]
              const spec = byokSpecs[e.id]
              const draft = byokDraft[e.id] || {}
              const mask = byokMasked?.[e.id] || {}
              const st = byokTest[e.id]
              const busy = !!st?.busy
              // 第 570 项：能不能点「测试连接」按这家**必填项**判断（必填项都在才允许），
              // 只填了模型名或地址时不该给一个注定返回 empty 的按钮。
              const requiredOk = !!form && (spec?.required || []).every(
                (k) => !!(draft[k] || mask[k])
              )
              const canTest = keyReady || requiredOk
              const preview = form
                ? byokPreviewUrl(e.id, spec, draft.base || '', mask.base || '', draft.key || '')
                : ''
              return (
                <div
                  key={e.id}
                  className={`rounded-md border transition-colors ${
                    open
                      ? 'border-accent/40 bg-bg/30'
                      : on
                        ? 'border-line/60 bg-bg/20'
                        : 'border-line/40 bg-bg/10'
                  }`}
                >
                  <div className="flex items-center gap-2 px-2 py-1.5">
                    <button
                      type="button"
                      onClick={() => toggle(e.id)}
                      disabled={isLast}
                      aria-pressed={on}
                      aria-label={`${nm} ${on ? 'on' : 'off'}`}
                      title={isLast ? t('trans_engines_tip') : nm}
                      className={`flex min-w-0 flex-1 items-center gap-2 text-left ${
                        isLast ? 'cursor-default' : 'cursor-pointer'
                      }`}
                    >
                      <span className={`w-2 h-2 shrink-0 rounded-full ${on ? 'bg-emerald-500' : 'bg-line'}`} />
                      <span className={`shrink-0 font-medium ${on ? 'text-ink' : 'text-sub'}`}>{nm}</span>
                      {form ? (
                        <span
                          className={`shrink-0 rounded border px-1 py-0.5 text-[10px] leading-none ${
                            keyReady
                              ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                              : 'border-amber-300 bg-amber-50 text-amber-700'
                          }`}
                          title={keyReady ? t('trans_key_ok') : t('trans_key_missing')}
                        >
                          {keyReady ? t('trans_key_ok') : t('trans_key_missing')}
                        </span>
                      ) : null}
                      {!form && (
                        <span className={`ml-auto truncate text-[11px] ${on ? 'text-sub' : 'text-sub/60'}`}>
                          {t(e.noteKey)}
                        </span>
                      )}
                    </button>
                    {form && (
                      <button
                        type="button"
                        onClick={() => setByokPanels((prev) => ({ ...prev, [e.id]: !prev[e.id] }))}
                        aria-expanded={open}
                        aria-label={`${nm} ${open ? t('te_cfg_hide') : t('te_cfg')}`}
                        className={`shrink-0 rounded border px-1.5 py-0.5 text-[11px] cursor-pointer transition-colors ${
                          open ? 'border-accent/50 text-accent' : 'border-line/60 text-sub hover:text-ink'
                        }`}
                      >
                        {open ? t('te_cfg_hide') : t('te_cfg')} {open ? '▴' : '▾'}
                      </button>
                    )}
                    <button
                      type="button"
                      role="switch"
                      aria-checked={on}
                      onClick={() => toggle(e.id)}
                      disabled={isLast}
                      aria-label={`${nm} switch`}
                      className={`relative inline-flex h-4 w-7 shrink-0 items-center rounded-full transition-colors ${
                        isLast ? 'cursor-default' : 'cursor-pointer'
                      } ${on ? 'bg-accent' : 'bg-line'}`}
                    >
                      <span
                        className={`absolute top-0.5 h-3 w-3 rounded-full bg-white transition-all ${
                          on ? 'left-[14px]' : 'left-0.5'
                        }`}
                      />
                    </button>
                  </div>
                  {form && open && (
                    <div className="border-t border-line/50 px-2.5 pb-2.5 pt-2">
                      {/* 第 570 项：先讲清这家要什么、去哪儿拿，再给连接地址 */}
                      <div className="flex flex-wrap items-center gap-x-3 gap-y-0.5 text-[11px] leading-5 text-sub/65">
                        <span>{t(form.hintKey)}</span>
                        <button
                          type="button"
                          onClick={() => openByokGuide(e.id, 'keys')}
                          className="ml-auto text-accent hover:underline cursor-pointer"
                        >
                          ↗ {t('byok_get_key')}
                        </button>
                        <button
                          type="button"
                          onClick={() => openByokGuide(e.id, 'docs')}
                          className="text-accent hover:underline cursor-pointer"
                        >
                          ↗ {t('byok_docs')}
                        </button>
                      </div>
                      <div className="mt-1.5 flex flex-wrap items-center gap-2">
                        <input
                          type="text"
                          value={draft.base ?? ''}
                          onChange={(ev) => {
                            setByokDraft((prev) => ({
                              ...prev,
                              [e.id]: { ...(prev[e.id] || {}), base: ev.target.value },
                            }))
                            setByokTest((prev) => {
                              if (!prev[e.id]) return prev
                              const next = { ...prev }
                              delete next[e.id]
                              return next
                            })
                          }}
                          placeholder={mask.base ? mask.base : `${t('te_field_base')} · ${t('te_base_ph')}`}
                          aria-label={`${nm} ${t('te_field_base')}`}
                          className="min-w-[200px] flex-1 rounded-md border border-line bg-bg/50 px-2.5 py-1.5 text-[12px] text-ink outline-none focus:border-accent"
                        />
                        <span className="text-[11px] leading-5 text-sub/55">
                          {t('te_base_default')} {spec?.base_default || '—'}
                        </span>
                      </div>
                      <div className="mt-1 text-[11px] leading-5 text-sub/55">{t('te_base_tip')}</div>
                      <div className="mt-1.5 flex flex-wrap items-center gap-2">
                        {form.fields.map((fd) => (
                          <input
                            key={fd.k}
                            type="password"
                            value={draft[fd.k] ?? ''}
                            onChange={(ev) => {
                              setByokDraft((prev) => ({
                                ...prev,
                                [e.id]: { ...(prev[e.id] || {}), [fd.k]: ev.target.value },
                              }))
                              setByokTest((prev) => {
                                if (!prev[e.id]) return prev
                                const next = { ...prev }
                                delete next[e.id]
                                return next
                              })
                            }}
                            placeholder={
                              mask[fd.k]
                                ? `${t('trans_byok_placeholder')} ${mask[fd.k]}`
                                : fd.def
                                  ? `${t(fd.labelKey)} · ${fd.def}`
                                  : t(fd.labelKey)
                            }
                            aria-label={`${nm} ${t(fd.labelKey)}`}
                            className="min-w-[150px] flex-1 rounded-md border border-line bg-bg/50 px-2.5 py-1.5 text-[12px] text-ink outline-none focus:border-accent"
                          />
                        ))}
                      </div>
                      {/* 第 570 项：把「这次真会打的地址」摆出来 —— 地址错和密钥错能一眼分开 */}
                      <div className="mt-1.5 break-all rounded bg-bg/40 px-2 py-1 text-[11px] leading-5 text-sub/75">
                        {t('te_req_line').replace('{url}', preview || '—')}
                      </div>
                      <div className="mt-1.5 flex flex-wrap items-center gap-2">
                        <button
                          type="button"
                          onClick={() => testByok(e.id)}
                          disabled={busy || saveBusy === e.id || !canTest}
                          className="flex items-center gap-1.5 px-3 py-1.5 text-[12.5px] font-medium rounded-md border border-line/70 bg-bg/40 text-ink hover:bg-bg/60 disabled:opacity-50 disabled:cursor-default transition-colors cursor-pointer"
                        >
                          {busy && (
                            <span className="inline-block h-3 w-3 animate-spin rounded-full border-2 border-ink/20 border-t-ink" />
                          )}
                          <span>{busy ? t('byok_testing') : t('byok_test')}</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => saveByok(e.id, false)}
                          disabled={saveBusy === e.id}
                          className="px-3 py-1.5 text-[12.5px] font-medium bg-accent text-white rounded-md hover:opacity-90 disabled:opacity-50 transition-opacity cursor-pointer"
                        >
                          {saveBusy === e.id ? '…' : t('trans_byok_save')}
                        </button>
                        {keyReady && (
                          <button
                            type="button"
                            onClick={() => saveByok(e.id, true)}
                            className="px-2.5 py-1.5 text-[12px] text-sub hover:text-ink rounded-md border border-line/60 cursor-pointer"
                          >
                            {t('trans_byok_clear')}
                          </button>
                        )}
                      </div>
                      {st && !st.busy && (
                        <div
                          aria-live="polite"
                          className={`mt-1.5 text-[11.5px] leading-5 break-words ${
                            st.ok ? 'text-emerald-600' : 'text-rose-600'
                          }`}
                        >
                          {st.ok ? (
                            <span>
                              ✓ {t('byok_test_ok')}
                              {typeof st.ms === 'number' ? ` · ${st.ms} ms` : ''}
                              {st.detail ? ` · ${st.detail}` : ''}
                            </span>
                          ) : (
                            <span>
                              ✕ {t('byok_test_fail')} · {byokErrText(st)}
                            </span>
                          )}
                          {st.url ? (
                            <span className="mt-0.5 block text-[10.5px] leading-4 text-sub/60 break-all">
                              POST {st.url}
                            </span>
                          ) : null}
                        </div>
                      )}
                      <div className="mt-1 text-[10.5px] leading-4 text-sub/50">{t('byok_test_note')}</div>
                    </div>
                  )}
                </div>
              )
            })}
          </div>
          <div className="mt-2.5 text-[11.5px] leading-5 text-sub/65">{t('trans_byok_tip')}</div>
        </div>

        {/* 实时翻译测试卡片 */}
        <div className="rounded-lg border border-line bg-card p-4">
          <div className="text-[14px] font-medium text-ink mb-1">{t('trans_test_box')}</div>
          <div className="flex items-center gap-2 mt-2">
            <input
              type="text"
              value={testTxt}
              onChange={(e) => setTestTxt(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault()
                  runTest()
                }
              }}
              placeholder={t('trans_test_placeholder')}
              className="flex-1 rounded-md border border-line bg-bg/50 px-3 py-1.5 text-[13px] text-ink outline-none focus:border-accent"
            />
            <button
              type="button"
              onClick={() => runTest()}
              disabled={testing || !testTxt.trim()}
              className="px-3.5 py-1.5 text-[12.5px] font-medium bg-accent text-white rounded-md hover:opacity-90 disabled:opacity-50 transition-opacity flex items-center gap-1.5 cursor-pointer"
            >
              {testing && <span className="inline-block h-3 w-3 animate-spin rounded-full border-2 border-white/30 border-t-white" />}
              <span>{t('trans_btn_run')}</span>
            </button>
          </div>

          {results.length > 0 && (
            <div className="mt-3 space-y-2 max-h-48 overflow-y-auto">
              {results.map((r, i) => (
                <div key={i} className="p-2.5 rounded border border-line/70 bg-bg/40 text-[12.5px]">
                  <div className="flex items-center justify-between text-[11px] text-accent font-semibold mb-1">
                    <span>{engineLabel(r)}</span>
                    {r.extra && <span className="text-sub font-normal">{extraLabel(r)}</span>}
                  </div>
                  <div className="text-ink">{r.text}</div>
                </div>
              ))}
            </div>
          )}
          {skipped.length > 0 && (
            <div className="mt-2 text-[11.5px] leading-5 text-sub/80">
              {t('trans_skipped')}{' '}
              {skipped
                .map((s) => {
                  const name = engineLabel({ engine: s.engine, engine_id: s.engine })
                  const why = whyLabel(s)
                  return why ? `${name}（${why}）` : name
                })
                .join(' · ')}
            </div>
          )}
          {/* 第 295 项：Google 那家要靠代理才通，当前代理写清楚，省得又去猜"为什么只有一家" */}
          {results.length > 0 && (
            <div className="mt-1 text-[11px] leading-5 text-sub/60">
              {proxy ? t('trans_proxy_on').replace('{v}', proxy) : t('trans_proxy_off')}
            </div>
          )}
          {/* 第 341 项：代理端口连不上、后端已自动改直连，明说一句 */}
          {bypass && (
            <div className="mt-1 text-[11px] leading-5 text-amber-600/80 dark:text-amber-400/80">
              {t('trans_bypass')}
            </div>
          )}
        </div>
      </div>
    </>
  )
}


/* 第 541 项：网络搜索引擎行首放真图标。
   图片是打包前抓下来的品牌 favicon（`web/public/se/*.png`，32×32，共 12 个），
   跟着 dist 一起进安装包，运行时零联网 —— 不能在设置页去拉 favicon 服务。
   认不出的域名（用户自己加的引擎）落成「首字母色块」；img 万一加载失败，
   onError 把自己藏起来，底下那块色块就露出来，不会留一个破图图标。 */
const ENGINE_ICONS: [string, string][] = [
  ['baidu.com', 'baidu'],
  ['taobao.com', 'taobao'],
  ['douyin.com', 'douyin'],
  ['xiaohongshu.com', 'xiaohongshu'],
  ['bilibili.com', 'bilibili'],
  ['google.com', 'google'],
  ['youtube.com', 'youtube'],
  ['tiktok.com', 'tiktok'],
  ['bing.com', 'bing'],
  ['yandex.com', 'yandex'],
  ['wikipedia.org', 'wikipedia'],
  ['github.com', 'github'],
]

/** 按域名查图标文件（`zh.wikipedia.org` / `search.bilibili.com` 这类子域也算）。 */
function engineIcon(url: string): string {
  let host = ''
  try {
    host = new URL(url).hostname.toLowerCase()
  } catch {
    return ''
  }
  if (!host) return ''
  for (const [dom, file] of ENGINE_ICONS) {
    if (host === dom || host.endsWith('.' + dom)) return file
  }
  return ''
}

const BADGE_COLORS = ['#3b82f6', '#ef4444', '#f59e0b', '#10b981', '#8b5cf6', '#ec4899', '#0ea5e9', '#f97316']

/** 同一条引擎每次进来颜色要一样，所以按标题取散列，不用随机数。 */
function badgeColor(title: string): string {
  let h = 0
  for (let i = 0; i < title.length; i += 1) h = (h * 31 + title.charCodeAt(i)) % 997
  return BADGE_COLORS[h % BADGE_COLORS.length]
}

/* 第 203 项：网络搜索。关键字 + 空格切换引擎，回车由后端用系统浏览器打开。
   引擎表只存在本机 settings.json，默认一条都不联网，只有用户主动回车才打开。 */
export function WebSearchSection({
  engines, defaults, onChange,
}: {
  engines: { key: string; title: string; url: string; enabled?: boolean }[]
  /** 第 270 项：后端下发的出厂默认表，用来补回被删掉的内置引擎 */
  defaults?: { key: string; title: string; url: string; enabled?: boolean }[]
  onChange: (v: { key: string; title: string; url: string; enabled?: boolean }[]) => void
}) {
  const cls = 'rounded-md border border-line bg-card px-3 py-2.5 text-[13px]'
  // 第 304 项：鼠标移到演示图上才挂载 GIF（挂载即从第一帧开始，GIF 也不会在后台空转）
  const [demo, setDemo] = useState(false)
  // 第 424 项：演示图点击放大；放大后播放 GIF，Esc / 点遮罩关闭
  const [demoZoom, setDemoZoom] = useState(false)
  useEffect(() => {
    if (!demoZoom) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setDemoZoom(false)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [demoZoom])
  // 第 547 项：手风琴 —— 一次只展开一行，点别的行就自动收起上一行
  const [openRow, setOpenRow] = useState<number | null>(null)
  const upd = (i: number, field: string, val: string | boolean) => {
    const next = engines.map((e, j) => (j === i ? { ...e, [field]: val } : e))
    onChange(next)
  }
  // 第 270 项：删掉的内置引擎能一键补回 —— 普通用户不会为了补一个 Bing 去手填
  // 关键字 / 标题 / 网址模板三栏。只补缺的，不动自定义条目与勾选状态。
  const missing = missingDefaultEngines(engines, defaults)
  return (
    <>
      {/* 第 304 项：用户「这些字应该要打一些，不然都看不清」——
          标题从 13px 灰字提到 16px 加粗正文色，说明从 text-sub 提到 text-ink/75，
          另在右侧放一张悬停才开演的演示图（GIF 体积 25KB，挂载即从第一帧播）。 */}
      <div className="flex items-start justify-between gap-5 pt-1">
        <div className="min-w-0">
          <div className="text-[16px] font-semibold text-ink">{t('web_search')}</div>
          <div className="mt-1.5 text-[13px] leading-6 text-ink/75">{t('web_search_hint')}</div>
          {/* 第 310 项：列表按「国内常用 → 国外常用」排好，这里把分组说清楚 */}
          <div className="mt-1 text-[12.5px] leading-5 text-sub/80">{t('web_search_order_tip')}</div>
        </div>
        <button
          type="button"
          className="relative w-[240px] shrink-0 cursor-zoom-in overflow-hidden rounded-lg border border-line bg-card/60 text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent/60"
          onMouseEnter={() => setDemo(true)}
          onMouseLeave={() => setDemo(false)}
          onFocus={() => setDemo(true)}
          onBlur={() => setDemo(false)}
          onClick={() => setDemoZoom(true)}
          title={t('web_demo_hint')}
          aria-label={`${t('web_demo_alt')} · ${t('web_demo_hint')}`}
          data-act="websearch-demo"
        >
          {demo ? (
            <img
              src="/web/websearch-demo.gif"
              alt={t('web_demo_alt')}
              width={640}
              height={300}
              className="block w-full"
            />
          ) : (
            <div className="relative">
              <img src="/web/websearch-demo.png" alt="" width={640} height={300} className="block w-full opacity-70" />
              <span className="absolute inset-0 grid place-items-center bg-black/10">
                <span className="flex items-center gap-1.5 rounded-full bg-black/55 px-3 py-1 text-[12px] text-white">
                  ▶ {t('web_demo_hint')}
                </span>
              </span>
            </div>
          )}
        </button>
      </div>
      {demoZoom && createPortal(
        <div
          className="fixed inset-x-0 bottom-0 z-[80] grid place-items-center bg-black/80 p-6"
          style={{ top: 'var(--sb-title, 0px)' }}
          onClick={() => setDemoZoom(false)}
          title={t('donate_close')}
        >
          <button
            type="button"
            onClick={() => setDemoZoom(false)}
            aria-label={t('close')}
            className="absolute right-5 top-5 grid h-9 w-9 place-items-center rounded-full bg-white/15 text-[20px] leading-none text-white hover:bg-white/25"
          >
            ×
          </button>
          <img
            src="/web/websearch-demo.gif"
            alt={t('web_demo_alt')}
            width={640}
            height={300}
            onClick={(e) => e.stopPropagation()}
            style={{ width: 'min(92vw, 183vh, 1100px)' }}
            className="block h-auto rounded-lg bg-white shadow-2xl"
          />
        </div>,
        document.body,
      )}
      {/* 第 547 项：12 行 × 4 个输入框铺满一屏，用户说「太拥挤」。改成一行一个引擎的
          紧凑清单：默认只露 图标 + 关键字 + 标题，点哪行就在它下面展开这一行的编辑
          （一次只开一行，手风琴）。勾选和删除留在行尾，且不触发展开。 */}
      <div className="mt-2 flex items-center justify-between gap-3 text-[12px] text-sub/75">
        <span>{t('web_search_row_hint')}</span>
        <span className="tabular-nums">{engines.length}</span>
      </div>
      <div className="mt-1.5 space-y-1.5">
        {engines.map((e, i) => {
          const open = openRow === i
          const icon = engineIcon(e.url)
          const letter = (e.title || e.key || '?').trim().slice(0, 1).toUpperCase() || '?'
          // 标题没填时拿网址的域名顶上，总比一行空白强
          let host = ''
          try {
            host = new URL(e.url.replace('{query}', 'x')).hostname.replace(/^www\./, '')
          } catch {
            host = ''
          }
          return (
            <div
              key={i}
              className={`overflow-hidden rounded-lg border transition-colors ${
                open ? 'border-accent/45 bg-card/70' : 'border-line/60 bg-card/40'
              }`}
            >
              <div
                role="button"
                tabIndex={0}
                aria-expanded={open}
                onClick={() => setOpenRow(open ? null : i)}
                onKeyDown={(ev) => {
                  if (ev.key === 'Enter' || ev.key === ' ') {
                    ev.preventDefault()
                    setOpenRow(open ? null : i)
                  }
                }}
                className="flex cursor-pointer items-center gap-2.5 px-3 py-1.5 hover:bg-card/70 focus:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent/50"
              >
                <span
                  className="relative h-[18px] w-[18px] shrink-0 overflow-hidden rounded-[4px]"
                  title={e.title || e.key}
                  aria-hidden="true"
                >
                  <span
                    className="absolute inset-0 grid place-items-center text-[10px] font-semibold leading-none text-white"
                    style={{ background: badgeColor(e.title || e.key || '?') }}
                  >
                    {letter}
                  </span>
                  {icon && (
                    <img
                      src={`/web/se/${icon}.png`}
                      alt=""
                      width={18}
                      height={18}
                      className="absolute inset-0 h-full w-full bg-white object-contain"
                      onError={(ev) => {
                        ev.currentTarget.style.display = 'none'
                      }}
                    />
                  )}
                </span>
                <span
                  className={`w-[52px] shrink-0 truncate rounded bg-bg px-1.5 py-[1px] text-center font-mono text-[11.5px] ${
                    e.key ? 'text-sub' : 'text-sub/45'
                  }`}
                  title={e.key || t('web_search_key')}
                >
                  {e.key || '—'}
                </span>
                <span
                  className={`min-w-0 flex-1 truncate text-[13.5px] ${
                    e.enabled === false ? 'text-sub/55 line-through' : 'text-ink'
                  }`}
                >
                  {e.title || host || t('web_search_untitled')}
                </span>
                {host && e.title && (
                  <span className="hidden min-w-0 max-w-[34%] shrink-0 truncate text-[12px] text-sub/60 sm:block">
                    {host}
                  </span>
                )}
                <input
                  type="checkbox"
                  className="h-4 w-4 shrink-0 accent-accent"
                  checked={e.enabled !== false}
                  title={t('web_search_enable')}
                  aria-label={`${t('web_search_enable')} · ${e.title || e.key || i + 1}`}
                  onClick={(ev) => ev.stopPropagation()}
                  onChange={(ev) => upd(i, 'enabled', ev.target.checked)}
                />
                <button
                  type="button"
                  className="shrink-0 px-1.5 text-[16px] leading-none text-sub hover:text-ink"
                  title={t('web_search_del')}
                  aria-label={`${t('web_search_del')} · ${e.title || e.key || i + 1}`}
                  onClick={(ev) => {
                    ev.stopPropagation()
                    setOpenRow(null)
                    onChange(engines.filter((_, j) => j !== i))
                  }}
                >
                  ×
                </button>
                <span
                  className={`shrink-0 text-[10px] leading-none text-sub/60 transition-transform ${
                    open ? 'rotate-180' : ''
                  }`}
                  aria-hidden="true"
                >
                  ▾
                </span>
              </div>
              {open && (
                <div className="grid gap-2.5 border-t border-line/50 px-3 py-3">
                  <label className="grid gap-1">
                    <span className="text-[12px] text-sub">{t('web_search_key')}</span>
                    <input
                      className={`${cls} w-40 font-mono`}
                      value={e.key}
                      placeholder="b"
                      onChange={(ev) => upd(i, 'key', ev.target.value)}
                    />
                  </label>
                  <label className="grid gap-1">
                    <span className="text-[12px] text-sub">{t('web_search_title')}</span>
                    <input
                      className={`${cls} w-full max-w-[360px]`}
                      value={e.title}
                      placeholder="Baidu"
                      onChange={(ev) => upd(i, 'title', ev.target.value)}
                    />
                  </label>
                  <label className="grid gap-1">
                    <span className="text-[12px] text-sub">{t('web_search_url')}</span>
                    <input
                      className={`${cls} w-full font-mono`}
                      value={e.url}
                      placeholder="https://example.com/s?q={query}"
                      spellCheck={false}
                      onChange={(ev) => upd(i, 'url', ev.target.value)}
                    />
                  </label>
                </div>
              )}
            </div>
          )
        })}
      </div>
      <div className="mt-3 flex items-center gap-2">
        <button className="rounded-md border border-line px-3 py-2 text-[13px] text-sub hover:text-ink"
          onClick={() => {
            onChange([...engines, { key: '', title: '', url: '', enabled: true }])
            // 第 547 项：新增的那行直接展开 —— 加完不用再点一次才看得见输入框
            setOpenRow(engines.length)
          }}>
          + {t('web_search_add')}
        </button>
        <button
          className={`rounded-md border border-line px-3 py-2 text-[13px] ${
            missing.length ? 'text-sub hover:text-ink' : 'cursor-default text-sub/40'
          }`}
          title={missing.length ? t('web_search_restore_tip') : t('web_search_restore_none')}
          onClick={() => {
            const r = restoreDefaultEngines(engines, defaults)
            if (r.added) onChange(r.list)
          }}>
          {missing.length
            ? t('web_search_restore_n').replace('{n}', String(missing.length))
            : t('web_search_restore')}
        </button>
      </div>
      {/* 删过内置引擎时明说一句，否则用户不知道自己少了什么 */}
      {missing.length > 0 && (
        <div className="mt-1.5 text-[12.5px] text-sub/80">
          {t('web_search_restore_tip')}
        </div>
      )}
    </>
  )
}

/* 第 358 项：设置「使用帮助」页的分段渲染（原来 HelpModal 里的 Section 搬出来）。
   和热键页共用同一份 kbd 样式，视觉上两页看起来是一套东西。 */
/* 设置里的开关：常规设置与「关于 → 匿名使用统计」共用同一套外观。 */
function Toggle({ on, onClick, label, disabled }: { on: boolean; onClick: () => void; label: string; disabled?: boolean }) {
  return (
    <button
      role="switch"
      aria-checked={on}
      aria-label={label}
      disabled={disabled}
      onClick={onClick}
      className={`relative h-6 w-11 shrink-0 rounded-full transition-colors ${on ? 'bg-accent' : 'bg-line'} ${disabled ? 'cursor-default opacity-50' : ''}`}
    >
      <span
        className={`absolute top-[3px] h-[18px] w-[18px] rounded-full bg-white transition-all ${on ? 'left-[23px]' : 'left-[3px]'}`}
      />
    </button>
  )
}

export function SettingsDrawer({ open, onClose, palette, onPalette, wall, onWall, wallOn, onRefreshed, onPickSearch, currentQ, onOpenOcr, ocrRunning, onOpenSupport, startSec, onSettings, onOpenWhy, onReplayTour, isMac = false }: Props) {
  const [s, setS] = useState<Settings>({ hotkey: true, theme: 'auto', lang: 'zh' })
  /* 第 415 项：设置 GET 还没回来时用户就点了按钮，晚到的整包 setS 会把刚点的
     22px 覆盖回旧值。记一下「用户已经动过」，回来时只补没动过的键。 */
  const sTouched = useRef(false)
  const [auto, setAuto] = useState(false)
  const [autoSource, setAutoSource] = useState<'run' | 'admin' | ''>('')
  const [autoBusy, setAutoBusy] = useState(false)
  const [macAuto, setMacAuto] = useState(false)
  const [macAutoBusy, setMacAutoBusy] = useState(false)
  useEffect(() => {
    if (!isMac) return
    const bridge = (window as unknown as {
      pywebview?: { api?: { get_autostart?: () => Promise<{ on?: boolean }> } }
    }).pywebview?.api
    void bridge?.get_autostart?.().then((r) => setMacAuto(!!r?.on)).catch(() => {})
  }, [isMac])
  /* 第 573 项：开机启动是「普通 Run 键 + 管理员计划任务」的总状态。
     以前常规页只看 Run 键，计划任务接管后就显示成未勾选，用户会去补勾，
     结果登录时多一条普通启动项。这里统一读 /api/autostart 的合并结果，
     关的时候后端会连计划任务一起删，不留下「关了还启动」。 */
  const applyAutostart = (r: { on?: boolean; source?: string }) => {
    setAuto(!!r.on)
    setAutoSource(r.source === 'admin' ? 'admin' : r.source === 'run' ? 'run' : '')
  }
  const loadAutostart = () =>
    getAutostart().then(applyAutostart).catch(() => {})
  const toggleAutostart = async () => {
    if (autoBusy) return
    const next = !auto
    setAutoBusy(true)
    setAuto(next)
    try {
      const r = await setAutostart(next)
      applyAutostart(r)
      if (r.ok === false) {
        await loadAutostart()
        return
      }
      // 计划任务删除/安装可能走 UAC，HTTP 先返回 pending；再轮询到真实状态。
      if (r.pending || !!r.on !== next) {
        for (let i = 0; i < 20; i++) {
          await new Promise((resolve) => setTimeout(resolve, 1000))
          const st = await getAutostart()
          applyAutostart(st)
          if (!!st.on === next) break
        }
      }
    } catch {
      await loadAutostart()
    } finally {
      setAutoBusy(false)
    }
  }
  /* 第 454 项：自定义唤出键 —— 点「自定义」进入录制态，按下组合键就保存。
     录制态用 window 捕获阶段的 keydown，避免被搜索框之类先吃掉。 */
  const [hkCap, setHkCap] = useState(false)
  const [hkTarget, setHkTarget] = useState<'summon' | 'detail' | 'snip'>('summon')
  const [hkPrev, setHkPrev] = useState('')
  const [hkMsg, setHkMsg] = useState<{ ok: boolean; text: string } | null>(null)
  /* P6i：macOS 辅助功能状态。启动时 trusted 常是 false，用户去系统设置勾上后
     必须能立刻变绿，否则他会以为双击永远坏了。pywebview 桥直接读原生状态。 */
  type MacHkStatus = {
    trusted?: boolean
    monitor?: boolean
    polling?: boolean
    foreign?: boolean
    owner?: { pid?: number; kind?: string; port?: number | null } | null
  }
  const [hkStatus, setHkStatus] = useState<MacHkStatus | null>(null)
  const applyHkStatus = (st: MacHkStatus | null | undefined) => {
    if (!st) return
    setHkStatus({
      trusted: !!st.trusted,
      monitor: !!st.monitor,
      polling: !!st.polling,
      foreign: !!st.foreign,
      owner: st.owner || null,
    })
  }
  useEffect(() => {
    if (!open || !isMac) return
    let stopped = false
    const read = async () => {
      try {
        const api = (window as unknown as {
          pywebview?: { api?: { hotkey_status?: () => Promise<MacHkStatus> } }
        }).pywebview?.api
        const st = await api?.hotkey_status?.()
        if (!stopped && st) applyHkStatus(st)
      } catch { /* 浏览器预览没有桥 */ }
    }
    void read()
    const timer = window.setInterval(read, 3000)
    return () => { stopped = true; window.clearInterval(timer) }
  }, [open, isMac])
  const [stats, setStats] = useState<Stats>({ files: 0, docs: 0 })
  const [cfg, setCfg] = useState<ConfigInfo | null>(null)
  /* 第 494 项：匿名使用统计（默认关闭）。状态在打开设置时拉一次，
     开关立刻写后端；预览按需拉，避免把将要发送的 JSON 一直放在内存里。 */
  const [usage, setUsage] = useState<UsageStatus | null>(null)
  const [usageBusy, setUsageBusy] = useState(false)
  const [usageShow, setUsageShow] = useState(false)
  const [usageText, setUsageText] = useState('')
  const [usageMsg, setUsageMsg] = useState('')
  /* 第 506 项：命令页勾选框是真的能关的 —— 关掉后主窗同一关键字退回普通搜索。 */
  const [cmdOff, setCmdOff] = useState<Set<string>>(() => disabledCommands())
  const [scopeOpen, setScopeOpen] = useState(false)
  /** 范围编辑态：以前这块只读，用户发现范围不对只能去旧界面改 */
  const [editing, setEditing] = useState(false)
  const [eDirs, setEDirs] = useState<string[]>([])
  const [eExcl, setEExcl] = useState<string[]>([])
  /* 第 565 项之后用户追加要求：「修改应该也要能修改索引范围，而不只是能修改排除范围」。
     所以编辑态多一个「索引全部固定盘 / 只索引指定文件夹」的选择，跟着 beginEdit 一起初始化。 */
  const [eMode, setEMode] = useState<'auto' | 'list'>('auto')
  const [dirIn, setDirIn] = useState('')
  const [netIn, setNetIn] = useState('')
  // 第 294 项（C）：只读态的「添加网络位置」按钮要能把焦点直接落到那个输入框，
  // 不然用户点完还得自己在两排输入框里找哪个是网络用的。
  const netRef = useRef<HTMLInputElement | null>(null)
  const [exclIn, setExclIn] = useState('')
  const [saving, setSaving] = useState(false)
  const [cacheBusy, setCacheBusy] = useState(false)
  const [cacheMsg, setCacheMsg] = useState('')
  const [diagShow, setDiagShow] = useState(false)
  const [diagBusy, setDiagBusy] = useState(false)
  const [diagItems, setDiagItems] = useState<PreviewDiag[]>([])
  const [diagMeta, setDiagMeta] = useState({ count: 0, concurrency: 2, active: 0, peak: 0 })
  const [resetBusy, setResetBusy] = useState(false)
  /** 第 511 项：保存设置失败的原因（原来静默吞掉，用户只会觉得「点了没反应」） */
  const [saveErr, setSaveErr] = useState('')
  const [manualOpen, setManualOpen] = useState(false)
  useEffect(() => {
    if (!manualOpen) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setManualOpen(false)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [manualOpen])
  const [scopeMsg, setScopeMsg] = useState<{ ok: boolean; text: string } | null>(null)
  // 第 294 项（E）：保存只写 scope.json，索引本身不会动；这里做「保存后一键按新范围更新」，
  // 免得用户看到「已保存」却不知道要再去维护区点一次，也免得以为加进去就能搜到。
  const [upd, setUpd] = useState<{ busy: boolean; done: number; total: number; finished: boolean } | null>(null)
  const updTimer = useRef<number | null>(null)
  // 第 207 项：当前所在的分类页；每次打开抽屉都回到「常规设置」
  const [sec, setSec] = useState<SecId>('general')
  /* 第 522 项：设置页搜索框。14 个分区、几百个选项，找「行高」这种只能一节节点，
     所以按 SET_KEYS（分区 -> 该分区出现过的文案键）把关键词落到具体分节：
     导航栏变成结果列表，点一条切过去，并把命中那一行滚到中间闪一下。 */
  const [sq, setSq] = useState('')
  const [flash, setFlash] = useState<{ id: SecId; label: string; n: number } | null>(null)
  /* 第 544 项：文件搜索页原来把 8 个区块串成一屏 —— 索引范围卡里还塞着 19 类文件表
     和 USN 权限块，首屏要滚三屏，用户原话「太丑了」。照归一「外观」页的做法改成
     页内分层：顶部一条分段栏，一次只铺一层，每层的东西一屏能看完。 */
  const [fsub, setFsub] = useState<'scope' | 'types' | 'search' | 'tools'>('scope')
  const bodyRef = useRef<HTMLDivElement | null>(null)

  /* 滚到命中的那一行并闪一下边框。只认最内层的纯文本节点（标题 span），
     再往上找一层的 Row 容器上色 —— 不碰业务 DOM 结构。
     两个坑：① 这个 effect 必须放在 `if (!open) return null` 之前，否则抽屉一开
     就比上一次渲染多跑一个 hook，React #310 直接把整页打成白屏；
     ② 不能用 requestAnimationFrame —— 窗口在后台时 WebView2 会把 rAF 掐掉，
     实测类名压根没加上（用户切回来也看不到闪）；effect 本身就在 commit 之后，
     直接查 DOM 即可。 */
  useEffect(() => {
    if (!flash) return
    const root = bodyRef.current
    if (!root) return
    const nodes = Array.from(root.querySelectorAll('span,div,label,b')) as HTMLElement[]
    const hit = nodes.find((e) => !e.children.length && (e.textContent || '').trim() === flash.label)
    if (!hit) return
    const box = hit.closest('div') || hit
    /* jsdom（单测环境）没有 scrollIntoView，真机 WebView2 有 —— 加个守卫，
       不然一条单测就能把设置页打挂。 */
    if (typeof hit.scrollIntoView === 'function') hit.scrollIntoView({ block: 'center', behavior: 'smooth' })
    box.classList.add('set-flash')
    const timer = window.setTimeout(() => box.classList.remove('set-flash'), 1600)
    return () => {
      window.clearTimeout(timer)
      box.classList.remove('set-flash')
    }
  }, [flash])
  // 第 216 项：抽屉头部条 = 第二个拖动把手（与标题栏同一套逻辑）
  const drag = useTitlebarDrag()

  const reloadCfg = () => getConfig().then(setCfg).catch(() => {})

  /* 第 414 项：预览诊断按需拉，不在每次打开设置都请求。 */
  const loadDiagList = () => {
    setDiagBusy(true)
    getPreviewDiagList(20)
      .then((r) => {
        setDiagItems(Array.isArray(r.items) ? r.items : [])
        setDiagMeta({
          count: r.count || 0,
          concurrency: r.concurrency || 2,
          active: r.active || 0,
          peak: r.peak || 0,
        })
      })
      .catch(() => setDiagItems([]))
      .finally(() => setDiagBusy(false))
  }

  useEffect(
    () => () => {
      if (updTimer.current) window.clearInterval(updTimer.current)
      updTimer.current = null
    },
    [],
  )

  useEffect(() => {
    if (!open) return
    sTouched.current = false
    getSettings()
      .then((r) => setS((cur) => {
        const theme = localStorage.getItem('sb_theme') || r.theme || 'auto'
        /* 界面字号（第 511 项起也落 settings.json）：打开设置时以后端为准，
           老配置里没有这个键才用 localStorage 兜底，否则刚选的档位会跳回 100%。 */
        const lz = Number(localStorage.getItem('sb_ui_zoom'))
        const base = {
          ...r,
          ui_zoom:
            typeof r.ui_zoom === 'number'
              ? r.ui_zoom
              : lz >= 80 && lz <= 200
                ? lz
                : 100,
        }
        /* 用户已经改过的键优先；没改过的仍用服务端最新值。 */
        return sTouched.current ? { ...base, ...cur, theme: cur.theme || theme } : { ...base, theme }
      }))
      .catch(() => {})
    void loadAutostart()
    getStats().then(setStats).catch(() => {})
    getUsage().then(setUsage).catch(() => {})
    // 索引范围：用户在设置里最想知道「到底扫了我哪些文件夹」，别只给一个总数
    getConfig().then(setCfg).catch(() => {})
    // 每次打开设置都退回只读 + 回到第一页，避免上次没保存的草稿/页面留在界面上
    setEditing(false)
    setScopeMsg(null)
    setCmdOff(disabledCommands())
    // 第 301 项：普通打开回「常规设置」；从「关于」入口进来直接落到关于分区。
    setSec(startSec || 'general')
  }, [open, startSec])

  // macOS 的「命令」页已开放（平台专属命令在页内过滤）；快搜窗设置页在 Mac
  // 同样开放：正文搜索与最近记录设置由共享的 /mini 页面直接读取，只有依赖
  // Windows 文件对话框/资源管理器钩子的「对话框自动弹出 / 文件夹直接打字」在页内隐藏。

  /* 第 454 项：录制组合键。纯修饰键先显示「Ctrl + …」，按到主键才提交；
     Esc 取消。校验只做前端能做的（至少 Ctrl/Alt/Win），冲突由后端注册结果说了算。 */
  useEffect(() => {
    if (!hkCap) return
    const keyName = (e: KeyboardEvent): string => {
      const k = e.key
      if (k === ' ' || k === 'Spacebar') return 'Space'
      if (k.length === 1) return /^[a-zA-Z0-9]$/.test(k) ? k.toUpperCase() : ''
      if (/^F([1-9]|1[0-9]|2[0-4])$/.test(k)) return k
      const m: Record<string, string> = {
        Escape: 'Esc', ArrowUp: 'Up', ArrowDown: 'Down',
        ArrowLeft: 'Left', ArrowRight: 'Right', Enter: 'Enter', Tab: 'Tab',
        Backspace: 'Backspace', Delete: 'Delete', Insert: 'Insert', Home: 'Home', End: 'End',
        PageUp: 'PageUp', PageDown: 'PageDown',
      }
      return m[k] || ''
    }
    const onKey = async (e: KeyboardEvent) => {
      e.preventDefault()
      e.stopPropagation()
      if (e.key === 'Escape') {
        setHkCap(false)
        setHkPrev('')
        return
      }
      const mods = [
        e.ctrlKey ? 'Ctrl' : '',
        e.altKey ? 'Alt' : '',
        e.shiftKey ? 'Shift' : '',
        e.metaKey ? 'Win' : '',
      ].filter(Boolean)
      const pure = ['Control', 'Shift', 'Alt', 'Meta'].includes(e.key)
      const name = pure ? '' : keyName(e)
      if (!name) {
        setHkPrev(mods.length ? mods.join(' + ') + ' + …' : '')
        return
      }
      if (!mods.some((m) => m === 'Ctrl' || m === 'Alt' || m === 'Win')) {
        setHkMsg({ ok: false, text: t('hotkey_need_mod') })
        return
      }
      const spec = 'chord:' + [...mods, name].join('+')
      setHkCap(false)
      setHkPrev('')
      if (hkTarget === 'snip') {
        // 第 456 项：动作快捷键只改这一条，其余保持原样
        const next = { ...(s.hotkey_actions || {}), [hkTarget]: spec }
        const r = await saveHotkeyActions(next)
        if (r.ok) {
          sTouched.current = true
          const saved = (r.settings?.hotkey_actions || next) as Record<string, string>
          setS((cur) => ({ ...cur, hotkey: true, hotkey_actions: saved }))
          onSettings?.({ hotkey: true, hotkey_actions: saved })
          setHkMsg({ ok: true, text: t('hotkey_saved') })
        } else {
          setHkMsg({ ok: false, text: r.k === 'hotkey_bad' ? t('hotkey_bad') : r.k === 'hotkey_same' ? t('hotkey_same') : t('hotkey_conflict') })
        }
        return
      }
      if (hkTarget === 'detail') {
        // 第 458 项：详细搜索单独一条，不能和快搜窗混在一起
        const r = await saveDetailHotkeyMode(spec)
        if (r.ok) {
          sTouched.current = true
          const saved = r.settings?.detail_hotkey_mode || spec
          setS((cur) => ({ ...cur, hotkey: true, detail_hotkey_mode: saved }))
          onSettings?.({ hotkey: true, detail_hotkey_mode: saved })
          setHkMsg({ ok: true, text: t('hotkey_saved') })
        } else {
          setHkMsg({ ok: false, text: r.k === 'hotkey_bad' ? t('hotkey_bad') : r.k === 'hotkey_same' ? t('hotkey_same') : t('hotkey_conflict') })
        }
        return
      }
      const r = await saveHotkeyMode(spec)
      if (r.ok) {
        sTouched.current = true
        const saved = r.settings?.hotkey_mode || spec
        setS((cur) => ({ ...cur, hotkey: true, hotkey_mode: saved }))
        onSettings?.({ hotkey: true, hotkey_mode: saved })
        setHkMsg({ ok: true, text: t('hotkey_saved') })
      } else {
        setHkMsg({ ok: false, text: r.k === 'hotkey_bad' ? t('hotkey_bad') : r.k === 'hotkey_same' ? t('hotkey_same') : t('hotkey_conflict') })
      }
    }
    window.addEventListener('keydown', onKey, true)
    return () => window.removeEventListener('keydown', onKey, true)
  }, [hkCap, hkTarget, onSettings, s.hotkey_actions])

  if (!open) return null

  /* 第 454 项：唤出方式的可读文案（预设走五语言，自定义直接拆组合键） */
  const hkLabel = (mode?: string) => {
    if (mode && mode.startsWith('chord:')) return mode.slice(6).split('+').join(' + ')
    if (mode === 'off') return t('hotkey_opt_off')
    if (mode === 'double_alt') return t('hotkey_opt_double_alt')
    if (mode === 'alt_space') return t('hotkey_opt_alt_space')
    if (mode === 'ctrl_space') return t('hotkey_opt_ctrl_space')
    return t('hotkey_opt_double_ctrl')
  }

  /* 第 458 项：快搜窗 / 详细搜索两个预设按钮共用同一套保存与报错。 */
  const setSummonMode = async (mode: string) => {
    setHkMsg(null)
    const r = await saveHotkeyMode(mode)
    if (r.ok) {
      sTouched.current = true
      const saved = r.settings?.hotkey_mode || mode
      setS((cur) => ({ ...cur, hotkey: true, hotkey_mode: saved }))
      onSettings?.({ hotkey: true, hotkey_mode: saved })
      setHkMsg({ ok: true, text: t('hotkey_saved') })
    } else {
      setHkMsg({ ok: false, text: r.k === 'hotkey_bad' ? t('hotkey_bad') : r.k === 'hotkey_same' ? t('hotkey_same') : t('hotkey_conflict') })
    }
  }

  const setDetailMode = async (mode: string) => {
    setHkMsg(null)
    const r = await saveDetailHotkeyMode(mode)
    if (r.ok) {
      sTouched.current = true
      const saved = r.settings?.detail_hotkey_mode || mode
      setS((cur) => ({ ...cur, hotkey: true, detail_hotkey_mode: saved }))
      onSettings?.({ hotkey: true, detail_hotkey_mode: saved })
      setHkMsg({ ok: true, text: t('hotkey_saved') })
    } else {
      setHkMsg({ ok: false, text: r.k === 'hotkey_bad' ? t('hotkey_bad') : r.k === 'hotkey_same' ? t('hotkey_same') : t('hotkey_conflict') })
    }
  }

  const detailMode = s.detail_hotkey_mode || 'double_alt'

  /* 第 456 项：截图动作的当前键 / 清除。动作键没设就是「未设置」，不占系统键。 */
  const hkActionValue = (key: string) => String((s.hotkey_actions || {})[key] || '')
  const hkActionLabel = (key: string) => {
    const v = hkActionValue(key)
    return v ? v.replace(/^chord:/, '').split('+').join(' + ') : t('hk_act_unset')
  }
  const clearAction = async (key: string) => {
    const next = { ...(s.hotkey_actions || {}), [key]: '' }
    const r = await saveHotkeyActions(next)
    if (r.ok) {
      sTouched.current = true
      const saved = (r.settings?.hotkey_actions || next) as Record<string, string>
      setS((cur) => ({ ...cur, hotkey_actions: saved }))
      onSettings?.({ hotkey_actions: saved })
      setHkMsg({ ok: true, text: t('hotkey_saved') })
    } else {
      setHkMsg({ ok: false, text: t('hotkey_conflict') })
    }
  }

  const patch = (p: Settings) => {
    sTouched.current = true
    setS((cur) => ({ ...cur, ...p }))
    // 第 511 项：保存失败不能静默吞掉。原来 catch(() => {}) —— 用户点了没反应，
    // 也不知道为什么（典型：自定义搜索引擎网址里少了 {query}，后端把那条丢了）。
    // 现在把后端给的原因显示出来，并把界面回滚到服务端真值。
    saveSettings(p).catch((e: unknown) => {
      setSaveErr(t('e_settings_save').replace('{e}', e instanceof Error ? e.message : String(e)))
      window.setTimeout(() => setSaveErr(''), 9000)
      void getSettings()
        .then((r) => setS((cur) => ({ ...cur, ...r })))
        .catch(() => {})
    })
    // 第 462 项 P2：托盘开关要即时生效，不等下一次启动。
    if ('tray_hidden' in p) {
      const bridge = (window as unknown as {
        pywebview?: { api?: { set_tray_visible?: (v: boolean) => Promise<unknown> } }
      }).pywebview?.api
      void bridge?.set_tray_visible?.(!p.tray_hidden)?.catch?.(() => {})
    }
    // 第 327 项：主界面（左栏三块）要跟着改，不能等用户重开窗口
    onSettings?.(p)
  }

  /* 第 477 项：恢复默认设置。先确认，成功后清掉本机 localStorage 里的外观/布局，
     再整页刷新，让主题、字号、语言外的一切都按默认值重新挂载。 */
  const doResetSettings = async () => {
    if (resetBusy) return
    if (!window.confirm(t('reset_settings_ask'))) return
    setResetBusy(true)
    try {
      const r = await resetSettings()
      if (!r.ok) {
        window.alert(t('reset_settings_fail'))
        return
      }
      /* 只保留语言和「欢迎页已看过」；其余 sb_* 都是外观/布局/搜索偏好，全部清掉。 */
      const keepLs = new Set(['sb_lang', 'sb_lang_user', 'sb_welcome_seen'])
      for (let i = localStorage.length - 1; i >= 0; i -= 1) {
        const k = localStorage.key(i)
        if (k && k.startsWith('sb_') && !keepLs.has(k)) {
          try { localStorage.removeItem(k) } catch { /* 隐私模式下忽略 */ }
        }
      }
      if (r.warn) window.alert(t('reset_settings_hotkey_warn'))
      const bridge = (window as unknown as {
        pywebview?: { api?: { set_tray_visible?: (v: boolean) => Promise<unknown> } }
      }).pywebview?.api
      void bridge?.set_tray_visible?.(true)?.catch?.(() => {})
      window.location.reload()
    } catch {
      window.alert(t('reset_settings_fail'))
    } finally {
      setResetBusy(false)
    }
  }

  const beginEdit = (focusNet = false) => {
    setEDirs(cfg?.scope?.include_dirs ? [...cfg.scope.include_dirs] : [])
    setEExcl(cfg?.scope?.exclude_dirs ? [...cfg.scope.exclude_dirs] : [])
    setEMode((cfg?.scope?.body_scope ?? 'auto') === 'list' ? 'list' : 'auto')
    setDirIn('')
    setNetIn('')
    setExclIn('')
    setScopeMsg(null)
    setEditing(true)
    if (focusNet) {
      window.setTimeout(() => netRef.current?.focus(), 120)
    }
  }

  /** 桌面端有原生选目录框；浏览器里没有 pywebview，就只能手输 */
  const pickFolder = async () => {
    const w = window as unknown as {
      pywebview?: { api?: { pick_folder?: () => Promise<string> } }
    }
    try {
      const p = (await w.pywebview?.api?.pick_folder?.()) || ''
      if (p) setEDirs((cur) => (cur.includes(p) ? cur : [...cur, p]))
    } catch {
      /* 浏览器里没有这个桥，忽略 */
    }
  }

  const hasBridge = !!(window as unknown as { pywebview?: { api?: unknown } }).pywebview?.api

  // 第 537 项：正文范围默认 auto（全盘，只维护排除清单）。老配置没有这个字段时
  // 后端也按 auto 跑，所以这里同样以 auto 兜底，别让界面显示成「白名单」。
  const scopeAuto = (cfg?.scope?.body_scope ?? 'auto') === 'auto'

  const addDir = () => {
    const v = dirIn.trim()
    if (!v) return
    setEDirs((cur) => (cur.includes(v) ? cur : [...cur, v]))
    setDirIn('')
  }

  /* 第 294 项（B）：网络位置单列一块。
     用户原话「连我都不知道咋用，也不知道有这个功能」—— 所以这里不能只靠
     一个输入框碰运气，必须有独立标题、示例占位、和一段「怎么拿到这个地址」的说明。 */
  const isNetPath = (p: string) => p.startsWith('\\\\') || p.startsWith('//')

  const addNet = () => {
    const v = netIn.trim()
    if (!v) return
    if (!isNetPath(v)) {
      setScopeMsg({ ok: false, text: t('scope_net_bad') })
      return
    }
    setEDirs((cur) => (cur.includes(v) ? cur : [...cur, v]))
    setNetIn('')
    setScopeMsg(null)
  }

  const nDirs = eDirs.filter(isNetPath)
  const lDirs = eDirs.filter((p) => !isNetPath(p))
  const addExcl = () => {
    const v = exclIn.trim()
    if (!v) return
    setEExcl((cur) => (cur.includes(v) ? cur : [...cur, v]))
    setExclIn('')
  }

  const runUpd = async () => {
    if (upd?.busy) return
    setUpd({ busy: true, done: 0, total: 0, finished: false })
    setScopeMsg(null)
    try {
      const r = await fetch('/api/update', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Sec-Fetch-Site': 'same-origin',
          Origin: window.location.origin,
        },
        body: '{}',
      })
      const j = (await r.json().catch(() => ({}))) as { ok?: boolean; err?: string; k?: string }
      if (j && j.ok === false) {
        setUpd(null)
        setScopeMsg({ ok: false, text: (j.k && t(j.k)) || j.err || t('scope_upd_fail') })
        return
      }
    } catch {
      setUpd(null)
      setScopeMsg({ ok: false, text: t('scope_upd_fail') })
      return
    }
    if (updTimer.current) window.clearInterval(updTimer.current)
    updTimer.current = window.setInterval(async () => {
      try {
        const r = await fetch('/api/status', { headers: { 'Sec-Fetch-Site': 'same-origin' } })
        const p = (await r.json()) as { state?: string; done?: number; total?: number }
        if (p && p.state && p.state !== 'busy') {
          if (updTimer.current) window.clearInterval(updTimer.current)
          updTimer.current = null
          setUpd({ busy: false, done: p.done || 0, total: p.total || 0, finished: true })
          getStats().then(setStats).catch(() => {})
          reloadCfg()
        } else {
          setUpd({ busy: true, done: p.done || 0, total: p.total || 0, finished: false })
        }
      } catch {
        /* 后端忙时偶发失败，下一次再读 */
      }
    }, 700)
  }

  const saveScope = async () => {
    // 第 537 项：auto 模式下正文默认全盘，界面上没有「文件夹清单」可填；
    // 只有选了「只索引指定文件夹」才要求至少一个目录。
    if (eMode === 'list' && !eDirs.length) {
      setScopeMsg({ ok: false, text: t('scope_need_one') })
      return
    }
    setSaving(true)
    try {
      const r = await saveConfig(eMode === 'list' ? eDirs : null, eExcl, eMode)
      if (!r.ok) {
        setScopeMsg({ ok: false, text: r.k ? t(r.k) : r.err || t('e_scope_save') })
        return
      }
      const dropped = r.dropped || []
      // 第 294 项（E）：提示里不再让用户自己去找按钮，改成在下面直接给一个
      //「立即按新范围更新」的链接（drop 了不可用路径时才需要单独说明）。
      setScopeMsg({
        ok: true,
        text:
          t('scope_saved') +
          (dropped.length ? ' · ' + t('scope_dropped').replace('{p}', dropped.join('、')) : ''),
      })
      setEditing(false)
      reloadCfg()
      getStats().then(setStats).catch(() => {})
    } catch {
      setScopeMsg({ ok: false, text: t('e_scope_save') })
    } finally {
      setSaving(false)
    }
  }

  const Row = ({ title, tip, desc, children }: { title: React.ReactNode; tip?: string; desc?: string; children: React.ReactNode }) => (
    <div className="flex items-center justify-between gap-4 border-b border-line/70 py-4">
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-1.5 text-[14px]">
          <span>{title}</span>
          {tip && (
            <span
              title={tip}
              className="inline-flex h-4 w-4 cursor-help items-center justify-center rounded-full border border-sub/40 text-[11px] font-medium text-sub hover:border-accent hover:text-accent"
            >
              ?
            </span>
          )}
        </div>
        {desc && <div className="mt-1 max-w-[520px] text-[12px] leading-[18px] text-sub">{desc}</div>}
      </div>
      {children}
    </div>
  )

  // 第 207 项：左侧导航的六个分类。图标对齐 Listary 的习惯：
  // 常规=齿轮、外观=图片、热键=键盘、文件搜索=文件夹+放大镜、快搜窗=小窗、网络搜索=地球。
  // 第 210 项：对标 Listary 的饱满度 —— 图标 22、行高加大、侧栏加宽。
  const NAV = ([
    { id: 'general', label: t('nav_general'), icon: <IconGear size={22} /> },
    { id: 'appearance', label: t('nav_appearance'), icon: <IconImage size={22} /> },
    { id: 'hotkey', label: t('nav_hotkey'), icon: <IconKeyboard size={22} /> },
    /* 第 493 项：Listary「命令」页的全部关键字，单开一页让用户知道能用。 */
    { id: 'commands', label: t('nav_commands'), icon: <IconTerminal size={22} /> },
    { id: 'files', label: t('nav_files'), icon: <IconFolderSearch size={22} /> },
    /* 第 327 项：左栏（类型 / 文件夹 / 时间）也能自己配，所以单开一页 */
    { id: 'sidebar', label: t('nav_sidebar'), icon: <IconList size={22} /> },
    { id: 'mini', label: t('nav_mini'), icon: <IconMini size={22} /> },
    { id: 'web', label: t('web_search'), icon: <IconGlobe size={22} /> },
    { id: 'network', label: t('nav_network'), icon: <IconPlug size={22} /> },
    { id: 'ai', label: t('nav_ai'), icon: <IconRobot size={22} /> },
    /* 第 481 项：数据来源从「AI 接入」里挪出来，单开一页；AI 接不接、接哪个
       模型，和「要不要把浏览器历史/NAS 一起搜」是两件事。 */
    { id: 'sources', label: t('nav_sources'), icon: <IconGlobe size={22} /> },
    { id: 'translate', label: t('nav_translate'), icon: <IconTranslate size={22} /> },
    /* 第 358 项：原「使用帮助」弹窗并进设置 —— 弹窗里的语法/命令/其它操作全搬过来，
       只把和「热键」页重复的快捷键列删掉，一处维护一份。 */
    { id: 'help', label: t('help_title'), icon: <IconHelp size={22} /> },
  ] as { id: SecId; label: string; icon: React.ReactNode }[])

  /* 第 522 项：搜索命中。分区名或分区里任一文案（标题、说明都算）包含关键词即算命中；
     命中项最多列 4 条，剩下的折成「还有 n 项」。 */
  const setHits = (() => {
    const q = sq.trim().toLowerCase()
    if (!q) return null
    const out: { id: SecId; label: string; icon: React.ReactNode; items: string[]; more: number }[] = []
    for (const n of NAV) {
      const items: string[] = []
      const seen = new Set<string>()
      for (const k of SET_KEYS[n.id] || []) {
        const txt = (t(k) || '').trim()
        if (!txt || txt === k) continue
        /* 带 {n}/{v} 这类占位符的是数值说明（「行高 {h}px · 整行约 {t}px」），
           出现在结果列表里既长又没信息，直接跳过；标题行优先（短的在前面）。 */
        if (txt.includes('{')) continue
        /* 也认英文键名：中文界面里搜 proxy / zoom / ocr 也能命中（键名是 ASCII 才算） */
        const keyHit = /^[a-z0-9 _-]+$/.test(q) && k.toLowerCase().includes(q)
        if (!keyHit && !txt.toLowerCase().includes(q)) continue
        if (seen.has(txt)) continue
        seen.add(txt)
        items.push(txt)
      }
      items.sort((a, b) => a.length - b.length)
      const labelHit = n.label.toLowerCase().includes(q)
      if (!labelHit && !items.length) continue
      out.push({ id: n.id, label: n.label, icon: n.icon, items: items.slice(0, 4), more: Math.max(0, items.length - 4) })
    }
    const about = t('about')
    if (about.toLowerCase().includes(q) && !out.some((r) => r.id === 'about')) {
      out.push({ id: 'about' as SecId, label: about, icon: <IconInfo size={22} />, items: [], more: 0 })
    }
    return out
  })()

  /* 点了搜索结果的某一条：切分区 + 记下要闪的文案。切完在 effect 里滚过去。 */
  /* 滚动 + 闪一下的 effect 在上面（bodyRef 旁边）—— 必须早于 `if (!open) return null`。 */
  const jumpTo = (id: SecId, label?: string) => {
    setSec(id)
    setFlash(label ? { id, label, n: Date.now() } : null)
  }


  /* 第 526 项：热键页那行「网搜关键字」过去写死 dy / xhs / g，用户改了引擎关键字
     或停用某个引擎后这行就对不上。这里按设置里**当前启用**的引擎现拼一份；
     一个都没启用时退回默认三家，免得显示成光秃秃的「+ 空格」。
     引擎多的用户能启到十几家，全铺出来会把右边说明挤掉，所以 >3 家只列前三 + 省略号。 */
  const webKeyList = ((s.web_search || []) as { key?: string; enabled?: boolean }[])
    .filter((e) => e.enabled !== false && String(e.key || '').trim())
    .map((e) => String(e.key).trim())
  const webKeys = webKeyList.length
    ? webKeyList.length > 3
      ? webKeyList.slice(0, 3).join(' / ') + ' …'
      : webKeyList.join(' / ')
    : 'dy / xhs / g'

  // 第 494 项：匿名使用统计。开关只写一个布尔；发送在后端线程里做，
  // 界面立刻返回，不因为网络慢把设置页卡住。
  const usageToggle = async () => {
    if (usageBusy) return
    const next = !usage?.share
    setUsageBusy(true)
    setUsageMsg('')
    try {
      const r = await usageOp('set', { share: next })
      setUsage(r)
      setUsageMsg(next ? t('usage_on_msg') : t('usage_off_msg'))
      if (!next) {
        setUsageShow(false)
        setUsageText('')
      }
    } catch {
      setUsageMsg(t('usage_save_fail'))
    } finally {
      setUsageBusy(false)
    }
  }

  const usagePreview = async () => {
    if (usageBusy) return
    if (usageShow) {
      setUsageShow(false)
      return
    }
    setUsageBusy(true)
    try {
      const r = await usageOp('preview')
      setUsageText(r.text || '')
      setUsageShow(true)
    } catch {
      setUsageMsg(t('usage_preview_fail'))
    } finally {
      setUsageBusy(false)
    }
  }

  const usageStateText = !usage
    ? t('usage_loading')
    : !usage.share
      ? t('usage_off')
      : usage.pending
        ? t('usage_sending')
        : !usage.endpoint
          ? t('usage_no_endpoint')
          : usage.last_error
            ? t('usage_last_fail').replace('{e}', usage.last_error)
            : usage.last_sent
              ? t('usage_last').replace('{t}', usage.last_sent)
              : t('usage_never')

  // 兼容模式 / 自绘标题栏 / 设置备份整块归入「常规设置」页（原来折叠在「更多设置」里）
  const careBlock = (
    <CarePanel
      compat={!!s.compat}
      onCompat={(v) => patch({ compat: v })}
      titlebar={s.titlebar !== false}
      onTitlebar={(v) => patch({ titlebar: v })}
      trayHidden={!!s.tray_hidden}
      onTrayHidden={(v) => patch({ tray_hidden: v })}
      headless
    />
  )

  // 第 415 项：设置里直接给一条实时示例。三档按钮只有数字，用户看不出
  // 22px 到底差多少；示例行随点击立刻变，并在下面标出整行高度。
  const rowPad = Number(s.row_h ?? 14) || 14
  const rowSampleTotal = rowPad * 2 + 36

  /* 第 476 项：详情栏预览缓存/诊断从「常规设置」挪到「文件搜索 → 更多维护」，低频排障不占常规页。 */
  const previewCare = (
    <>
      {/* 第 413 项：失败记录/预览图一键清。以前只能靠重启或等 5 分钟冷却，
          用户遇到一次空白就以为「永远坏了」。 */}
      <Row title={t('preview_cache_title')} desc={t('preview_cache_tip')}>
        <div className="flex shrink-0 flex-col items-end gap-1.5">
          <button
            type="button"
            disabled={cacheBusy}
            onClick={() => {
              setCacheBusy(true)
              clearPreviewCache()
                .then((r) => setCacheMsg(t('preview_cache_ok').replace('{n}', String(r.files))))
                .catch(() => setCacheMsg(t('preview_cache_fail')))
                .finally(() => setCacheBusy(false))
            }}
            className="rounded-md border border-line bg-card px-3 py-1.5 text-[12.5px] text-ink hover:border-accent/60 disabled:opacity-50"
          >
            {cacheBusy ? t('preview_cache_clearing') : t('preview_cache_btn')}
          </button>
          {cacheMsg && <span className="text-[11px] text-sub">{cacheMsg}</span>}
        </div>
      </Row>
      {/* 第 414 项：最近 20 条预览失败，带错误码/耗时/重试结果。
          只显示文件名，完整路径留在日志里。 */}
      <Row title={t('preview_diag_title')} desc={t('preview_diag_tip')}>
        <button
          type="button"
          onClick={() => {
            const next = !diagShow
            setDiagShow(next)
            if (next) loadDiagList()
          }}
          className="shrink-0 rounded-md border border-line bg-card px-3 py-1.5 text-[12.5px] text-ink hover:border-accent/60"
        >
          {diagShow ? t('preview_diag_hide') : t('preview_diag_show')}
        </button>
      </Row>
      {diagShow && (
        <div className="mb-2 rounded-md border border-line bg-card p-2">
          <div className="flex items-center justify-between gap-2 text-[10px] text-sub">
            <span>
              {t('preview_diag_concurrency')
                .replace('{n}', String(diagMeta.concurrency))
                .replace('{a}', String(diagMeta.active))
                .replace('{p}', String(diagMeta.peak))}
            </span>
            <button
              type="button"
              onClick={loadDiagList}
              disabled={diagBusy}
              className="shrink-0 rounded border border-line px-2 py-0.5 hover:text-ink disabled:opacity-50"
            >
              {t('preview_diag_refresh')}
            </button>
          </div>
          <div className="mt-1 max-h-[220px] overflow-auto">
            {diagBusy && !diagItems.length ? (
              <div className="py-3 text-center text-[11px] text-sub">…</div>
            ) : !diagItems.length ? (
              <div className="py-3 text-center text-[11px] text-sub">{t('preview_diag_empty')}</div>
            ) : (
              diagItems.map((it) => (
                <div key={`${it.pid}-${it.at}-${it.attempts}`} className="flex gap-2 border-t border-line/60 py-1.5 first:border-t-0">
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-[12px] text-ink">
                      {it.name || '-'} <span className="text-sub">p.{it.page}</span>
                    </div>
                    <div className="truncate font-mono text-[10px] text-sub">
                      {it.code} · {it.dur_ms}ms · {it.pid} · {t('preview_diag_attempts').replace('{n}', String(it.attempts || 1))}
                    </div>
                    {it.reason && (
                      <div className="truncate text-[10px] text-sub/80" title={it.reason}>{it.reason}</div>
                    )}
                  </div>
                  <span
                    className={`shrink-0 self-start rounded px-1.5 py-0.5 text-[10px] ${
                      it.retry_status === 'ok'
                        ? 'bg-emerald-500/10 text-emerald-600'
                        : 'bg-red-500/10 text-red-600'
                    }`}
                  >
                    {it.retry_status === 'ok' ? t('preview_diag_retry_ok') : t('preview_diag_retry_bad')}
                  </span>
                </div>
              ))
            )}
          </div>
        </div>
      )}
      <PerfStats />
    </>
  )

  return (
    <aside
      className="fixed inset-x-0 bottom-0 z-20 flex flex-col overflow-hidden bg-bg"
      style={{ top: 'var(--sb-title, 0px)' }}
    >
      {/* 第 365 项：勾了「设置页」要真能看见壁纸，但**不能**把抽屉改成半透明——
          抽屉后面是主界面列表，一透就字叠字。做法是抽屉里自己铺一层壁纸（absolute），
          垫在实色 bg-bg 之上、内容之下；壁纸的位置/缩放/模糊与主窗那层完全同一套参数。 */}
      {wallOn && <Wallpaper wall={wall} absolute />}

      {/* 第 216 项：抽屉头部条共用标题栏的拖动 hook —— 铺满全窗后这条看起来
          就像标题栏，用户会去抓它；抓这里 = 拖窗口。✕ 按钮 data-nodrag。 */}
      <div
        className="relative z-10 flex shrink-0 cursor-default select-none items-center justify-between border-b border-line px-4 py-2.5"
        onPointerDown={drag.onDown}
        onPointerMove={drag.onMove}
        onPointerUp={drag.onUp}
        onPointerCancel={drag.onUp}
      >
        <span className="flex items-center gap-1.5 text-[14px] font-semibold">
          <IconGear size={15} /> {t('settings')}
        </span>
        <button
          onClick={onClose}
          data-nodrag
          className="text-sub hover:text-ink"
          aria-label={t('set_close')}
        >
          <IconClose size={16} />
        </button>
      </div>

      {/* 第 511 项：保存失败的提示条。放在头部下面、导航上面 —— 任何分区都能看到。 */}
      {saveErr && (
        <div
          role="alert"
          className="relative z-10 shrink-0 border-b border-red-400/40 bg-red-500/10 px-4 py-2 text-[12.5px] leading-5 text-red-500"
        >
          {saveErr}
        </div>
      )}

      <div className="relative z-10 flex min-h-0 flex-1">
        {/* 第 207 项：Listary 式左侧分类导航 —— 图标 + 名称一列，「关于」钉在最底下。
            设置项本身没动（还是改了立即生效），只是不再全部堆在一竖条里。
            第 209 项：整个设置页从右侧 680px 抽屉改成铺满标题栏以下的整个窗口。
            第 210 项：对标 Listary 的饱满侧栏 —— 加宽到 228、图标 22、行距加大、
            侧栏铺浅色底、 mt-auto 把「关于」真正钉到窗口底。 */}
        <nav className="sb-veil flex w-[228px] shrink-0 flex-col border-r border-line bg-line/30">
          {/* 第 522 项：设置搜索框。原来 14 个分区只能挨个点，找「行高」「计数数字」
              这种得翻半天；这里输入关键词，导航栏直接变成命中列表。 */}
          <div className="shrink-0 px-3 pb-1 pt-3">
            <input
              value={sq}
              onChange={(e) => setSq(e.target.value)}
              placeholder={t('set_search_ph')}
              aria-label={t('set_search_ph')}
              spellCheck={false}
              className="w-full rounded-md border border-line bg-card px-2.5 py-1.5 text-[13px] text-ink outline-none placeholder:text-sub/70 focus:border-accent"
            />
          </div>
          <div className="flex min-h-0 flex-1 flex-col gap-1 overflow-auto px-3 py-3">
          {!setHits && NAV.map((n) => (
            <button
              key={n.id}
              onClick={() => setSec(n.id)}
              aria-current={sec === n.id ? 'true' : undefined}
              className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-left text-[14px] transition-colors ${
                sec === n.id ? 'bg-accent/12 font-medium text-accent' : 'text-sub hover:bg-line/50 hover:text-ink'
              }`}
            >
              <span className="shrink-0">{n.icon}</span>
              <span className="truncate">{n.label}</span>
            </button>
          ))}
          {setHits && setHits.length === 0 && (
            <div className="px-1 pt-2 text-[13px] leading-6 text-sub">{t('set_search_none')}</div>
          )}
          {setHits && setHits.map((n) => (
            <div key={n.id}>
              <button
                onClick={() => jumpTo(n.id)}
                aria-current={sec === n.id ? 'true' : undefined}
                className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-[14px] transition-colors ${
                  sec === n.id ? 'bg-accent/12 font-medium text-accent' : 'text-sub hover:bg-line/50 hover:text-ink'
                }`}
              >
                <span className="shrink-0">{n.icon}</span>
                <span className="truncate">{n.label}</span>
              </button>
              {n.items.length > 0 && (
                <div className="mb-1 mt-0.5 flex flex-col gap-0.5 pl-9 pr-1">
                  {n.items.map((lb) => (
                    <button
                      key={lb}
                      onClick={() => jumpTo(n.id, lb)}
                      title={lb}
                      className="truncate rounded px-1.5 py-1 text-left text-[12.5px] leading-4 text-sub hover:bg-accent/10 hover:text-ink"
                    >
                      {lb}
                    </button>
                  ))}
                  {n.more > 0 && (
                    <div className="px-1.5 text-[12px] leading-4 text-sub/70">
                      {t('set_search_more').replace('{n}', String(n.more))}
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}
          </div>
          {/* 第 301 项：原来这条按钮会关掉设置、弹独立的「关于」窗口；现在只是把
              设置页切到最后一个分区 —— 独立的关于页已经取消。 */}
          {/* 第 522 项：搜索时导航栏已经是结果列表，底部「关于」先收起来。 */}
          {!setHits && (
          <div className="mt-auto shrink-0 pb-3 pl-3 pr-3 pt-2">
            <div className="mb-2 border-t border-line" />
            <button
              onClick={() => setSec('about')}
              aria-current={sec === 'about' ? 'true' : undefined}
              className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-[14px] transition-colors ${
                sec === 'about' ? 'bg-accent/12 font-medium text-accent' : 'text-sub hover:bg-line/50 hover:text-ink'
              }`}
            >
              <span className="shrink-0"><IconInfo size={22} /></span>
              <span className="truncate">{t('about')}</span>
            </button>
          </div>
          )}
        </nav>

        <div ref={bodyRef} className="sb-veil min-w-0 flex-1 overflow-auto px-6 py-4">
          {/* 第 484 项：设置页铺满窗口后，内容还锁在 920 宽、贴左放，最大化时右边
              一大片空白。改成随窗口分档加宽并居中：普通窗口仍窄，宽屏才吃满。 */}
          <div className="mx-auto w-full max-w-[980px] pb-6 xl:max-w-[1120px] 2xl:max-w-[1240px]">
          {sec === 'general' && (
            <>
              <Row title={t('lang_label')}>
                <select
                  value={getLang()}
                  onChange={(e) => {
                    setLang(e.target.value as (typeof LANGS)[number]['id'], true)
                    patch({ lang: e.target.value })
                  }}
                  className="rounded-md border border-line bg-card px-3 py-2 text-[14px]"
                >
                  {LANGS.map((l) => (
                    <option key={l.id} value={l.id}>
                      {l.label}
                    </option>
                  ))}
                </select>
              </Row>
              {!isMac && (
              <Row
                title={t('autostart')}
                desc={autoSource === 'admin' ? t('adm_boot_on') : undefined}
              >
                <Toggle
                  label={t('boot_start')}
                  on={auto}
                  disabled={autoBusy}
                  onClick={() => void toggleAutostart()}
                />
              </Row>
              )}
              {/* 第 467 项：悬浮球是常驻显示开关，不属于快捷键；从热键页挪到常规设置。
                  M-036：macOS 也补上了原生悬浮球，开关不再随 Windows 项一起隐藏。 */}
              <Row
                title={t('floating_ball')}
                tip={t('floating_ball_tip')}
              >
                <Toggle
                  label={t('floating_ball')}
                  on={!!s.floating_ball}
                  onClick={() => patch({ floating_ball: !s.floating_ball })}
                />
              </Row>
              {/* 第 386 项：详情栏要不要默认展开。有人就喜欢一选中就摊开看大图，
                  默认仍按原来的窄栏走，别把所有人一起改掉。 */}
              <Row title={t('dtl_expand')} tip={t('dtl_expand_tip')}>
                <Toggle
                  label={t('dtl_expand_label')}
                  on={s.dtl_expand === true}
                  onClick={() => patch({ dtl_expand: s.dtl_expand !== true })}
                />
              </Row>
              {!isMac && careBlock}
              {isMac && (
                <>

                <Row title={t('boot_start_mac')} desc={t('boot_start_mac_tip')}>
                  <Toggle
                    label={t('boot_start_mac')}
                    on={macAuto}
                    disabled={macAutoBusy}
                    onClick={async () => {
                      if (macAutoBusy) return
                      const next = !macAuto
                      setMacAutoBusy(true)
                      const bridge = (window as unknown as {
                        pywebview?: { api?: { set_autostart?: (v: boolean) => Promise<{ ok?: boolean; on?: boolean }> } }
                      }).pywebview?.api
                      try {
                        const r = await bridge?.set_autostart?.(next)
                        setMacAuto(r?.ok === false ? !next : !!r?.on)
                      } catch {
                        setMacAuto(!next)
                      } finally {
                        setMacAutoBusy(false)
                      }
                    }}
                  />
                </Row>
              
                  <div className="mt-3">
                    <MacPermissionChecklist />
                  </div>
                </>
              )}
              <Row title={t('reset_settings')} desc={t('reset_settings_tip')}>
                <button
                  type="button"
                  disabled={resetBusy}
                  onClick={doResetSettings}
                  className="shrink-0 rounded-md border border-red-300 px-3 py-1.5 text-[12.5px] text-red-600 transition-colors hover:bg-red-50 disabled:opacity-50"
                >
                  {resetBusy ? t('reset_settings_doing') : t('reset_settings_btn')}
                </button>
              </Row>
              </>
          )}
          {sec === 'hotkey' && (
            isMac ? (
              <div className="space-y-3">
                <div className="flex items-center gap-2 pb-1">
                  <span className="text-[13px] font-medium uppercase tracking-wide text-accent">{t('summon_method')}</span>
                  <span className="h-px flex-1 bg-line/70" />
                </div>

                <section className="rounded-xl border border-line bg-card p-4 shadow-sm">
                  <div className="text-[14px] font-semibold text-ink">{t('hotkey_mac_title')}</div>
                  <div className="mt-0.5 text-[12px] leading-5 text-sub">{t('hotkey_mac_tip')}</div>
                  <div className="mt-3 grid gap-2 sm:grid-cols-2">
                    {[
                      { mode: 'double_ctrl', title: t('hotkey_mac_quick'), label: hkLabel('double_ctrl') },
                      { mode: 'alt_space', title: t('hotkey_mac_quick'), label: '⌥ Space' },
                      { mode: 'ctrl_space', title: t('hotkey_mac_quick'), label: '⌃ Space' },
                    ].map((opt) => (
                      <button
                        key={opt.mode}
                        type="button"
                        onClick={() => { void setSummonMode(opt.mode) }}
                        className={`rounded-lg border px-3 py-2.5 text-left transition-colors ${
                          String(s.hotkey_mode || 'double_ctrl') === opt.mode
                            ? 'border-accent bg-accent/10 text-accent'
                            : 'border-line bg-bg/40 text-ink hover:border-accent'
                        }`}
                      >
                        <div className="text-[12px] text-sub">{opt.title}</div>
                        <div className="mt-0.5 text-[14px] font-medium">{opt.label}</div>
                      </button>
                    ))}
                    <button
                      type="button"
                      onClick={() => { void setDetailMode('double_alt') }}
                      className={`rounded-lg border px-3 py-2.5 text-left transition-colors ${
                        String(detailMode || 'double_alt') === 'double_alt'
                          ? 'border-accent bg-accent/10 text-accent'
                          : 'border-line bg-bg/40 text-ink hover:border-accent'
                      }`}
                    >
                      <div className="text-[12px] text-sub">{t('hotkey_mac_detail')}</div>
                      <div className="mt-0.5 text-[14px] font-medium">{hkLabel('double_alt')}</div>
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        // 两个都置 off；后端允许 off，且不会误判成「同一个键」。
                        void setSummonMode('off')
                        void setDetailMode('off')
                      }}
                      className={`rounded-lg border px-3 py-2.5 text-left transition-colors ${
                        String(s.hotkey_mode) === 'off' && String(detailMode) === 'off'
                          ? 'border-accent bg-accent/10 text-accent'
                          : 'border-line bg-bg/40 text-ink hover:border-accent'
                      }`}
                    >
                      <div className="text-[12px] text-sub">{t('hotkey_mac_quick')}</div>
                      <div className="mt-0.5 text-[14px] font-medium">{t('hotkey_opt_off')}</div>
                    </button>
                  </div>
                  {String(s.hotkey_mode || 'double_ctrl') === 'ctrl_space' && (
                    <div className="mt-2 rounded-lg border border-amber-300/50 bg-amber-50/60 px-2.5 py-1.5 text-[11.5px] leading-snug text-amber-800">
                      {t('hotkey_mac_ctrl_conflict')}
                    </div>
                  )}
                  <div className="mt-3 text-[11.5px] leading-5 text-sub">{t('hotkey_mac_alt_note')}</div>
                </section>

                <section className="rounded-xl border border-line bg-card p-4 shadow-sm">
                  <div className="flex items-center gap-2">
                    <span
                      className={`inline-block h-2 w-2 rounded-full ${
                        (hkStatus?.trusted || hkStatus?.polling) ? 'bg-emerald-500' : 'bg-amber-500'
                      }`}
                    />
                    <span className="text-[13px] font-medium text-ink">
                      {(hkStatus?.trusted || hkStatus?.polling)
                        ? t('hotkey_mac_status_on')
                        : hkStatus?.foreign
                          ? `${t(hkStatus.owner?.kind === 'app' ? 'hotkey_mac_foreign_app' : 'hotkey_mac_foreign_other')}（pid ${hkStatus.owner?.pid ?? '?'}）`
                          : t('hotkey_mac_status_off')}
                    </span>
                  </div>
                  <div className="mt-1 text-[13px] leading-5 text-sub">
                    {hkStatus?.polling
                      ? t('hotkey_mac_polling_note')
                      : hkStatus?.foreign
                        ? t('hotkey_mac_foreign_tip')
                        : t('hotkey_mac_perm')}
                  </div>
                  {!hkStatus?.polling && (
                    <div className="mt-2 flex flex-wrap items-center gap-2">
                      {hkStatus?.foreign && (
                        <button
                          type="button"
                          onClick={async () => {
                            try {
                              const api = (window as unknown as { pywebview?: { api?: { hotkey_force_takeover?: () => Promise<{ ok?: boolean; status?: MacHkStatus }> } } }).pywebview?.api
                              const r = await api?.hotkey_force_takeover?.()
                              if (r?.status) applyHkStatus(r.status)
                            } catch { /* 浏览器预览没有桥 */ }
                          }}
                          className="rounded-md border border-accent/60 bg-accent/10 px-3 py-1.5 text-[12px] text-accent transition-colors hover:bg-accent/20"
                        >
                          {t('hotkey_mac_force')}
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => {
                          try {
                            const api = (window as unknown as { pywebview?: { api?: { open_accessibility?: () => void } } }).pywebview?.api
                            api?.open_accessibility?.()
                          } catch { /* 浏览器预览没有桥 */ }
                        }}
                        className="rounded-md border border-line bg-bg/60 px-3 py-1.5 text-[12px] text-ink transition-colors hover:border-accent hover:text-accent"
                      >
                        {t('hotkey_mac_open_perm')}
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          try {
                            const api = (window as unknown as { pywebview?: { api?: { hotkey_status?: () => Promise<MacHkStatus> } } }).pywebview?.api
                            const st = await api?.hotkey_status?.()
                            applyHkStatus(st)
                          } catch { /* 浏览器预览没有桥 */ }
                        }}
                        className="rounded-md border border-line bg-bg/60 px-3 py-1.5 text-[12px] text-sub transition-colors hover:border-accent hover:text-accent"
                      >
                        {t('hotkey_mac_recheck')}
                      </button>
                    </div>
                  )}
                </section>

                {hkMsg && (
                  <div className={`text-[11.5px] leading-5 ${hkMsg.ok ? 'text-emerald-600' : 'text-red-600'}`}>
                    {hkMsg.text}
                  </div>
                )}
              </div>
            ) : (
            <>
              <div className="flex items-center gap-2 pb-1">
                <span className="text-[13px] font-medium uppercase tracking-wide text-accent">{t('summon_method')}</span>
                <span className="h-px flex-1 bg-line/70" />
              </div>

              <div className="mt-3 space-y-3">
                <section className="rounded-xl border border-line bg-card p-4 shadow-sm">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="min-w-0">
                      <div className="text-[14px] font-semibold text-ink">{t('hotkey_shortcut')}</div>
                      <div className="mt-0.5 text-[12px] leading-5 text-sub">{t('hotkey_shortcut_tip')}</div>
                    </div>
                    <button
                      type="button"
                      data-hk="summon"
                      onClick={() => {
                        setHkTarget('summon')
                        setHkMsg(null)
                        setHkPrev('')
                        setHkCap(true)
                      }}
                      className={`h-10 inline-flex w-full shrink-0 items-center justify-center rounded-lg border px-3 text-[15px] font-medium shadow-sm transition-colors sm:w-[220px] ${
                        hkCap && hkTarget === 'summon'
                          ? 'border-accent bg-accent/10 text-accent'
                          : 'border-line bg-bg/40 text-accent hover:border-accent'
                      }`}
                      title={t('hotkey_capture_hint')}
                    >
                      {hkCap && hkTarget === 'summon'
                        ? hkPrev || t('hotkey_capture')
                        : hkLabel(s.hotkey_mode)}
                    </button>
                  </div>
                  <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11.5px] leading-5 text-sub">
                    <span>{t('hotkey_capture_hint')}</span>
                    {String(s.hotkey_mode || 'double_ctrl') !== 'double_ctrl' && (
                      <button
                        type="button"
                        onClick={() => {
                          setHkTarget('summon')
                          setHkCap(false)
                          void setSummonMode('double_ctrl')
                        }}
                        className="text-accent hover:underline"
                      >
                        {t('hotkey_reset_default')}
                      </button>
                    )}
                  </div>
                  {(hkMsg || hkCap) && hkTarget === 'summon' && (
                    <div
                      className={`mt-2 text-[11.5px] leading-5 ${
                        hkCap ? 'text-sub' : hkMsg?.ok ? 'text-emerald-600' : 'text-red-600'
                      }`}
                    >
                      {hkCap ? t('hotkey_capture_hint') : hkMsg?.text}
                    </div>
                  )}
                </section>

                <section className="rounded-xl border border-line bg-card p-4 shadow-sm">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="min-w-0">
                      <div className="text-[14px] font-semibold text-ink">{t('hotkey_detail_title')}</div>
                      <div className="mt-0.5 text-[12px] leading-5 text-sub">{t('hotkey_detail_tip')}</div>
                    </div>
                    <button
                      type="button"
                      data-hk="detail"
                      onClick={() => {
                        setHkTarget('detail')
                        setHkMsg(null)
                        setHkPrev('')
                        setHkCap(true)
                      }}
                      className={`h-10 inline-flex w-full shrink-0 items-center justify-center rounded-lg border px-3 text-[15px] font-medium shadow-sm transition-colors sm:w-[220px] ${
                        hkCap && hkTarget === 'detail'
                          ? 'border-accent bg-accent/10 text-accent'
                          : 'border-line bg-bg/40 text-accent hover:border-accent'
                      }`}
                      title={t('hotkey_capture_hint')}
                    >
                      {hkCap && hkTarget === 'detail'
                        ? hkPrev || t('hotkey_capture')
                        : hkLabel(detailMode)}
                    </button>
                  </div>
                  <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11.5px] leading-5 text-sub">
                    <span>{t('hotkey_capture_hint')}</span>
                    {String(detailMode || 'double_alt') !== 'double_alt' && (
                      <button
                        type="button"
                        onClick={() => {
                          setHkTarget('detail')
                          setHkCap(false)
                          void setDetailMode('double_alt')
                        }}
                        className="text-accent hover:underline"
                      >
                        {t('hotkey_reset_default')}
                      </button>
                    )}
                  </div>
                  {(hkMsg || hkCap) && hkTarget === 'detail' && (
                    <div
                      className={`mt-2 text-[11.5px] leading-5 ${
                        hkCap ? 'text-sub' : hkMsg?.ok ? 'text-emerald-600' : 'text-red-600'
                      }`}
                    >
                      {hkCap ? t('hotkey_capture_hint') : hkMsg?.text}
                    </div>
                  )}
                </section>

                <section className="rounded-xl border border-line bg-card p-4 shadow-sm">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="min-w-0">
                      <div className="text-[14px] font-semibold text-ink">{t('hk_actions_title')}</div>
                      <div className="mt-0.5 text-[12px] leading-5 text-sub">{t('hk_actions_tip')}</div>
                    </div>
                    <button
                      type="button"
                      data-hk="snip"
                      onClick={() => {
                        setHkMsg(null)
                        setHkPrev('')
                        setHkTarget('snip')
                        setHkCap(true)
                      }}
                      onContextMenu={(e) => {
                        e.preventDefault()
                        if (hkActionValue('snip')) clearAction('snip')
                      }}
                      title={t('hotkey_capture_hint')}
                      className={`inline-flex h-10 w-full shrink-0 items-center justify-center rounded-lg border px-3 text-[15px] font-medium shadow-sm transition-colors sm:w-[220px] ${
                        hkCap && hkTarget === 'snip'
                          ? 'border-accent bg-accent/10 text-accent'
                          : hkActionValue('snip')
                            ? 'border-line bg-bg/40 text-accent hover:border-accent'
                            : 'border-dashed border-line bg-bg/20 text-sub hover:border-accent'
                      }`}
                    >
                      {hkCap && hkTarget === 'snip' ? hkPrev || t('hotkey_capture') : hkActionLabel('snip')}
                    </button>
                  </div>
                  <div className="mt-3 text-[11.5px] leading-5 text-sub">{t('hk_act_clear_hint')}</div>
                  {(hkCap && hkTarget === 'snip') || (hkMsg && hkTarget === 'snip') ? (
                    <div className={`mt-2 text-[11.5px] leading-5 ${hkCap ? 'text-sub' : hkMsg?.ok ? 'text-emerald-600' : 'text-red-600'}`}>
                      {hkCap ? t('hotkey_capture_hint') : hkMsg?.text}
                    </div>
                  ) : null}
                </section>
              </div>

              {/* 第 300 项：用户「设置里加个快捷键分区把已经快捷键弄进去」。
                  数据源直接用帮助弹窗那份 KB()，一处维护两处显示 ——
                  以前帮助页列着的键和代码对不上（Ctrl+F / Ctrl+Enter 写了没实现），
                  就是因为列表是手写第二份。这里再拼一行"当前唤起方式"：
                  唤起键可在上面切换，写死 Ctrl Ctrl 会骗人。 */}
              <div className="mt-4 rounded-lg border border-line bg-card p-4">
                <div className="text-[14px] font-medium text-ink">{t('sc_title')}</div>
                <div className="mt-0.5 text-[12.5px] leading-5 text-sub">{t('sc_tip')}</div>
                <div className="mt-3 space-y-1.5">
                  {([
                    [hkLabel(s.hotkey_mode), t('kb8')],
                    [hkLabel(detailMode), t('kb_detail')],
                    ...KB(webKeys, isMac)
                      .filter(([k]) => k !== 'Ctrl Ctrl')
                      .map(([k, v]) => [k, k.endsWith('+G') ? t('sc_g') : v] as [string, string]),
                  ] as [string, string][]).map(([k, v]) => (
                    <div key={k + v} className="flex items-start gap-2.5">
                      <kbd className="mt-[1px] h-6 min-w-[74px] shrink-0 whitespace-nowrap rounded border border-line bg-bg/60 px-2 text-center text-[11px] leading-[22px]">
                        {k}
                      </kbd>
                      <span className="text-[12.5px] leading-[22px] text-sub">{v}</span>
                    </div>
                  ))}
                </div>
                <div className="mt-3 flex items-center gap-2 border-t border-line/60 pt-3 text-[11.5px] leading-5 text-sub">
                  <span className="flex-1">{t('sc_more')}</span>
                  <button
                    type="button"
                    onClick={() => setSec('help')}
                    className="shrink-0 rounded-md border border-line bg-bg/60 px-2.5 py-1 text-[12px] text-ink transition-colors hover:border-accent hover:text-accent"
                  >
                    {t('sc_more_go')}
                  </button>
                </div>
              </div>
            </>
            )
          )}
          {/* 第 197 项：两个「自己冒出来」的开关。默认开（Listary 那种手感），
              嫌打扰的用户在这里关掉，不用去改 settings.json。 */}
          {sec === 'mini' && (
            <>
      {/* Windows 文件对话框钩子/资源管理器直接打字在 macOS 没有对应实现，
          这两项只在 Windows 显示；其余快搜窗设置由共享 /mini 页面直接读取。 */}
      {!isMac && (
        <>
      <Row title={t('auto_popup')}>
        <Toggle
          label={t('auto_popup_label')}
          on={s.auto_popup !== false}
          onClick={() => patch({ auto_popup: s.auto_popup === false })}
        />
      </Row>
      <Row title={t('type_search')}>
        <Toggle
          label={t('type_search_label')}
          on={s.type_search !== false}
          onClick={() => patch({ type_search: s.type_search === false })}
        />
      </Row>
        </>
      )}
      {/* 第 233 项：正文搜索从快搜窗按钮挪到这里（按钮点亮是主题蓝底，和两侧图标
          不协调）。默认开 —— 这是与 Listary 的主要差异，关掉就退回纯文件名搜索。 */}
      <Row title={t('body_search')}>
        <Toggle
          label={t('body_search_label')}
          on={s.body_search !== false}
          onClick={() => patch({ body_search: s.body_search === false })}
        />
      </Row>
      {/* 第 275 项：「最近记录」三件事收成一个小集合 —— 显不显示、紧凑不紧凑、显示几条。
          用户原话：「弄成一个小集合……还要弄个最近记录显不显示的按钮」。 */}
      <div className="mt-4 rounded-lg border border-line bg-card px-4 pb-1 pt-3 [&>div:last-child]:border-0">
        <div className="text-[14px] font-medium text-ink">{t('qs_home_group')}</div>
        <div className="mt-0.5 text-[12.5px] text-sub">{t('qs_home_group_tip')}</div>
        <Row title={t('qs_home_show')}>
          <Toggle
            label={t('qs_home_show_label')}
            on={s.qs_home_show !== false}
            onClick={() => patch({ qs_home_show: s.qs_home_show === false })}
          />
        </Row>
        <Row title={t('qs_home_compact')}>
          <Toggle
            label={t('qs_home_compact_label')}
            on={!!s.qs_home_compact}
            onClick={() => patch({ qs_home_compact: !s.qs_home_compact })}
          />
        </Row>
        <Row title={t('qs_home_count')}>
          <select
            value={String(s.qs_home_count ?? 2)}
            disabled={s.qs_home_show === false}
            onChange={(e) => patch({ qs_home_count: Number(e.target.value) })}
            className="rounded-md border border-line bg-bg/50 px-3 py-1.5 text-[13px] text-ink outline-none focus:border-accent disabled:opacity-50"
          >
            {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((n) => (
              <option key={n} value={n}>
                {t('qs_home_count_n').replace('{n}', String(n))}
              </option>
            ))}
          </select>
        </Row>
      </div>
      {/* 第 245 项：弹窗样式定稿为用户选中的方案1（带正文片段的卡片）。
          方案2（Listary 式紧凑表）下线。第 522 项：原来这里还留着一条带边框的
          「假下拉框」，看着像能点却是死的；改成一句说明文字，不再假装是个选项。 */}
      <div className="mt-3 px-1 text-[12.5px] leading-5 text-sub">
        {t('qs_style_note').replace('{v}', t('qs_style_1'))}
      </div>
            </>
          )}
          {/* 第 203 项：网络搜索引擎表 */}
          {sec === 'web' && (
            <WebSearchSection engines={s.web_search || []} defaults={s.web_search_defaults}
              onChange={(v) => patch({ web_search: v })} />
          )}
          {sec === 'network' && (
            <ProxySection
              mode={s.proxy_mode || 'system'}
              host={s.proxy_host || ''}
              port={Number(s.proxy_port) || 7890}
              pacUrl={s.proxy_pac_url || ''}
              onSave={(p) => patch(p)}
            />
          )}
          {sec === 'ai' && (
            <AiSection />
          )}
          {sec === 'sources' && (
            <DataSources />
          )}
          {sec === 'translate' && (
            <TranslateSection
              targetLang={s.trans_target_lang || 'auto'}
              onTargetLang={(lang) => patch({ trans_target_lang: lang })}
              live={s.trans_live !== false}
              onLive={(v) => patch({ trans_live: v })}
              engines={s.trans_engines || []}
              onEngines={(v) => patch({ trans_engines: v })}
              byokReady={s.trans_byok_ready}
            />
          )}
      {/* 外观（第 191 项）：主题配色 + 全局壁纸。
          这两块将来要整体切成 Pro，所以表现层收在 ui/appearance.tsx 一个组件里；
          现在按红线**全部免费**，这里不加任何门控。 */}
          {/* 第 358 项：「使用帮助」并进设置。这里只放「没法在设置项里表达」的东西：
              搜索语法、第一个词命令、其它操作入口；快捷键那张表留在「热键」页，
              两边不再各写一份（用户看截图后说「看起来有很多重复」）。 */}
          {/* 第 493 项：Listary「命令」页的全部关键字集中在这里。
              之前只有帮助页 4 条，用户根本不知道还有 mkdir / shutdown 这些。 */}
          {sec === 'commands' && (
            <>
              <div className="pb-1">
                {/* 页面标题原来跟别的分区不一样，是 accent 蓝；这一页用户点名要「像
                    索引范围那种黑」，而且旁边的「左栏显示」「文件搜索」本来就是墨色，
                    所以这里并进 text-ink，别的地方不动。 */}
                <div className="text-[13px] font-medium uppercase tracking-wide text-ink">{t('nav_commands')}</div>
                <div className="mt-1 text-[12.5px] leading-5 text-sub">{t('cmd_intro')}</div>
              </div>
              {/* 第 506 项：命令页改成 Listary 式紧凑表格。
                  之前每组一张大卡片、每行两行说明，14 条命令拉出一千多像素；
                  现在一张表、表头「关键字 / 命令 / 启用」，行高收到 30 出头。 */}
              {/* 第 564 项：整张表原来是不透明的 bg-card（浅色主题下就是一大块白），
                  跟「文件搜索」页那种透出浅蓝底的做法不一致。改成半透明卡片 + 柔一点的边框，
                  行悬停也相应减淡，底色就和文件搜索页一样了。 */}
              <div className="mt-3 overflow-hidden rounded-xl border border-line/60 bg-card/60">
                <div className="grid grid-cols-[104px_minmax(0,1fr)_64px] items-center gap-3 border-b border-line bg-bg/50 px-3 py-1.5 text-[10.5px] font-medium text-sub">
                  <span>{t('cmd_col_keyword')}</span>
                  <span>{t('cmd_col_command')}</span>
                  <span className="text-center">{t('cmd_col_enabled')}</span>
                </div>
                {(['file', 'shell', 'system'] as CmdGroup[]).map((g, gi) => (
                  <div key={g}>
                    <div
                      className={`bg-bg/40 px-3 py-1 text-[10.5px] font-medium text-sub/80 ${
                        gi > 0 ? 'border-t border-line/50' : ''
                      }`}
                    >
                      {t(CMD_GROUP_LABEL[g])}
                    </div>
                    {visibleCommands(isMac).filter((c) => c.group === g).map((c) => (
                      <div
                        key={c.id}
                        data-cmd-row={c.id}
                        className={`grid grid-cols-[104px_minmax(0,1fr)_64px] items-center gap-3 border-t border-line/40 px-3 py-[7px] transition-colors hover:bg-bg/40 ${
                          cmdOff.has(c.id) ? 'opacity-55' : ''
                        }`}
                      >
                        {/* 关键字列：原来是 accent 蓝，用户两次说「还是蓝色的」——
                            指的就是这一列（截图只截了它）。改成和描述同一支中性黑，
                            靠 font-mono + semibold 区分「这是要敲的字」，不再靠颜色。 */}
                        <code className="justify-self-start font-mono text-[11.5px] font-semibold text-[#0b0d12] dark:text-ink">
                          {c.id}
                        </code>
                        <div className="flex min-w-0 items-center gap-2">
                          {/* 用户反馈：命令页这列字看着发蓝，不像「索引范围」里那种黑。
                              根因有两层：--sb-ink 是 26/34/51（偏冷的近黑），卡片又是
                              bg-card/60 半透明，底下浅蓝透上来 + ClearType 彩边，
                              16px 下就显成藏蓝。这里直接换成中性黑，底色再蓝也读作黑；
                              深色主题仍走 text-ink，不然黑字压不住深底。 */}
                          <span className="shrink-0 text-[12.5px] leading-4 text-[#0b0d12] dark:text-ink">{t(isMac && c.descMac ? c.descMac : c.desc)}</span>
                          {c.arg && (
                            <span className="truncate font-mono text-[10.5px] text-sub/65">{c.usage}</span>
                          )}
                          {c.confirm && (
                            <span
                              className="shrink-0 rounded border border-amber-500/40 px-1.5 py-px text-[10px] text-amber-600 dark:text-amber-400"
                              title={t('cmd_foot')}
                            >
                              {t('cmd_badge_confirm')}
                            </span>
                          )}
                        </div>
                        <div className="flex justify-center">
                          <button
                            type="button"
                            role="checkbox"
                            aria-checked={!cmdOff.has(c.id)}
                            aria-label={`${c.id} ${t(cmdOff.has(c.id) ? 'cmd_disabled' : 'cmd_enabled')}`}
                            data-cmd-toggle={c.id}
                            title={t(cmdOff.has(c.id) ? 'cmd_disabled' : 'cmd_enabled')}
                            onClick={() => {
                              setCommandEnabled(c.id, cmdOff.has(c.id))
                              setCmdOff(disabledCommands())
                            }}
                            className="grid h-6 w-6 place-items-center rounded hover:bg-bg/60"
                          >
                            <span
                              className={`grid h-[15px] w-[15px] place-items-center rounded-[3px] border ${
                                cmdOff.has(c.id)
                                  ? 'border-line bg-card text-transparent'
                                  : 'border-accent/70 bg-accent text-white'
                              }`}
                            >
                              <IconCheck size={10} />
                            </span>
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                ))}
              </div>
              <div className="pt-3 text-[11.5px] leading-5 text-sub/70">{t('cmd_extra')}</div>
              <div className="pt-2 text-[11.5px] leading-5 text-sub/70">{t('cmd_foot')}</div>
            </>
          )}

          {sec === 'help' && (
            <>
              {/* 第 515 项：这一页原来把「命令」页那 16 条命令整份抄了一遍（CMDS() 直接
                  展开 COMMANDS），再加上三个蓝色主按钮和一块大蓝底手册卡，既重复又吵。
                  现在只留这一页独有的东西：手册入口、搜索语法、几个顺手操作、排错入口；
                  命令指回「命令」页，快捷键指回「热键」页，不再两边各维护一份。 */}

              <div className="pb-1">
                <div className="text-[15px] font-semibold text-ink">{t('help_title')}</div>
                <div className="mt-1 text-[12.5px] leading-5 text-sub">{t('help_intro')}</div>
              </div>

              <button
                type="button"
                data-manual-open="1"
                onClick={() => setManualOpen(true)}
                className="mt-4 flex w-full items-center gap-3 rounded-xl border border-line bg-card px-4 py-3 text-left transition-colors hover:border-accent/40 hover:bg-accent/[0.04]"
              >
                <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-accent/10 text-[13px] font-bold text-accent">
                  M
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-[13px] font-semibold text-ink">{t('help_manual')}</span>
                  <span className="mt-0.5 block text-[11.5px] leading-5 text-sub">{t('help_manual_tip')}</span>
                </span>
                <span className="shrink-0 text-[12px] font-medium text-accent">{t('help_manual_open')} →</span>
              </button>

              <div className="mt-6">
                <div className="pb-2 text-[12.5px] font-semibold text-ink">{t('help_qs')}</div>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {QS().map(([k, v]) => (
                    <div
                      key={k}
                      className="flex items-start gap-2.5 rounded-lg border border-line/60 bg-card px-3 py-2"
                    >
                      <code className="shrink-0 rounded bg-bg px-1.5 py-0.5 font-mono text-[11px] leading-4 text-accent">
                        {k}
                      </code>
                      <span className="min-w-0 text-[12px] leading-5 text-ink/85">{v}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="mt-6">
                <div className="pb-2 text-[12.5px] font-semibold text-ink">{t('help_more')}</div>
                <div className="grid grid-cols-2 gap-2 lg:grid-cols-4">
                  {MORE().map(([k, v]) => (
                    <div key={k} className="rounded-lg border border-line/60 bg-card px-3 py-2.5">
                      <div className="text-[12px] font-semibold text-ink">{k}</div>
                      <div className="mt-1 text-[11.5px] leading-[18px] text-sub">{v}</div>
                    </div>
                  ))}
                </div>
                <div className="pt-2 text-[11px] leading-5 text-sub/70">{t('help_more_tip')}</div>
              </div>

              <div className="mt-6">
                <div className="pb-2 text-[12.5px] font-semibold text-ink">{t('help_problem')}</div>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => onOpenWhy?.()}
                    className="rounded-lg border border-line bg-card px-3 py-1.5 text-[12px] text-ink transition-colors hover:border-accent/40 hover:text-accent"
                  >
                    {t('help_why')}
                  </button>
                  <button
                    type="button"
                    onClick={() => onReplayTour?.()}
                    className="rounded-lg border border-line bg-card px-3 py-1.5 text-[12px] text-ink transition-colors hover:border-accent/40 hover:text-accent"
                  >
                    {t('help_tour')}
                  </button>
                </div>
              </div>

              <div className="mt-6 space-y-1 border-t border-line/60 pt-3 text-[11px] leading-5 text-sub/80">
                <div>{t('help_cmd_moved')}</div>
                <div>{t('help_kb_hint')}</div>
              </div>

              <div className="pt-3 text-[11px] leading-5 text-sub/60">{t('help_foot')}</div>
            </>
          )}
      {sec === 'about' && (
        <AboutSection
          onSupport={() => onOpenSupport?.()}
          isMac={isMac}
          usage={usage}
          usageBusy={usageBusy}
          usageShow={usageShow}
          usageText={usageText}
          usageMsg={usageMsg}
          usageStateText={usageStateText}
          onUsageToggle={() => void usageToggle()}
          onUsagePreview={() => void usagePreview()}
        />
      )}

      {sec === 'appearance' && (
        <>
          <AppearanceSection palette={palette} onPalette={onPalette} wall={wall} onWall={onWall} />

          {/* 第 507 项：行高与界面字号都是纯视觉项，从「常规」挪到「外观」，
              和主题、壁纸放在一起；实时预览照旧。 */}
          <div className="pt-5 text-[13px] uppercase tracking-wide text-sub">{t('ap_display')}</div>

          {/* 第 411 项：结果列表行高。三档直接点，写进 settings.json 的 row_h，
              主列表立刻跟着变（用户嫌默认密密麻麻、截图看不清）。
              档位必须拉开：10/14 只差 8px 用户看不出来，改成 6/14/22。 */}
          <Row title={t('row_h')} tip={t('row_h_tip')}>
            <div className="flex flex-col items-end gap-2">
              <div className="flex gap-1.5">
                {[
                  { v: 6, k: 'row_h_compact' },
                  { v: 14, k: 'row_h_standard' },
                  { v: 22, k: 'row_h_loose' },
                ].map((o) => (
                  <button
                    key={o.v}
                    type="button"
                    onClick={() => patch({ row_h: o.v })}
                    className={`rounded-md border px-3 py-1.5 text-[12.5px] transition-colors ${
                      (s.row_h ?? 14) === o.v
                        ? 'border-accent bg-accent/10 text-accent'
                        : 'border-line bg-card text-ink hover:border-accent/60'
                    }`}
                  >
                    {t(o.k)}
                    <span className="ml-1 text-[11px] opacity-60">{o.v}px</span>
                  </button>
                ))}
              </div>
              {/* 第 415 项：实时示例行；点哪档，上下留白立刻跟着变。 */}
              <div className="w-[300px] max-w-full rounded-md border border-line bg-bg/60 p-1.5">
                <div
                  className="rounded bg-card px-2.5 transition-all duration-150"
                  style={{ paddingTop: rowPad, paddingBottom: rowPad }}
                >
                  <div className="truncate text-[13px] font-medium leading-5 text-ink">
                    {t('row_h_sample_name')}
                  </div>
                  <div className="truncate text-[11.5px] leading-4 text-sub">
                    {t('row_h_sample_snip')}
                  </div>
                </div>
                <div className="mt-1 text-right text-[10px] tabular-nums text-sub">
                  {t('row_h_sample_size')
                    .replace('{h}', String(rowPad))
                    .replace('{t}', String(rowSampleTotal))}
                </div>
              </div>
            </div>
          </Row>

          {/* 界面字号（用户原话：详情栏里的文件字还是看不清）。产品字号全是固定 px，
              逐个改不现实，所以直接对 html 做整体 zoom；四档拉开差距，选完立刻生效，
              写进 settings.json 的 ui_zoom，下次启动照旧。 */}
          <Row title={t('ui_zoom')} tip={t('ui_zoom_tip')}>
            <div className="flex flex-col items-end gap-2">
              <div className="flex gap-1.5">
                {[100, 110, 120, 130].map((v) => (
                  <button
                    key={v}
                    type="button"
                    onClick={() => patch({ ui_zoom: v })}
                    className={`rounded-md border px-3 py-1.5 text-[12.5px] tabular-nums transition-colors ${
                      (s.ui_zoom ?? 100) === v
                        ? 'border-accent bg-accent/10 text-accent'
                        : 'border-line bg-card text-ink hover:border-accent/60'
                    }`}
                  >
                    {v}%
                  </button>
                ))}
              </div>
              <div className="w-[300px] max-w-full rounded-md border border-line bg-bg/60 p-2">
                <div className="truncate text-[13px] font-medium leading-5 text-ink">
                  {t('ui_zoom_sample_name')}
                </div>
                <div className="mt-0.5 text-right text-[10px] text-sub">
                  {t('ui_zoom_sample')}
                </div>
              </div>
            </div>
          </Row>
        </>
      )}

      {/* 第 327 项：主界面左栏那三块（类型分类 / 文件夹分组 / 时间筛选）开不开。
          用户原话：「如果是 0 为什么要放到这里来，可以把这里在设置里面设置」——
          模板是给所有人用的，不是每个人都有 4 万个文件夹、每个词都有计数，
          所以：默认全开，谁嫌空谁关掉，关了也不影响已经选中的筛选值。 */}
      {sec === 'sidebar' && (
        <>
          <div className="pt-1 text-[13px] uppercase tracking-wide text-sub">{t('sb_group')}</div>
          <div className="pt-2 text-[14px] leading-7 text-sub">{t('sb_group_tip')}</div>
          <div className="mt-4 rounded-lg border border-line/70 bg-card/50 px-4 pb-1 pt-1">
            {([
              {
                key: 'sb_types',
                title: t('sb_types'),
                label: t('sb_types_label'),
                /* 第 337 项之前：类型分类默认开 */
                on: s.sb_types !== false,
                toggle: () => patch({ sb_types: s.sb_types === false }),
              },
              {
                key: 'sb_folders',
                title: t('sb_folders'),
                label: t('sb_folders_label'),
                /* 第 337 项：默认关（用户「这一堆感觉没啥用」）—— 打开才显示那 6 个顶层目录 */
                on: s.sb_folders === true,
                toggle: () => patch({ sb_folders: s.sb_folders !== true }),
              },
              {
                key: 'sb_time',
                title: t('sb_time'),
                label: t('sb_time_label'),
                /* 时间筛选默认开 */
                on: s.sb_time !== false,
                toggle: () => patch({ sb_time: s.sb_time === false }),
              },
              {
                key: 'sb_counts',
                title: t('sb_counts'),
                label: t('sb_counts_label'),
                /* 第 338 项：计数数字默认关，和 sbFromSettings 的 === true 对齐 */
                on: s.sb_counts === true,
                toggle: () => patch({ sb_counts: s.sb_counts !== true }),
              },
            ] as {
              key: string
              title: string
              label: string
              on: boolean
              toggle: () => void
            }[])
              /* 第 464 项：开项排前面，关项排后面 —— 第 522 项撤销这条例。
                 实测点完开关那一行立刻跳到上面去，想反悔得重新找位置，反而容易点错；
                 固定顺序（类型 / 文件夹 / 时间 / 计数）扫一眼就知道谁开谁关。 */
              .map((row) => (
                <Row key={row.key} title={row.title}>
                  <Toggle label={row.label} on={row.on} onClick={row.toggle} />
                </Row>
              ))}
            {/* 第 565 项返工：用户原话「这几种形式，弄成左栏里面的设置，用户可以自行
                切换。不再弄成开关，弄成点击后可以选项」—— 文件大小这一行原来是个开关，
                现在换成四选一的分段条：关 / 区间 / 短词 / 短词+区间。
                「关」写 sb_size = false，其余三档同时写 sb_size = true，老配置照旧能读。 */}
            <Row title={t('sb_size')} desc={t('sb_size_label')}>
              <div className="flex shrink-0 overflow-hidden rounded-md border border-line">
                {(['off', 'range', 'word', 'both'] as const).map((v) => {
                  const cur =
                    s.sb_size !== true
                      ? 'off'
                      : s.sb_size_style === 'range' || s.sb_size_style === 'word'
                        ? s.sb_size_style
                        : 'both'
                  const on = cur === v
                  return (
                    <button
                      key={v}
                      onClick={() => patch(v === 'off' ? { sb_size: false } : { sb_size: true, sb_size_style: v })}
                      className={`px-2.5 py-1.5 text-[12.5px] transition-colors ${
                        on ? 'bg-accent text-white' : 'text-sub hover:text-ink'
                      }`}
                    >
                      {t('sb_size_style_' + v)}
                    </button>
                  )
                })}
              </div>
            </Row>
          </div>
        </>
      )}

      {sec === 'files' && (
        <>
      {/* 第 544 项：页内分层导航（对标归一「外观」页的分段栏）。 */}
      <div className="mb-4 flex flex-wrap items-center gap-1 rounded-xl border border-line/60 bg-bg/50 p-1" role="tablist">
        {([['scope', t('filesub_scope')], ['types', t('filesub_types')], ['search', t('filesub_search')], ['tools', t('filesub_tools')]] as const).map(([k, lab]) => (
          <button
            key={k}
            type="button"
            role="tab"
            aria-selected={fsub === k}
            onClick={() => setFsub(k)}
            className={
              'flex-1 whitespace-nowrap rounded-lg px-3 py-1.5 text-[13px] transition-colors sm:flex-none ' +
              (fsub === k ? 'bg-card font-medium text-ink shadow-sm' : 'text-sub hover:text-ink')
            }
          >
            {lab}
          </button>
        ))}
      </div>

      <div className={fsub === 'scope' ? undefined : 'hidden'}>
      {/* 第 544 项：原来这里还有个「索引」小标题，中文写 uppercase 只是把字距拉开，
          纯占位。stats 本身一句话就说清了，直接当层首说明。 */}
      <div className="mb-3 text-[13px] leading-6 text-sub">
        {t('stats_line').split('{n}')[0]}<b className="text-ink">{stats.files.toLocaleString()}</b>{t('stats_line').split('{n}')[1].split('{m}')[0]}
        <b className="text-ink">{stats.docs.toLocaleString()}</b>{t('stats_line').split('{m}')[1]}
      </div>

      {/* 第 435 项（用户 12-04）：第 307 项的「点一下文件夹，对话框跟过去」
          是出厂行为，不再给开关（用户原话「应该不能关闭」），卡片整块撤掉；
          行为在 app_window._blank_jump_on 恒为 True。 */}

      {/* 第 544 项：文件诊断卡挪进「维护与诊断」层，索引范围层只留范围本身。 */}

      {/* 索引范围：文件名层扫了哪些盘、正文层收了哪些文件夹、哪些被排除。
          v0.9.46 起可以直接改 —— 之前只有「看」，用户发现范围不对根本改不了。
          保存只写 scope.json，不自动重扫：误点一下不该让几十万条索引重新跑一遍。 */}
      {cfg?.scope && (
        <div className="mt-4 rounded-xl border border-line/60 bg-card/60 p-5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[14px] font-semibold">{t('scope_title')}</span>
            {!editing ? (
              <div className="flex items-center gap-2">
                {/* 第 540 项：标题行原来挂「展开全部」——展开的是 include_dirs +
                    exclude_dirs 两份清单，左侧圈在 40 行时它几乎是这页最显眼的
                    东西，等于告诉用户「这里有 67 条你得管」。现在展开只服务于
                    「跳过规则」那一行，按钮跟着那一行放在下面，「修改」独占标题行。 */}
                <button onClick={() => beginEdit()} className="text-[13px] text-accent hover:underline">
                  {t('scope_edit')}
                </button>
              </div>
            ) : (
              <div className="flex items-center gap-2">
                <button
                  onClick={() => {
                    setEditing(false)
                    setScopeMsg(null)
                  }}
                  className="text-[13px] text-sub hover:underline"
                >
                  {t('scope_cancel')}
                </button>
                <button
                  onClick={saveScope}
                  disabled={saving}
                  className="rounded bg-accent px-1.5 py-[1px] text-[13px] text-white disabled:opacity-60"
                >
                  {saving ? '…' : t('scope_save')}
                </button>
              </div>
            )}
          </div>

          {editing && (
            <div className="pt-2">
              {/* 用户原话：「修改应该也要能修改索引范围，而不只是能修改排除范围」。
                  第 537 项把范围变成了黑名单制（全盘都扫、只维护排除），结果「修改」
                  里只剩一份排除清单，想「不索引 H 盘」只能自己拼一条 H:\ 手填。
                  这里补上范围本身：先选模式，auto 下给盘符勾选框（取消即写一条 D:\
                  进排除，和手填那条完全同一个语义），list 下才出文件夹清单。 */}
              <div className="flex flex-wrap items-center gap-2 pb-1 text-[13px]">
                <span className="font-medium text-ink">{t('scope_pick_title')}</span>
                <div className="flex overflow-hidden rounded border border-line/70">
                  {(['auto', 'list'] as const).map((m) => (
                    <button
                      key={m}
                      onClick={() => setEMode(m)}
                      className={`px-2 py-[2px] text-[12px] ${
                        eMode === m ? 'bg-accent text-white' : 'text-sub hover:text-ink'
                      }`}
                    >
                      {t(m === 'auto' ? 'scope_mode_auto' : 'scope_mode_list')}
                    </button>
                  ))}
                </div>
              </div>
              {/* auto：一个盘一行，取消勾选 = 这个盘不索引。写进去的就是 `D:\`，
                  和用户在下面手填完全同一条规则（exclude_dirs 是子串匹配）。 */}
              {eMode === 'auto' && (
                <div className="mt-1">
                  <div className="grid gap-x-3 gap-y-1 sm:grid-cols-2 xl:grid-cols-3">
                    {[...(cfg.scope.drives || [])]
                      .filter(([d]) => d !== '*')
                      .sort((a, b) => a[0].localeCompare(b[0]))
                      .map(([d]) => {
                        // Windows 的桶是 C:；macOS 的桶是绝对根（家目录 /
                        // Applications / 外接卷），不能再拼反斜杠。
                        const winDrive = /^[A-Za-z]:$/.test(d)
                        const root = isMac ? (d.endsWith('/') ? d : d + '/') : d + '\\'
                        const on = !eExcl.some((x) => x.trim().toLowerCase() === root.toLowerCase())
                        const lb = ((cfg?.scope?.labels || {}) as Record<string, string>)[d] || ''
                        const label = isMac
                          ? (d === '/Applications' ? 'Applications'
                            : d.startsWith('/Users/') ? '~' : d)
                          : (lb || d)
                        return (
                          <label
                            key={d}
                            className="flex min-w-0 cursor-pointer items-center gap-1.5 rounded px-1 py-[3px] hover:bg-bg/60"
                          >
                            <input
                              type="checkbox"
                              checked={on}
                              onChange={() =>
                                setEExcl((cur) =>
                                  on
                                    ? [...cur, root]
                                    : cur.filter((x) => x.trim().toLowerCase() !== root.toLowerCase()),
                                )
                              }
                              className="shrink-0 accent-[rgb(var(--sb-accent))]"
                            />
                            {/* Windows 盘符贴眼扫；macOS 直接显示路径根。 */}
                            <span className="shrink-0 font-mono text-[11.5px] text-sub/80">
                              {isMac ? (winDrive ? d : '') : root}
                            </span>
                            <span className="min-w-0 flex-1 truncate text-[12.5px]" title={lb || d}>
                              {label}
                            </span>
                          </label>
                        )
                      })}
                  </div>
                  <div className="pt-1 text-[12px] leading-4 text-sub/80">
                    {t(isMac ? 'scope_pick_tip_mac' : 'scope_pick_tip')}
                  </div>
                </div>
              )}
              {eMode === 'list' && (
                <>
              <div className="text-[13px] text-sub">
                <span className="font-medium text-ink">{t('scope_docs')}</span>
                <span className="ml-1.5">{t('scope_folders').replace('{n}', String(eDirs.length))}</span>
              </div>
              {/* 第 241 项：编辑态同样改成网格 + 限高滚动，否则 264 行把「添加目录」输入框
                  顶到几屏之外。 */}
              <ul className="mt-1 grid max-h-[300px] gap-x-3 gap-y-1 overflow-y-auto pr-1 sm:grid-cols-2 xl:grid-cols-3">
                {lDirs.map((p) => (
                  <li key={p} className="flex min-w-0 items-center gap-1.5">
                    <span className="min-w-0 flex-1 truncate font-mono text-[12px] leading-4 text-sub" title={p}>
                      {shortPath(p, 40)}
                    </span>
                    <button
                      onClick={() => setEDirs((cur) => cur.filter((x) => x !== p))}
                      title={t('scope_remove')}
                      aria-label={t('scope_remove')}
                      className="shrink-0 rounded px-1 text-[13px] text-sub hover:bg-line/60 hover:text-red-500"
                    >
                      ✕
                    </button>
                  </li>
                ))}
                {!lDirs.length && <li className="text-[12px] text-sub/70">{t('scope_need_one')}</li>}
              </ul>
              <div className="mt-1.5 flex gap-1">
                <input
                  value={dirIn}
                  onChange={(e) => setDirIn(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') {
                      e.preventDefault()
                      addDir()
                    }
                  }}
                  placeholder={t('scope_ph_dir')}
                  className="min-w-0 flex-1 rounded border border-line bg-bg px-1.5 py-[3px] font-mono text-[12px]"
                />
                <button
                  onClick={addDir}
                  className="shrink-0 rounded border border-line px-3 py-1.5 text-[13px] hover:border-accent"
                >
                  {t('scope_add_dir')}
                </button>
                {hasBridge && (
                  <button
                    onClick={pickFolder}
                    className="shrink-0 rounded border border-line px-3 py-1.5 text-[13px] hover:border-accent"
                  >
                    {t('scope_pick')}
                  </button>
                )}
              </div>

              {/* 第 294 项（B）：网络位置独立成块 —— 有标题、有示例、有「怎么拿到地址」的说明。
                  用户原话：「连我都不知道咋用，也不知道有这个功能」。 */}
              <div className="mt-3 rounded border border-line/70 bg-bg/40 p-2">
                <div className="flex items-center justify-between">
                  <span className="text-[13px]">
                    <span className="font-medium text-ink">{t('scope_net_title')}</span>
                    <span className="ml-1.5 text-sub">
                      {t('scope_net_count').replace('{n}', String(nDirs.length))}
                    </span>
                  </span>
                  <span className="rounded border border-line/70 px-1 py-[1px] text-[11px] text-sub">
                    Pro
                  </span>
                </div>
                <p className="mt-1 text-[12px] leading-4 text-sub/80">{t('scope_net_hint')}</p>
                <p className="mt-0.5 text-[12px] leading-4 text-sub/80">{t('scope_net_how')}</p>
                <ul className="mt-1 grid max-h-[140px] gap-x-3 gap-y-1 overflow-y-auto pr-1 sm:grid-cols-2">
                  {nDirs.map((p) => (
                    <li key={p} className="flex min-w-0 items-center gap-1.5">
                      <span className="shrink-0 rounded border border-line/60 bg-bg px-1 py-[1px] text-[11px] text-sub">
                        {t('scope_net_tag')}
                      </span>
                      <span className="min-w-0 flex-1 truncate font-mono text-[12px] leading-4 text-sub" title={p}>
                        {shortPath(p, 34)}
                      </span>
                      <button
                        onClick={() => setEDirs((cur) => cur.filter((x) => x !== p))}
                        title={t('scope_remove')}
                        aria-label={t('scope_remove')}
                        className="shrink-0 rounded px-1 text-[13px] text-sub hover:bg-line/60 hover:text-red-500"
                      >
                        ✕
                      </button>
                    </li>
                  ))}
                  {!nDirs.length && <li className="text-[12px] text-sub/70">{t('scope_net_none')}</li>}
                </ul>
                <div className="mt-1.5 flex gap-1">
                  <input
                    ref={netRef}
                    value={netIn}
                    onChange={(e) => setNetIn(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') {
                        e.preventDefault()
                        addNet()
                      }
                    }}
                    placeholder={t('scope_net_ph')}
                    className="min-w-0 flex-1 rounded border border-line bg-bg px-1.5 py-[3px] font-mono text-[12px]"
                  />
                  <button
                    onClick={addNet}
                    className="shrink-0 rounded border border-line px-3 py-1.5 text-[13px] hover:border-accent"
                  >
                    {t('scope_net_add')}
                  </button>
                </div>
              </div>
                </>
              )}

              <div className="pt-2.5 text-[13px] text-sub">
                <span className="font-medium text-ink">{t('scope_excl').replace('{n}', String(eExcl.length))}</span>
              </div>
              <div className="mt-1 flex flex-wrap gap-1">
                {eExcl.map((w) => (
                  <span
                    key={w}
                    className="flex items-center gap-1 rounded border border-line/60 bg-bg px-1.5 py-[1px] text-[12px] text-sub"
                  >
                    {w}
                    <button
                      onClick={() => setEExcl((cur) => cur.filter((x) => x !== w))}
                      title={t('scope_remove')}
                      aria-label={t('scope_remove')}
                      className="text-sub hover:text-red-500"
                    >
                      ✕
                    </button>
                  </span>
                ))}
                {!eExcl.length && <span className="text-[12px] text-sub/70">—</span>}
              </div>
              <div className="mt-1.5 flex gap-1">
                <input
                  value={exclIn}
                  onChange={(e) => setExclIn(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') {
                      e.preventDefault()
                      addExcl()
                    }
                  }}
                  placeholder={t('scope_ph_excl')}
                  className="min-w-0 flex-1 rounded border border-line bg-bg px-1.5 py-[3px] text-[12px]"
                />
                <button
                  onClick={addExcl}
                  className="shrink-0 rounded border border-line px-3 py-1.5 text-[13px] hover:border-accent"
                >
                  {t('scope_add_excl')}
                </button>
              </div>
              <div className="pt-1.5 text-[12px] leading-4 text-sub/80">{t('scope_edit_tip')}</div>
            </div>
          )}

          {!editing && (
            <>
              {/* 第 540 项：只读态照老牌搜索软件的「索引」页排 —— 一屏只看到
                  「扫了哪几个盘、各收多少条」，一行一个盘，跟资源管理器一个样。
                  原来这里是盘符小标签一行 + top 6 目录一网格 + 正文清单一段 +
                  67 条排除项铺满屏，四坨东西码在同一张卡片里，用户第一眼只会
                  觉得「这软件很复杂」，根本不会去读。 */}
              <div className="mt-2 overflow-hidden rounded-md border border-line/60 bg-bg/40">
                {/* 按盘符 A→Z 排（不是按条目数）：用户找的是「我的 D 盘」，
                    不是「第 40,749 条在哪个盘」。`*` 是非盘符桶，永远垫底。 */}
                {[...cfg.scope.drives]
                  .sort((a, b) => (a[0] === '*' ? 1 : b[0] === '*' ? -1 : a[0].localeCompare(b[0])))
                  .map(([d, n], i) => {
                  const lb = ((cfg?.scope?.labels || {}) as Record<string, string>)[d] || ''
                  const title = d === '*' ? t('scope_other') : lb || d
                  return (
                    <div
                      key={d}
                      className={
                        'flex items-center gap-2.5 px-2.5 py-[6px] text-[13px] ' +
                        (i ? 'border-t border-line/40' : '')
                      }
                    >
                      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" className="shrink-0 text-sub/80">
                        <rect x="3" y="6.5" width="18" height="11" rx="2" stroke="currentColor" strokeWidth="1.6" />
                        <circle cx="7.4" cy="12" r="1.05" fill="currentColor" />
                        <path d="M12.6 10.9h5.2M12.6 13.1h3.4" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
                      </svg>
                      <span className="min-w-0 flex-1 truncate" title={title}>
                        {title}
                      </span>
                      {lb && (
                        <span className="shrink-0 font-mono text-[12px] text-sub">{d === '*' ? '' : d}</span>
                      )}
                      <span className="w-[70px] shrink-0 text-right tabular-nums text-[12px] text-sub/80">
                        {n.toLocaleString()}
                      </span>
                    </div>
                  )
                })}
              </div>

          {/* 第 294 项（B/C/D）：只读态也要让人知道「网络位置」这回事。
              B：只加一行小字 → 用户「没看到」；C：做成 accent 边框卡片 + 实心按钮 →
              用户「太突兀了，跟周围完全格格不入」。周围这一页是浅灰卡片 + 13px 小标题 +
              `xx · 数字` 的灰字 + 右上角 `text-accent hover:underline` 的文字链接，
              所以这里回到同一套排版：一行标题（Pro 用和盘符一样的浅灰细边角标）、
              右侧一个文字链接「添加网络位置」。不抢眼，但和「修改」并排，一眼能找到。 */}
          {(() => {
            const nets = cfg.scope.include_dirs.filter((p) => p.startsWith('\\\\') || p.startsWith('//'))
            return (
              <div className="mt-3 flex items-baseline justify-between gap-3">
                <div className="min-w-0 text-[13px] leading-5 text-sub">
                  <span className="font-medium text-ink">{t('scope_net_title')}</span>
                  <span className="ml-1.5 rounded border border-line/60 bg-bg px-1 py-[1px] text-[11px]">
                    Pro
                  </span>
                  <span className="ml-1.5">
                    {nets.length
                      ? t('scope_net_count').replace('{n}', String(nets.length))
                      : t('scope_net_none_hint')}
                  </span>
                  {nets.length > 0 && (
                    <span className="ml-1.5 font-mono text-[12px] text-sub/80" title={nets.join('  ')}>
                      {nets.map((p) => shortPath(p, 26)).join(' · ')}
                    </span>
                  )}
                </div>
                <button
                  onClick={() => beginEdit(true)}
                  className="shrink-0 text-[13px] text-accent hover:underline"
                >
                  {t('scope_net_add')}
                </button>
              </div>
            )
          })()}

          {/* 正文层：一句话说完「全盘都收了、收了多少篇」，不再列文件夹。 */}
          <div className="pt-2 text-[13px] text-sub">
            <span className="font-medium text-ink">{t('scope_docs')}</span>
            <span className="ml-1.5">
              {scopeAuto
                ? t('scope_body_all').replace('{n}', String(cfg.scope.body_roots ?? cfg.scope.drives.length))
                : t('scope_folders').replace(
                    '{n}',
                    String(
                      cfg.scope.include_dirs.filter(
                        (p) => !p.startsWith('\\\\') && !p.startsWith('//'),
                      ).length,
                    ),
                  )}
              {' · '}
              {cfg.scope.docs.toLocaleString()}
            </span>
          </div>

          {/* 第 540 项：跳过规则压成一行灰字，67 条排除默认不露脸 ——
              想核对就点「展开全部」。这一行是「为什么有文件搜不到」的答案，
              留着比删掉强，但不能让它占据首屏。 */}
          <div className="mt-1 flex flex-wrap items-baseline gap-x-1.5 text-[12px] leading-4 text-sub/80">
            <span>{t('scope_excl').replace('{n}', String(cfg.scope.exclude_dirs.length))}</span>
            <span className="text-sub/40">·</span>
            <span>
              {cfg.scope.rules.size_limit > 0
                ? t('scope_rules')
                    .replace('{e}', String(cfg.scope.rules.ext))
                    .replace('{s}', String(Math.round(cfg.scope.rules.size_limit / 1073741824)))
                : t('scope_rules_nolimit').replace('{e}', String(cfg.scope.rules.ext))}
            </span>
            {cfg.scope.exclude_dirs.length > 0 && (
              <button onClick={() => setScopeOpen((v) => !v)} className="ml-0.5 text-accent hover:underline">
                {scopeOpen ? t('scope_less') : t('scope_more')}
              </button>
            )}
          </div>

          {scopeOpen && cfg.scope.exclude_dirs.length > 0 && (
            <div className="mt-1.5 rounded border border-line/50 bg-bg/40 p-2">
              <ul className="grid max-h-[180px] gap-1 overflow-y-auto sm:grid-cols-2 xl:grid-cols-3">
                {cfg.scope.exclude_dirs.map((w) => (
                  <li
                    key={w}
                    className="min-w-0 truncate rounded border border-line/50 bg-bg px-1.5 py-[1px] font-mono text-[11.5px] leading-4 text-sub"
                    title={w}
                  >
                    {w}
                  </li>
                ))}
              </ul>
              {cfg.scope.rules.audio_min_seconds ? (
                <div className="mt-1.5 text-[12px] leading-4 text-sub/70">
                  {t('scope_rules_media')
                    .replace('{s}', String(cfg.scope.rules.audio_min_seconds))
                    .replace('{n}', String(cfg.scope.rules.software_dirs ?? 0))}
                </div>
              ) : null}
            </div>
          )}
            </>
          )}

          {/* 第 544 项：文件类型表与 USN 块原来塞在「索引范围」卡里，正是这条页
             首屏被撑到三屏的主因。两者各自成层，见下方 types / tools 分组。 */}

          {(scopeMsg || upd) && (
            <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1 pt-2 text-[12px] leading-4" role="status">
              {scopeMsg && (
                <span className={scopeMsg.ok ? 'text-accent' : 'text-red-500'}>{scopeMsg.text}</span>
              )}
              {scopeMsg?.ok && !editing && !upd && (
                <button onClick={runUpd} className="text-[12px] text-accent hover:underline">
                  {t('scope_upd_now')}
                </button>
              )}
              {upd?.busy && (
                <span className="text-sub">
                  {t('scope_updating')}
                  {upd.total ? ` ${upd.done}/${upd.total}` : ''}
                </span>
              )}
              {upd?.finished && <span className="text-accent">{t('scope_updated')}</span>}
            </div>
          )}
        </div>
      )}

      </div>

      {/* 第 544 项 · 第二层：文件类型（第 435 项，照 Gety 的「本地文件 → 文件类型」） */}
      <div className={fsub === 'types' ? undefined : 'hidden'}>
        <FileTypesSection />
      </div>

      {/* 第 544 项 · 第三层：搜索与正文 —— 语义检索 + 保存的搜索 + 多库 + 整本 OCR */}
      <div className={fsub === 'search' ? undefined : 'hidden'}>
        {/* 第 489 项：本地语义检索不只给 AI 用 —— 主窗口、快搜窗和
            SearchLocalFiles 都会补语义结果，所以放搜索侧而不是 AI 接入。 */}
        <SemanticSettings />
        {/* 第 553 项：OCR 显卡加速（DirectML 运行时单独导入，CPU 永远兜底）。
            macOS 没有 DirectML，这一块直接不画。 */}
        {!isMac && <OcrAccelSettings />}
        {/* 第 294 项（G）：整本 OCR / 保存的搜索 / 多库都在 ExtrasPanel 里。 */}
        <ExtrasPanel
          onPickSearch={onPickSearch}
          currentQ={currentQ}
          onRefreshed={onRefreshed}
          onOpenOcr={onOpenOcr}
          ocrRunning={ocrRunning}
        />
      </div>

      {/* 第 544 项 · 第四层：维护与诊断 —— 诊断 / 全卷索引权限 / 重扫体检 */}
      <div className={fsub === 'tools' ? undefined : 'hidden'}>
        {/* 第 492 项：Gety 式文件诊断卡。设置里给一个明确入口，
            点「诊断」打开「为什么搜不到」，里面可以拖文件或选文件。 */}
        {onOpenWhy && (
          <div data-filediag-card="1" className="flex items-center justify-between gap-3 rounded-xl border border-line/60 bg-card/60 p-5">
            <div className="min-w-0">
              <div className="text-[14px] font-semibold text-ink">{t('fdiag_title')}</div>
              <div className="mt-1 text-[12px] leading-5 text-sub">{t('fdiag_card_hint')}</div>
            </div>
            <button
              type="button"
              onClick={() => onOpenWhy()}
              className="shrink-0 rounded-md bg-accent px-3 py-1.5 text-[12.5px] font-medium text-white hover:opacity-90"
            >
              {t('fdiag_check')}
            </button>
          </div>
        )}

        {/* 第 530 项：全卷实时索引（USN Journal）状态 + 提权重启 + 开机即管理员。
            macOS 没有 USN / 管理员计划任务，这一块不画。 */}
        {!isMac && <UsnSection />}

        {/* 维护工具是常用操作：看完扫了哪些盘，下一步就是重扫 / 体检。 */}
        <Maintenance onDone={onRefreshed} extra={previewCare} />
      </div>
        </>
      )}
          </div>
        </div>
      </div>

      {manualOpen && createPortal(
        <div
          data-manual-modal="1"
          role="dialog"
          aria-modal="true"
          aria-label={t('help_manual')}
          className="fixed inset-0 z-[200] flex items-center justify-center p-3 sm:p-5"
        >
          <button
            type="button"
            aria-label={t('close')}
            onClick={() => setManualOpen(false)}
            className="absolute inset-0 cursor-default bg-black/45"
          />
          <div className="relative flex h-[92vh] w-[min(1240px,96vw)] flex-col overflow-hidden rounded-xl border border-line bg-card shadow-2xl">
            <div className="flex shrink-0 items-center justify-between gap-2 border-b border-line px-4 py-2.5">
              <div className="min-w-0">
                <div className="truncate text-[14px] font-semibold text-ink">{t('help_manual')}</div>
                <div className="truncate text-[11px] text-sub">v0.9.85 · 2026-12-08</div>
              </div>
              <div className="flex shrink-0 items-center gap-1.5">
                <a
                  href="./manual.html"
                  target="_blank"
                  rel="noopener"
                  className="rounded-md border border-line px-2.5 py-1.5 text-[12px] text-sub hover:border-accent hover:text-accent"
                >
                  {t('manual_browser')}
                </a>
                <button
                  type="button"
                  onClick={() => setManualOpen(false)}
                  className="rounded-md border border-line px-2.5 py-1.5 text-[12px] text-sub hover:border-accent hover:text-accent"
                >
                  {t('close')}
                </button>
              </div>
            </div>
            <iframe
              src="./manual.html"
              title={t('help_manual')}
              className="min-h-0 w-full flex-1 border-0 bg-white"
            />
          </div>
        </div>,
        document.body,
      )}
    </aside>
  )
}

/* --------- 常规：兼容模式 / 设置备份 / 错误日志（截图对标，全部免费） --------- */
const LEVEL_STYLE: Record<HealthItem['level'], { dot: string; tag: string; text: string }> = {
  FAIL: { dot: 'bg-red-500', tag: 'border-red-500/50 text-red-500', text: 'text-red-500' },
  WARN: { dot: 'bg-amber-500', tag: 'border-amber-500/50 text-amber-600', text: 'text-amber-600' },
  OK: { dot: 'bg-emerald-500', tag: 'border-emerald-500/40 text-emerald-600', text: 'text-sub' },
  INFO: { dot: 'bg-slate-400', tag: 'border-line text-sub', text: 'text-sub' },
}
const LEVEL_ORDER: HealthItem['level'][] = ['FAIL', 'WARN', 'OK', 'INFO']

/** 环境体检（第 172 项）。
 *
 *  后端 env_check.probe_all/judge 早就有完整探测（WebView2 / 数据目录 / 屏幕缩放 /
 *  数据库 quick_check / 端口…），但前端一直没显示，用户只能翻 debug.log。
 *  这里把 `issues` 直接铺开：每条带一句人话和一条修复建议，出问题能自己先查一遍。
 */
export function HealthPanel() {
  const [st, setSt] = useState<Health | null>(null)
  const [busy, setBusy] = useState(false)
  const [copied, setCopied] = useState(false)
  // 第 281 项：全库校验是慢动作，单独一个后台任务（体检里不再跑 quick_check）
  const [vf, setVf] = useState<VerifyState | null>(null)
  const [vfBusy, setVfBusy] = useState(false)

  const loadVf = () =>
    getVerify()
      .then((d) => setVf(d))
      .catch(() => setVf(null))

  const startVerify = () => {
    setVfBusy(true)
    runVerify()
      .then(() => loadVf())
      .catch(() => {})
      .finally(() => setVfBusy(false))
  }

  useEffect(() => {
    void loadVf()
  }, [])
  useEffect(() => {
    if (!vf?.running) return
    const id = window.setInterval(() => void loadVf(), 3000)
    return () => window.clearInterval(id)
  }, [vf?.running])

  const vfText = (): string => {
    if (vf?.running) return t('iv_running').replace('{n}', String(vf.started_s || 0))
    const last = vf?.last
    if (!last?.at) return t('iv_none')
    if (last.state === 'busy') return t('iv_busy')
    if (last.ok) {
      const s = Math.round(Number(last.elapsed || 0))
      return (last.stale ? t('iv_stale') : t('iv_ok'))
        .replace('{at}', last.at)
        .replace('{s}', String(s))
    }
    return t('iv_bad').replace('{st}', String(last.state || '?'))
  }

  const run = (force: boolean, deep = false) => {
    setBusy(true)
    setCopied(false)
    getHealth(force, getLang(), deep)
      .then((d) => setSt(d))
      .catch(() => setSt({ ok: false, msg: 'request failed' }))
      .finally(() => setBusy(false))
  }
  useEffect(() => {
    run(false)
  }, [])

  const items = useMemo(() => {
    const list = st?.issues || []
    return [...list].sort(
      (a, b) => LEVEL_ORDER.indexOf(a.level) - LEVEL_ORDER.indexOf(b.level),
    )
  }, [st])

  const bad = items.filter((x) => x.level === 'FAIL').length
  const warn = items.filter((x) => x.level === 'WARN').length

  const copyAll = async () => {
    try {
      await copyText(st?.text || '')
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1600)
    } catch {
      setCopied(false)
    }
  }

  return (
    <div className="mt-1 rounded-lg border border-line/70 bg-card/50 p-2.5">
      <div className="mb-1.5 flex flex-wrap items-center gap-2">
        <span className="text-[12px] font-semibold">{t('hc_title')}</span>
        {st?.ok && (
          <span
            className={`rounded px-1.5 py-0.5 text-[10px] ${
              bad ? 'bg-red-500 text-white' : warn ? 'bg-amber-500 text-white' : 'border border-line text-sub'
            }`}
          >
            {bad || warn
              ? t('hc_need').replace('{n}', String(bad + warn))
              : t('hc_all_ok')}
          </span>
        )}
        <button
          disabled={busy}
          onClick={() => run(true)}
          className="ml-auto rounded border border-line px-1.5 py-0.5 text-[11px] hover:bg-card disabled:opacity-60"
        >
          {busy ? t('hc_checking') : t('hc_run')}
        </button>
        <button
          disabled={busy}
          title={t('hc_deep_hint')}
          onClick={() => run(true, true)}
          className="rounded border border-line px-1.5 py-0.5 text-[11px] hover:bg-card disabled:opacity-60"
        >
          {busy ? t('hc_checking') : t('hc_deep')}
        </button>
        <button
          disabled={busy || !st?.ok}
          onClick={() => void copyAll()}
          className="rounded border border-line px-1.5 py-0.5 text-[11px] hover:bg-card disabled:opacity-60"
        >
          {copied ? t('hc_copied') : t('hc_copy')}
        </button>
        <button
          disabled={vfBusy || !!vf?.running}
          title={t('iv_run_hint')}
          onClick={startVerify}
          className="rounded border border-line px-1.5 py-0.5 text-[11px] hover:bg-card disabled:opacity-60"
        >
          {vf?.running ? t('iv_running_short') : t('iv_run')}
        </button>
      </div>
      <div className="mb-1.5 text-[10px] leading-4 text-sub/80">{t('hc_hint')}</div>
      <div className="mb-1.5 text-[10px] leading-4 text-sub">
        <span className="rounded border border-line/70 px-1 text-[9.5px]">{t('iv_label')}</span>{' '}
        {vfText()}
      </div>

      {!st && <div className="text-[11px] text-sub">{t('hc_checking')}</div>}
      {st && !st.ok && (
        <div className="text-[11px] text-red-500">
          {t('hc_fail')}：{st.msg || 'unknown'}
        </div>
      )}
      {st?.ok && (
        <div className="space-y-1">
          {items.map((x) => {
            const c = LEVEL_STYLE[x.level] || LEVEL_STYLE.INFO
            return (
              <div key={x.key} className="flex items-start gap-1.5">
                <span className={`mt-[6px] h-1.5 w-1.5 shrink-0 rounded-full ${c.dot}`} />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-baseline gap-1.5">
                    <span className={`text-[11.5px] ${c.text}`}>{x.title}</span>
                    <span className={`rounded border px-1 text-[9.5px] ${c.tag}`}>{x.level}</span>
                  </div>
                  {x.detail && (
                    <div className="text-[10px] leading-4 text-sub/80">{x.detail}</div>
                  )}
                  {x.fix && (
                    <div className="text-[10px] leading-4 text-accent/90">
                      {t('hc_fix')}：{x.fix}
                    </div>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

/** 后端 diagnose 的 reason 是中文枚举（库里就这么存的），展示时按语言映射（第 174 项）。
 *  未收录的新 reason 原样显示，不会变成空白。 */
const whyText = (why: string): string => {
  switch (why) {
    case '无文本':
      return t('why_notext')
    case '空文件':
      return t('why_empty')
    case '临时文件':
      return t('why_temp')
    case 'doc 旧版格式，需另存为 docx/xlsx/pptx':
      return t('why_doc_old')
    case 'ppt 旧版格式，需另存为 docx/xlsx/pptx':
      return t('why_ppt_old')
    case '加密':
      return t('why_enc')
    default:
      return why
  }
}

/** 错误日志（第 181 项）：从设置里抽出来，成为能独立渲染的组件。
 *
 * 为什么抽：它原来长在 CarePanel 里，所以「体检」「报错」只能点进设置才看得见。
 * 现在顶栏那个「体检与报错」按钮直接把两块都拿出来，自己开弹窗 ——
 * 组件自包含 state（不再依赖 CarePanel 的 st/busy/msg），两处渲染互不干扰。
 */
export function ErrorLogPanel() {
  const [st, setSt] = useState<ErrState | null>(null)
  const [collect, setCollect] = useState(true)
  const [ingest, setIngest] = useState(false)
  const [preview, setPreview] = useState('')
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)
  const [fbOpen, setFbOpen] = useState(false)
  const [fbText, setFbText] = useState('')

  const reload = () => {
    getErrlog()
      .then((r) => {
        setSt(r)
        setCollect(r.conf.collect)
        // 只取「开发者是否配置好接收端」这个布尔值，地址永远不回传前端
        setIngest(r.conf.ingest)
        setPreview(r.preview || '')
      })
      .catch(() => {})
  }
  useEffect(reload, [])

  const run = async (fn: () => Promise<void>) => {
    setBusy(true)
    setMsg('')
    try {
      await fn()
    } catch {
      setMsg(t('ex_fail'))
    }
    setBusy(false)
    reload()
  }

  const saveConf = (v?: boolean) => run(async () => {
    const r = await errOp('set', { collect: typeof v === 'boolean' ? v : collect })
    setMsg(r.ok ? t('ex_ok') : t('bk_fail').replace('{e}', r.err || ''))
  })

  const doOp = (op: string) => run(async () => {
    if ((op === 'export' || op === 'send' || op === 'preview') && !st?.items.length) {
      setMsg(t('err_no_report'))
      return
    }
    const r = await errOp(op)
    if (r.text) setPreview(r.text)
    if (op === 'export') setMsg(r.ok ? r.path || t('ex_ok') : t('ex_fail'))
    else if (op === 'send') setMsg(r.ok ? t('ex_ok') : t('err_send_local').replace('{e}', r.err || ''))
    else if (op === 'clear') setMsg(t('ex_ok'))
  })

  return (
    <div>
      {/* 这个 id 是「反馈 / 报错」的落点（第 175 / 178 项）：必须挂在错误报告块本身，
          挂在 CarePanel 外框上会滚到「常规」顶部，错误日志仍在下面看不见 */}
      <div id="feedback" className="mt-3 mb-1 text-[11px] font-semibold">{t('er_title')}</div>
      <div className="mb-2 text-[10px] leading-4 text-sub">{t('err_hint')}</div>
      <label className="flex items-center gap-2 py-1 text-[11px]">
        <input type="checkbox" checked={collect}
          onChange={(e) => { const v = e.target.checked; setCollect(v); void saveConf(v) }} />
        {t('err_collect')}
      </label>
      <div className="mb-2 rounded-md bg-card/60 px-2 py-1.5 text-[10px] leading-4 text-sub">
        {t('err_collect_hint')}
      </div>
      {!ingest && (
        <div className="mb-1 text-[10px] leading-4 text-sub">{t('err_no_ingest')}</div>
      )}
      <div className="mt-1.5 flex flex-wrap gap-1.5">
        <button disabled={busy} onClick={() => { setFbOpen(v => !v); setMsg('') }}
          className="rounded-md bg-accent px-2 py-1 text-[11px] text-white hover:opacity-90">
          {t('err_fb_open')}
        </button>
        <button disabled={busy || !ingest} onClick={() => void doOp('send')}
          className="rounded-md border border-line px-2 py-1 text-[11px] hover:bg-card">{t('err_send')}</button>
        <button disabled={busy} onClick={() => void doOp('export')}
          className="rounded-md border border-line px-2 py-1 text-[11px] hover:bg-card">{t('err_export')}</button>
      </div>
      {fbOpen && (
        <div className="mt-1.5 rounded-md border border-line bg-card/40 p-2">
          <div className="mb-1 text-[10px] leading-4 text-sub">{t('err_fb_hint')}</div>
          <textarea value={fbText} onChange={(e) => setFbText(e.target.value)}
            placeholder={t('err_fb_ph')} maxLength={2000} rows={3}
            className="w-full rounded-md border border-line bg-card px-2 py-1 text-[11px]" />
          <div className="mt-1.5 flex gap-1.5">
            <button disabled={busy || !fbText.trim()}
              onClick={() => void run(async () => {
                const r = await errOp('feedback', { text: fbText })
                if (r.ok) { setFbText(''); setFbOpen(false); setMsg(t('ex_ok')) }
                else setMsg(t('bk_fail').replace('{e}', r.err || ''))
              })}
              className="rounded-md bg-accent px-2 py-1 text-[11px] text-white disabled:opacity-60">{t('err_fb_save')}</button>
            <button disabled={busy} onClick={() => { setFbOpen(false); setFbText('') }}
              className="rounded-md border border-line px-2 py-1 text-[11px] hover:bg-card">{t('err_fb_cancel')}</button>
          </div>
        </div>
      )}
      <div className="mt-1.5 text-[10px] text-sub">
        {t('err_count').replace('{n}', String(st?.items.length || 0))}
        {' · '}{t('err_last').replace('{n}', String(st?.conf.sent || 0))}
      </div>
      {!fbOpen && !st?.items.length && (
        <div className="mt-1 text-[10px] leading-4 text-sub">{t('err_no_report')}</div>
      )}
      <pre className="mt-1.5 max-h-36 overflow-auto rounded-md border border-line bg-card/40 p-2 text-[10px] leading-4 whitespace-pre-wrap">
        {preview || t('err_empty')}
      </pre>
      {msg && <div className="pt-2 text-[12px] leading-5 text-accent">{msg}</div>}
    </div>
  )
}

/** 体检与报错（第 181 项）：一个独立弹窗，不再往设置里跳。
 *
 * 用户的原话是「点击后不要跑到设置里面去，他自己要能显示出来」——
 * 原来这两块都长在设置抽屉的「更多设置」折叠里，出问题时要从顶栏点进设置、
 * 再展开更多、再往下翻，等于藏起来。现在点一下直接开这个弹窗。
 *
 * 两块内容都是现成组件（HealthPanel / ErrorLogPanel），这里只负责排版：
 * 体检在上（先看有没有硬故障），性能在中（再看是不是机器/进程吃紧），
 * 错误日志在下（最后看要不要上报）。性能监控第 491 项从详情栏并入。
 */
export function DiagnosticsModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  // GitHub 议题入口从「关于」搬到这里（第 184 项）：报错的人不会先去关于页翻链接。
  // 地址仍来自 /api/ping（后端常量），点开走 /api/open_url 白名单；打不开就复制。
  const [issues, setIssues] = useState('')
  const [copied, setCopied] = useState(false)
  useEffect(() => {
    if (!open) return
    getPing()
      .then((p) => setIssues(p.issues || ''))
      .catch(() => {})
  }, [open])
  if (!open) return null
  return (
    <Modal title={t('diag_title')} onClose={onClose} width={620}>
      <div className="text-[11px] leading-4 text-sub">{t('diag_hint')}</div>
      <div className="mt-3">
        <HealthPanel />
      </div>
      <div className="mt-4">
        <PerfPanel />
      </div>
      <div className="mt-4 border-t border-line pt-3">
        <ErrorLogPanel />
      </div>
      {issues && (
        <div className="mt-3 flex items-center gap-2 rounded-md border border-line/70 px-2.5 py-1.5">
          <span className="min-w-0 text-[11px] leading-4 text-sub">{t('diag_issue_hint')}</span>
          <button
            onClick={async () => {
              const ok = await openUrl(issues)
              if (!ok) {
                copyText(issues)
                setCopied(true)
              }
            }}
            title={issues}
            className="ml-auto shrink-0 rounded-md border border-line px-2 py-0.5 text-[11px] hover:border-accent hover:text-ink"
          >
            {copied ? t('hc_copied') : t('about_issues')}
          </button>
        </div>
      )}
    </Modal>
  )
}

/** 「为什么搜不到」弹窗（第 187 项）。
 *
 * 这块原来是设置 → 更多设置 → 索引诊断，帮助里的按钮只负责「跳到设置再滚过去」——
 * 那个 scrollIntoView 还踩过坑（诊断块在折叠的 <details> 里，滚了等于没滚）。
 * 用户现在的意思很明确：帮助里已经有按钮了，就别往设置里绕。点了直接弹这个。
 *
 * 自包含 state：自己拉 /api/diagnose、自己重试，不依赖设置那边的任何状态。
 */
/** 第 492 项：文件诊断工具（参考 Gety 的拖文件体检）。
 *
 * 和上面的「为什么搜不到」按关键词体检不同：这里只看一个具体文件，
 * 先查文件名索引有没有它，再查正文为什么没进，最后把挡路的规则逐条列出来。
 */
function FileDiagTool({ onAction }: { onAction?: (a: string) => void }) {
  const [path, setPath] = useState('')
  const [res, setRes] = useState<FileDiagResult | null>(null)
  const [busy, setBusy] = useState(false)
  const [drag, setDrag] = useState(false)
  const [msg, setMsg] = useState('')

  const run = async (payload: { path?: string; name?: string; size?: number; mtime?: number }) => {
    if (busy) return
    setBusy(true)
    setMsg('')
    try {
      const r = await diagnoseFile(payload)
      setRes(r)
      if (!r.ok) setMsg(r.err || t('ex_fail'))
      else if (r.path) setPath(r.path)
    } catch {
      setMsg(t('ex_fail'))
    }
    setBusy(false)
  }

  const choose = async () => {
    const p = await pickFile()
    if (p) {
      setPath(p)
      void run({ path: p })
    } else {
      setMsg(t('fdiag_need_path'))
    }
  }

  const onDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    setDrag(false)
    const f = e.dataTransfer.files?.[0]
    if (!f) return
    const full = (f as File & { path?: string }).path
    if (full) {
      setPath(full)
      void run({ path: full })
    } else {
      // WebView2 里拖入的 File 没有绝对路径，用文件名+大小+修改时间反查索引。
      void run({ name: f.name, size: f.size, mtime: f.lastModified / 1000 })
    }
  }

  const color = (s: string) =>
    s === 'ok' ? 'text-green-600' : s === 'warn' ? 'text-amber-600' : s === 'fail' ? 'text-red-500' : 'text-sub'

  return (
    <div data-file-diag="1" className="rounded-lg border border-line/70 p-3">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="text-[13px] font-medium">{t('fdiag_title')}</div>
          <div className="mt-0.5 text-[11px] leading-4 text-sub">{t('fdiag_hint')}</div>
        </div>
        <button
          type="button"
          disabled={busy}
          onClick={() => void choose()}
          className="shrink-0 rounded-md bg-accent px-3 py-1.5 text-[12px] font-medium text-white hover:opacity-90 disabled:opacity-60"
        >
          {t('fdiag_pick')}
        </button>
      </div>

      <div
        onDragOver={(e) => {
          e.preventDefault()
          setDrag(true)
        }}
        onDragLeave={() => setDrag(false)}
        onDrop={onDrop}
        onClick={() => void choose()}
        className={`mt-3 grid min-h-[112px] cursor-pointer place-items-center rounded-lg border-2 border-dashed px-4 py-5 text-center transition-colors ${
          drag ? 'border-accent bg-accent/5' : 'border-line hover:border-accent/60'
        }`}
      >
        <div>
          <IconFile size={22} />
          <div className="mt-1 text-[12px] leading-5 text-sub">
            {busy ? t('checking') : t('fdiag_drop')}
          </div>
        </div>
      </div>

      <div className="mt-2 flex items-center gap-2">
        <input
          value={path}
          onChange={(e) => setPath(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && path.trim()) void run({ path: path.trim() })
          }}
          placeholder={t('fdiag_path_ph')}
          className="min-w-0 flex-1 rounded-md border border-line bg-bg px-2 py-1 text-[12px] outline-none focus:border-accent"
        />
        <button
          type="button"
          disabled={busy || !path.trim()}
          onClick={() => void run({ path: path.trim() })}
          className="shrink-0 rounded-md border border-line px-2.5 py-1 text-[12px] hover:bg-card disabled:opacity-50"
        >
          {t('fdiag_check')}
        </button>
      </div>

      {msg && <div className="mt-2 text-[11px] leading-4 text-sub">{msg}</div>}

      {res?.candidates && res.candidates.length > 0 && (
        <div className="mt-2 rounded-md border border-line/60 p-2">
          <div className="text-[11px] text-sub">{t('fdiag_candidates')}</div>
          <div className="mt-1 max-h-28 overflow-auto">
            {res.candidates.map((c) => (
              <button
                key={c.path}
                type="button"
                onClick={() => {
                  setPath(c.path)
                  void run({ path: c.path })
                }}
                className="block w-full truncate rounded px-1 py-0.5 text-left text-[11px] hover:bg-card"
                title={c.path}
              >
                {c.path}
              </button>
            ))}
          </div>
        </div>
      )}

      {res?.checks && res.checks.length > 0 && (
        <div className="mt-2 rounded-md border border-line/60">
          {res.summary && (
            <div className={`border-b border-line/60 px-2.5 py-2 text-[12px] font-medium ${color(res.summary.level)}`}>
              {res.summary.title}
              <div className="mt-0.5 text-[11px] font-normal leading-4 text-sub">{res.summary.detail}</div>
            </div>
          )}
          {res.checks.map((c) => (
            <div key={c.id} className="flex items-start gap-2 border-b border-line/50 px-2.5 py-1.5 last:border-b-0">
              <span className={color(c.status)}>
                {c.status === 'ok' ? '✓' : c.status === 'warn' ? '!' : c.status === 'fail' ? '×' : '·'}
              </span>
              <div className="min-w-0 flex-1">
                <div className="text-[12px] font-medium">{c.title}</div>
                <div className="text-[11px] leading-4 text-sub">{c.detail}</div>
              </div>
              {c.action && onAction && (
                <button
                  type="button"
                  onClick={() => onAction(c.action || '')}
                  className="shrink-0 rounded border border-line px-1.5 py-0.5 text-[11px] hover:bg-card"
                >
                  {c.action === 'ocr' ? t('why_act_ocr') : c.action === 'edit_query' ? t('why_act_query') : t('why_act_go')}
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export function WhyNotFoundModal({ open, onClose, q = '', onAction }: {
  open: boolean
  onClose: () => void
  /** 第 478 项：把当前搜索词带进来，逐项检查「为什么这一条搜不到」 */
  q?: string
  onAction?: (action: string) => void
}) {
  const [diag, setDiag] = useState<Diagnose | null>(null)
  const [checks, setChecks] = useState<{ id: string; status: string; title: string; detail: string; action?: string }[]>([])
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState('')

  useEffect(() => {
    if (!open) return
    setMsg('')
    getDiagnose(60).then(setDiag).catch(() => {})
    fetch(`/api/why_not_found?q=${encodeURIComponent(q)}`, { headers: { 'Sec-Fetch-Site': 'same-origin' } })
      .then((r) => r.json())
      .then((d: { ok?: boolean; checks?: typeof checks }) => {
        if (d?.ok) setChecks(Array.isArray(d.checks) ? d.checks : [])
      })
      .catch(() => {})
  }, [open, q])

  const retry = async () => {
    setBusy(true)
    setMsg('')
    try {
      await retryDiagnose()
      setDiag(await getDiagnose(60))
    } catch {
      setMsg(t('ex_fail'))
    }
    setBusy(false)
  }

  if (!open) return null
  return (
    <Modal onClose={onClose} title={t('ex_diag_title')} width={560}>
      <div className="mb-2 flex items-start justify-between gap-3">
        <p className="text-[12px] leading-5 text-sub">{t('why_modal_hint')}</p>
        <button
          disabled={busy}
          onClick={() => void retry()}
          className="shrink-0 rounded-md border border-line px-2.5 py-1 text-[12px] hover:bg-card disabled:opacity-60"
        >
          {t('ex_diag_retry')}
        </button>
      </div>

      <div className="mb-3">
        <FileDiagTool onAction={onAction} />
      </div>

      {checks.length > 0 && (
        <div className="mb-3 rounded-lg border border-line/70">
          <div className="border-b border-line/60 px-3 py-1.5 text-[11px] font-medium text-sub">
            {q ? t('why_checks_title_q').replace('{q}', q) : t('why_checks_title')}
          </div>
          {checks.map((c) => (
            <div key={c.id} className="flex items-start gap-2 border-b border-line/50 px-3 py-1.5 text-[12px] last:border-b-0">
              <span className={c.status === 'ok' ? 'text-green-600' : c.status === 'warn' ? 'text-amber-600' : 'text-sub'}>
                {c.status === 'ok' ? '✓' : c.status === 'warn' ? '!' : '·'}
              </span>
              <div className="min-w-0 flex-1">
                <div className="font-medium">{c.title}</div>
                <div className="text-[11px] leading-4 text-sub">{c.detail}</div>
              </div>
              {c.action && onAction && (
                <button
                  onClick={() => {
                    onAction(c.action || '')
                    onClose()
                  }}
                  className="shrink-0 rounded border border-line px-1.5 py-0.5 text-[11px] hover:bg-card"
                >
                  {c.action === 'ocr' ? t('why_act_ocr') : c.action === 'edit_query' ? t('why_act_query') : t('why_act_go')}
                </button>
              )}
            </div>
          ))}
        </div>
      )}

      {diag === null ? (
        <div className="py-8 text-center text-[12px] text-sub">{t('checking')}</div>
      ) : diag.total === 0 ? (
        <div className="rounded-lg border border-dashed border-line px-3 py-8 text-center text-[12px] leading-5 text-sub">
          {t('ex_diag_empty')}
        </div>
      ) : (
        <>
          <div className="mb-1.5 text-[12px] text-sub">
            {t('ex_diag_total').replace('{n}', String(diag.total))}
          </div>
          <div className="max-h-40 overflow-auto rounded-lg bg-card/60 p-2 text-[11px] leading-5 text-sub">
            {diag.groups.map((g) => (
              <div key={g.why} className="flex items-baseline justify-between gap-2">
                <span className="min-w-0 truncate">{whyText(g.why)}</span>
                <span className="shrink-0 tabular-nums">{g.n}</span>
              </div>
            ))}
          </div>
          <div className="mt-2 max-h-44 overflow-auto rounded-lg border border-line/70 p-2 text-[11px] leading-5 text-sub">
            {diag.items.slice(0, 30).map((x) => (
              <div key={x.p} className="truncate" title={x.p}>
                {x.p.split(/[\\/]/).pop()} · {whyText(x.why)}
              </div>
            ))}
          </div>
        </>
      )}

      {msg && <div className="pt-2 text-[11px] text-red-500">{msg}</div>}
    </Modal>
  )
}

export function CarePanel({
  compat,
  onCompat,
  titlebar,
  onTitlebar,
  trayHidden,
  onTrayHidden,
  /** 第 207 项：在「常规设置」页里不显示「常规」标题与分隔线（导航分类名已经是标题） */
  headless = false,
}: {
  compat: boolean
  onCompat: (v: boolean) => void
  /** 自绘标题栏（第 180 项）：默认开，关掉退回系统标题栏 */
  titlebar: boolean
  onTitlebar: (v: boolean) => void
  /** 第 462 项 P2：托盘图标是否隐藏 */
  trayHidden: boolean
  onTrayHidden: (v: boolean) => void
  headless?: boolean
}) {
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)
  // 第 526 项：「立即重启」按钮的状态（兼容模式 / 自绘标题栏只在启动时读一次）
  const [restarting, setRestarting] = useState(false)
  const [restartMsg, setRestartMsg] = useState('')

  const run = async (fn: () => Promise<void>) => {
    setBusy(true)
    setMsg('')
    try {
      await fn()
    } catch {
      setMsg(t('ex_fail'))
    }
    setBusy(false)
  }

  const onFile = (e: ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0]
    if (!f) return
    void run(async () => {
      if (f.size > 350 * 1024) {
        setMsg(t('bk_fail').replace('{e}', 'file too large'))
        return
      }
      const bytes = new Uint8Array(await f.arrayBuffer())
      let bin = ''
      for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i])
      const r = await restoreSettingsBackup(btoa(bin))
      if (!r.ok) {
        setMsg(t('bk_fail').replace('{e}', r.err || ''))
        return
      }
      setMsg(t('bk_ok').replace('{n}', String(r.restored?.length || 0)))
      /* 第 511 项：还原成功不能只弹一句话就完事。主题 / 字号 / 语言 / 热键 / 代理 /
         托盘图标全在 settings.json 里，不重新挂载的话界面还是旧的（原来要重启才生效）。
         后端已经把热键和代理重挂好了（_settings_reapply）；这里做前端那半：
         清掉本机 sb_* 缓存（保留欢迎页）、按还原后的值设一次托盘图标，然后整页刷新。 */
      try {
        const s = await getSettings()
        const keepLs = new Set(['sb_welcome_seen'])
        for (let i = localStorage.length - 1; i >= 0; i -= 1) {
          const k = localStorage.key(i)
          if (k && k.startsWith('sb_') && !keepLs.has(k)) {
            try { localStorage.removeItem(k) } catch { /* 隐私模式下忽略 */ }
          }
        }
        /* 语言以还原后的 settings.json 为准：用户选过（lang_user）才算数 */
        const lg = String(s.lang || '').toLowerCase()
        if (['zh', 'en', 'es', 'pt', 'hi'].includes(lg)) {
          localStorage.setItem('sb_lang', lg)
          localStorage.setItem('sb_lang_user', s.lang_user ? '1' : '0')
        }
        const bridge = (window as unknown as {
          pywebview?: { api?: { set_tray_visible?: (v: boolean) => Promise<unknown> } }
        }).pywebview?.api
        void bridge?.set_tray_visible?.(s.tray_hidden !== true)?.catch?.(() => {})
      } catch {
        /* 取不到就照默认来，刷新后界面会按后端真值重挂 */
      }
      window.setTimeout(() => window.location.reload(), 900)
    })
    e.target.value = ''
  }

  return (
    <section className={headless ? 'pt-2' : 'border-t border-line pt-3 mt-3'}>
      {!headless && <div className="mb-2 text-[14px] font-semibold">{t('care_title')}</div>}
      {!headless && <div className="mb-2 text-[10px] leading-4 text-sub">{t('care_hint')}</div>}

      <label className="flex items-start gap-2.5 py-2 text-[13px]">
        <input type="checkbox" checked={compat}
          onChange={(e) => onCompat(e.target.checked)} className="mt-0.5" />
        <span>
          {t('compat_on')}
          <span className="block text-[12px] leading-5 text-sub">{t('compat_hint')}</span>
        </span>
      </label>

      {/* 自绘标题栏（第 180 项）：窗口样式启动时定，所以这里标注「重启生效」。
          和 Python 读的是 settings.json 同一个键，改完下次启动两边一起变。 */}
      <label className="flex items-start gap-2.5 py-2 text-[13px]">
        <input type="checkbox" checked={titlebar}
          onChange={(e) => onTitlebar(e.target.checked)} className="mt-0.5" />
        <span>
          {t('care_titlebar')}
          <span className="block text-[12px] leading-5 text-sub">{t('care_titlebar_hint')}</span>
        </span>
      </label>

      {/* 第 526 项：这两项（还有兼容模式）都要重启才生效，以前只写一句「重启后生效」，
          用户得自己去托盘退出再点图标。这里给一颗真的按钮：先起接力助手、等本进程
          退出后再拉新实例，避开单实例互斥锁。 */}
      <div className="flex items-start gap-2.5 py-2 text-[13px]">
        <span className="min-w-0 flex-1">
          {t('care_restart')}
          {restartMsg && <span className="block text-[12px] leading-5 text-sub">{restartMsg}</span>}
        </span>
        <button
          type="button"
          disabled={restarting}
          onClick={() => {
            const api = (window as unknown as {
              pywebview?: { api?: { restart_app?: () => Promise<{ ok?: boolean } | void> } }
            }).pywebview?.api
            if (!api?.restart_app) {
              setRestartMsg(t('care_restart_fail'))
              return
            }
            setRestarting(true)
            setRestartMsg(t('care_restart_ing'))
            void Promise.resolve(api.restart_app())
              .then((r) => {
                if (r && r.ok === false) {
                  setRestarting(false)
                  setRestartMsg(t('care_restart_fail'))
                }
              })
              .catch(() => {
                setRestarting(false)
                setRestartMsg(t('care_restart_fail'))
              })
          }}
          className="shrink-0 rounded-lg border border-line bg-card px-3 py-1.5 text-[12px] text-ink transition-colors hover:border-accent/40 hover:text-accent disabled:opacity-60"
        >
          {t('care_restart_btn')}
        </button>
      </div>

      {/* 第 462 项 P2：隐藏托盘图标。关掉后仍能用双击 Ctrl / 设置页重新打开。 */}
      <label className="flex items-start gap-2.5 py-2 text-[13px]">
        <input type="checkbox" checked={!trayHidden}
          onChange={(e) => onTrayHidden(!e.target.checked)} className="mt-0.5" />
        <span>
          {t('care_tray')}
          <span className="block text-[12px] leading-5 text-sub">{t('care_tray_hint')}</span>
        </span>
      </label>

      {/* 这里原本误用了「范围书签」的 bm_title / bm_hint，导致「设置备份」整块
          显示成书签区，用户以为书签功能只有两个备份按钮、没有用。 */}
      <div className="mt-4 mb-1.5 text-[14px] font-semibold">{t('bk_title')}</div>
      <div className="mb-2 text-[12px] leading-5 text-sub">{t('bk_hint')}</div>
      <div className="flex flex-wrap gap-1.5">
        <button disabled={busy} onClick={() => void run(async () => {
          setMsg((await downloadSettingsBackup()) ? t('ex_ok') : t('ex_fail'))
        })} className="rounded-md border border-line px-3 py-2 text-[13px] hover:bg-card disabled:opacity-60">
          {t('bk_save')}
        </button>
        <label className="rounded-md border border-line px-3 py-2 text-[13px] hover:bg-card cursor-pointer">
          {t('bk_load')}
          <input type="file" accept=".zip" className="hidden" onChange={onFile} />
        </label>
      </div>

      {msg && <div className="pt-2 text-[12px] leading-5 text-accent">{msg}</div>}
    </section>
  )
}

/* --------- 索引集 / 保存搜索 / 索引诊断：三个免费新区块（0.8 开工令） --------- */

/** 第 294 项（G）：从维护区搬过来的两个诊断面板用到的类型（后端结构不变） */
type FailItem = { p: string; why: string; at: number; will_retry: boolean }
type ExcludeHit = { kind: string; rule: string }
type ExcludeResult = {
  ok: boolean
  p?: string
  excluded?: boolean
  hits?: ExcludeHit[]
  kept?: boolean
}

/** 第 294 项（H）：范围书签 = {名字, 目录}，存在本机 localStorage，不碰后端 */
type Bookmark = { name: string; dir: string }
const BOOK_KEY = 'sb_scopebooks'
const readBooks = (): Bookmark[] => {
  try {
    const v = JSON.parse(localStorage.getItem(BOOK_KEY) || '[]')
    if (!Array.isArray(v)) return []
    return v
      .filter((x) => x && typeof x.dir === 'string' && x.dir.trim())
      .map((x) => ({ name: String(x.name || '').trim(), dir: String(x.dir).trim() }))
  } catch {
    return []
  }
}
const writeBooks = (v: Bookmark[]) => {
  try {
    localStorage.setItem(BOOK_KEY, JSON.stringify(v))
  } catch {
    /* 隐私模式下写不进去就算了，本次会话内仍可用 */
  }
}

/** 第 509 项：范围书签收进「文件搜索 → 高级」。
 *  它不新建索引、不重复扫盘 —— 点一下只是把 `D:\某目录\` 当前缀填进搜索框
 *  （qsyn 里以斜杠结尾 = 限定文件夹），常用目录就不用每次手打路径了。 */
export function ScopeBookmarks({
  onPickSearch,
  currentQ,
}: {
  onPickSearch?: (q: string) => void
  currentQ?: string
}) {
  const [books, setBooks] = useState<Bookmark[]>(() => readBooks())
  const [bkName, setBkName] = useState('')
  const [bkDir, setBkDir] = useState('')

  /** 点一下 = 把「目录\\」当前缀塞进搜索框，关键词沿用当前输入的。
   *  没有当前关键词时只填目录，等于列该目录下的内容（qsyn 里斜杠结尾就是 folder 过滤）。 */
  const useBook = (b: Bookmark) => {
    const dir = b.dir.replace(/[\\/]+$/, '')
    const q = (currentQ || '').trim()
    // 路径里有空格时加双引号，否则 qsyn 会把它切成两个词、folder 过滤失效
    const pref = /\s/.test(dir) ? `"${dir}\\"` : `${dir}\\`
    onPickSearch?.(`${pref}${q ? ' ' + q : ' '}`)
  }

  const addBook = () => {
    const dir = bkDir.trim().replace(/[\\/]+$/, '')
    if (!dir) return
    const name = bkName.trim() || dir.split(/[\\/]/).pop() || dir
    const next = books.filter((b) => b.dir !== dir).concat([{ name, dir }])
    setBooks(next)
    writeBooks(next)
    setBkDir('')
    setBkName('')
  }

  const delBook = (dir: string) => {
    const next = books.filter((b) => b.dir !== dir)
    setBooks(next)
    writeBooks(next)
  }

  return (
    <div className="mt-4 rounded-lg border border-line/70 bg-card/50 p-4">
      <div className="mb-1 text-[14px] font-semibold">{t('bm_title')}</div>
      <div className="text-[12px] leading-5 text-sub/80">{t('bm_hint')}</div>
      {books.length === 0 && <div className="mt-2 text-[13px] text-sub">{t('bm_none')}</div>}
      {books.map((b) => (
        <div key={b.dir} className="mt-1 flex items-baseline gap-2 text-[13px]">
          <button onClick={() => useBook(b)} className="min-w-0 max-w-[45%] truncate text-left text-accent hover:underline">
            {b.name}
          </button>
          <span className="min-w-0 flex-1 truncate font-mono text-[12px] text-sub/80" title={b.dir}>
            {shortPath(b.dir, 46)}
          </span>
          <button onClick={() => delBook(b.dir)} className="shrink-0 text-sub hover:underline">
            {t('ex_lib_del')}
          </button>
        </div>
      ))}
      <div className="mt-2 flex gap-1">
        <input value={bkDir} onChange={(e) => setBkDir(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter') addBook() }}
          placeholder={t('bm_dir_ph')}
          className="min-w-0 flex-1 rounded border border-line bg-transparent px-2.5 py-1.5 font-mono text-[12px]" />
        <button onClick={async () => {
          const p = await pickFolder()
          if (p) setBkDir(p)
        }} className="shrink-0 rounded border border-line px-3 py-1.5 text-[13px] hover:border-accent">
          {t('scope_pick')}
        </button>
      </div>
      <div className="mt-1.5 flex gap-1">
        <input value={bkName} onChange={(e) => setBkName(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter') addBook() }}
          placeholder={t('bm_name_ph')}
          className="min-w-0 flex-1 rounded border border-line bg-transparent px-2.5 py-1.5 text-[13px]" />
        <button onClick={addBook} disabled={!bkDir.trim()}
          className="shrink-0 rounded border border-line px-3 py-1.5 text-[13px] hover:border-accent disabled:opacity-60">
          {t('bm_add')}
        </button>
      </div>
    </div>
  )
}

/** 只读 GET：诊断面板都是只读接口，不再往 api.ts 里加函数 */
async function jget<T>(path: string): Promise<T> {
  const r = await fetch(path, { headers: { 'Sec-Fetch-Site': 'same-origin' } })
  return (await r.json()) as T
}

export function ExtrasPanel({
  onPickSearch,
  currentQ,
  onRefreshed,
  onOpenOcr,
  ocrRunning,
}: {
  onPickSearch?: (q: string) => void
  currentQ?: string
  onRefreshed?: () => void
  onOpenOcr?: () => void
  ocrRunning?: boolean
}) {
  const [libs, setLibs] = useState<LibSet[]>([])
  const [newName, setNewName] = useState('')
  const [allQ, setAllQ] = useState('')
  const [allHits, setAllHits] = useState<AllHit[] | null>(null)
  // 第 294 项（F）：「高级」折叠默认收起，见下方说明
  const [adv, setAdv] = useState(false)
  // 第 294 项（G）：诊断两件（解析失败清单 / 排除规则自检）从维护区搬进「高级」
  const [failOpen, setFailOpen] = useState(false)
  const [fails, setFails] = useState<FailItem[]>([])
  const [testPath, setTestPath] = useState('')
  const [exclude, setExclude] = useState<ExcludeResult | null>(null)
  const [saved, setSaved] = useState<SavedItem[]>([])
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)

  const reload = () => {
    getLibsets().then((r) => setLibs(r.libs || [])).catch(() => {})
    getSaved().then((r) => setSaved(r.items || [])).catch(() => {})
  }
  useEffect(() => { reload() }, [])

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true)
    try {
      await fn()
      setMsg(t('ex_ok'))
      reload()
      onRefreshed?.()
    } catch {
      setMsg(t('ex_fail'))
    } finally {
      setBusy(false)
    }
  }
  const runAll = () => {
    const v = allQ.trim()
    if (!v) return
    searchAllLibs(v).then((r) => setAllHits(r.hits || [])).catch(() => setAllHits([]))
  }

  /** 失败清单只在展开时拉一次：常驻轮询会跟后台任务抢连接。 */
  const toggleFailures = async () => {
    const next = !failOpen
    setFailOpen(next)
    if (!next) return
    try {
      const d = await jget<{ items?: FailItem[] }>('/api/index_failures')
      setFails(d.items || [])
    } catch {
      setFails([])
    }
  }

  const runExcludeTest = async () => {
    const p = testPath.trim()
    if (!p) return
    try {
      setExclude(await jget<ExcludeResult>(`/api/exclude_test?p=${encodeURIComponent(p)}`))
    } catch {
      setExclude({ ok: false })
    }
  }

  /** 范围书签在下方「高级」折叠里，见 ScopeBookmarks。 */

  return (
    <div className="mt-4 space-y-3">
      <div className="rounded-xl border border-line/60 bg-card/60 p-5">
        <div className="mb-1 text-[14px] font-semibold">{t('ex_saved_title')}</div>
        <div className="mb-2 text-[12px] leading-5 text-sub/80">{t('ex_saved_help')}</div>
        {saved.length === 0 && <div className="text-[13px] text-sub">{t('ex_saved_empty')}</div>}
        {saved.map((x) => (
          <div key={x.q} className="flex items-center gap-2 py-1 text-[13px]">
            <button className="min-w-0 flex-1 truncate text-left text-accent hover:underline"
              onClick={() => onPickSearch?.(x.q)}>{x.name}</button>
            <button className="shrink-0 text-sub hover:underline"
              onClick={() => void run(() => savedOp('remove', { q: x.q }))}>{t('ex_lib_del')}</button>
          </div>
        ))}
        <button disabled={busy || !currentQ?.trim()}
          className="mt-2 rounded border border-line px-3 py-1.5 text-[13px] disabled:opacity-60"
          onClick={() => void run(() => savedOp('add', { q: currentQ?.trim() || '' }))}>
          {t('ex_saved_add')}
        </button>
      </div>

      {/* 第 294 项（F）：多库是「小众高级功能」，默认收起。
          用户原话：「我搜学习资料都整理好学习资料这个文件夹了，还需要他来搜干啥」——
          只搜某个文件夹本来就有 `D:\某目录\` 语法（qsyn 里以斜杠结尾 = 限定文件夹），
          不需要为此再建一份索引、重复扫一遍盘。 */}
      {/* 第 544 项：这一行原来是裸文本，夹在两块卡片之间显得脱节；
          包进同样的卡里，展开后的内容接着往下排。 */}
      <div className="mt-4 rounded-xl border border-line/60 bg-card/60 px-5 py-3.5">
        <button
          onClick={() => setAdv((v) => !v)}
          aria-expanded={adv}
          className="flex w-full items-baseline justify-between text-[13px] font-medium text-ink hover:text-accent"
        >
          <span>{t('ex_adv')}</span>
          <span className="shrink-0 text-accent hover:underline">
            {adv ? t('ex_adv_close') : t('ex_adv_open')}
          </span>
        </button>
        {adv && <div className="mt-1 text-[12px] leading-5 text-sub/80">{t('ex_adv_tip')}</div>}
      </div>
      {adv && (
      <>
      {/* 第 509 项：范围书签是搜索框的目录前缀辅助，不属常规设置；
          收进文件搜索的「高级」，平时不占版面，要用时再展开。 */}
      <ScopeBookmarks onPickSearch={onPickSearch} currentQ={currentQ} />
      <div className="rounded-xl border border-line/60 bg-card/60 p-5">
        <div className="mb-1 text-[14px] font-semibold">{t('ex_lib_title')}</div>
        {/* 第 296 项：用户「高级里面很多功能都没说明」—— 每块都写清「干什么用、什么时候用」 */}
        <div className="mb-2 text-[12px] leading-5 text-sub/80">{t('ex_lib_help')}</div>
        {libs.map((l) => (
          <div key={l.id} className="flex items-center gap-2 py-1 text-[13px]">
            <span className={`min-w-0 flex-1 truncate ${l.active ? 'text-accent' : 'text-ink'}`}>
              {l.id === 'default' ? t('lib_default') : l.name}
              {l.active ? ' · ' + t('ex_lib_active') : ''}
            </span>
            <span className="shrink-0 text-sub">{l.files.toLocaleString()}</span>
            {!l.active && (
              <button disabled={busy} className="shrink-0 text-accent hover:underline"
                onClick={() => void run(() => libsetOp('switch', { id: l.id }))}>
                {t('ex_lib_switch')}
              </button>
            )}
            {l.id !== 'default' && (
              <button disabled={busy} className="shrink-0 text-sub hover:underline"
                onClick={() => void run(() => libsetOp('delete', { id: l.id }))}>
                {t('ex_lib_del')}
              </button>
            )}
          </div>
        ))}
        <div className="mt-1.5 flex gap-1">
          <input value={newName} onChange={(e) => setNewName(e.target.value)}
            placeholder={t('ex_lib_ph')}
            className="min-w-0 flex-1 rounded border border-line bg-transparent px-2.5 py-1.5 text-[13px]" />
          <button disabled={busy || !newName.trim()}
            className="shrink-0 rounded bg-accent px-3 py-1.5 text-[13px] text-white disabled:opacity-60"
            onClick={() => void run(async () => {
              const r = await libsetOp('create', { name: newName.trim() })
              setNewName('')
              if (r.lib) await libsetOp('switch', { id: r.lib.id })
            })}>
            {t('ex_lib_new')}
          </button>
        </div>
        <div className="mt-2 flex gap-1">
          <input value={allQ} onChange={(e) => setAllQ(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter') runAll() }}
            placeholder={t('ex_lib_all_ph')}
            className="min-w-0 flex-1 rounded border border-line bg-transparent px-2.5 py-1.5 text-[13px]" />
          <button onClick={runAll} className="shrink-0 rounded border border-line px-3 py-1.5 text-[13px]">
            {t('ex_lib_all')}
          </button>
        </div>
        {allHits !== null && (
          <div className="mt-2 max-h-40 overflow-auto text-[12px] leading-5 text-sub">
            {allHits.length === 0 ? t('ex_lib_no_hit') : allHits.map((h, i) => (
              <div key={i} className="truncate" title={h.p}>{h.n} · {h.p.split(/[\\/]/).pop()}</div>
            ))}
          </div>
        )}
      </div>

      {/* 第 294 项（G）：识别整本扫描件。普通索引本来就只啃扫描件前 6 页
          （brain.py: OCR_PAGES = 6），整本逐页很慢，属低频操作，所以收在「高级」里。 */}
      {onOpenOcr && (
        <div className="rounded-xl border border-line/60 bg-card/60 p-5">
          <div className="flex items-center gap-1.5 text-[14px] font-semibold">
            {t('ocr_btn')}
            {ocrRunning && <span className="inline-block h-1.5 w-1.5 rounded-full bg-accent" />}
          </div>
          <div className="mt-1 text-[12px] leading-5 text-sub/80">{t('ex_adv_ocr_hint')}</div>
          <div className="mt-1 text-[12px] leading-5 text-sub/80">{t('ex_ocr_help')}</div>
          <button onClick={onOpenOcr}
            className="mt-2 rounded border border-line px-3 py-1.5 text-[13px] hover:border-accent">
            {t('ocr_title')}
          </button>
        </div>
      )}

      {/* 第 294 项（G）：解析失败清单 + 排除规则自检（原来在维护区常驻，现在归高级） */}
      <div className="rounded-xl border border-line/60 bg-card/60 p-5">
        <div className="mb-1.5 text-[12px] leading-5 text-sub/80">{t('ex_fail_help')}</div>
        <button onClick={() => void toggleFailures()}
          className="w-full text-left text-[13px] text-sub hover:text-ink">
          {t('maint_failures')}{fails.length ? ` (${fails.length})` : ''}
          <span className="ml-1 opacity-60">{failOpen ? '▾' : '▸'}</span>
        </button>
        {failOpen && (
          <div className="mt-2 max-h-44 overflow-auto rounded-lg bg-bg/40 p-2 text-[12px]">
            {fails.length === 0 ? (
              <div className="text-sub">{t('maint_failures_none')}</div>
            ) : fails.map((f) => (
              <div key={f.p} className="mb-1.5 last:mb-0">
                <div className="break-all text-ink">{f.p}</div>
                <div className="text-sub">
                  {f.why} · {t(f.will_retry ? 'maint_failures_retry' : 'maint_failures_skip')}
                </div>
              </div>
            ))}
          </div>
        )}

        <div className="mt-3 border-t border-line/70 pt-2.5">
          <div className="mb-1 text-[12px] text-sub">{t('maint_exclude_test')}</div>
          <div className="mb-1.5 text-[12px] leading-5 text-sub/80">{t('ex_excl_help')}</div>
          <div className="flex gap-1.5">
            <input
              value={testPath}
              onChange={(e) => setTestPath(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') void runExcludeTest() }}
              placeholder={t('maint_exclude_ph')}
              className="min-w-0 flex-1 rounded border border-line bg-bg px-2.5 py-1.5 text-[12px]"
            />
            <button onClick={() => void runExcludeTest()}
              className="shrink-0 rounded border border-line px-2.5 py-1.5 text-[12px] hover:border-accent">
              {t('maint_exclude_btn')}
            </button>
          </div>
          {exclude && (
            <div className="mt-1.5 text-[12px]">
              {!exclude.ok ? (
                <span className="text-sub">{t('maint_net_fail')}</span>
              ) : (
                <>
                  <span className={exclude.excluded ? 'text-accent' : 'text-ink'}>
                    {t(exclude.excluded ? 'maint_exclude_yes' : 'maint_exclude_no')}
                  </span>
                  {!!exclude.hits?.length && (
                    <span className="ml-1.5 text-sub">
                      {t('maint_exclude_hint').replace('{n}', String(exclude.hits.length))}：
                      {exclude.hits.map((h) => h.rule).join('、')}
                    </span>
                  )}
                  {exclude.kept && (
                    <span className="ml-1.5 text-sub">· {t('maint_exclude_kept')}</span>
                  )}
                </>
              )}
            </div>
          )}
        </div>
      </div>
      </>
      )}


      {/* 「为什么搜不到」不在这里了（第 187 项）：使用帮助里有按钮，点了直接开
          WhyNotFoundModal，和「体检与报错」一样不跳设置。 */}
      {msg && <div className="text-[12px] text-sub" role="status">{msg}</div>}
    </div>
  )
}

/* ---------------------------------- 帮助 ---------------------------------- */

/* 第 578 项：Mac 帮助页以前照抄 Windows 的 Ctrl 键，用户按 Ctrl 没反应。
   后台其实 ctrlKey / metaKey 都收，Mac 上显示成 ⌘ 才对；
   只有「双击 Control 唤出」是 Mac 专属，保留 Ctrl Ctrl。 */
const KB = (webKeys = 'dy / xhs / g', mac = false): [string, string][] => {
  const mod = mac ? '⌘' : 'Ctrl'
  return [
    ['↑ ↓', t('kb1')],
    ['Enter', t('kb2')],
    [`${mod}+Enter`, t('kb3')],
    [`${mod}+1~9`, t('kb4')],
    // 第 311 项：第 308 项新加的标准键（Ctrl+C / Ctrl+Shift+C / 多选 / Delete）
    // 与第 310 项的网络搜索前缀，以前只在快搜窗里能用、设置页一个字都没写。
    [`${mod}+C`, t('kb10')],
    [`${mod}+Shift+C`, t('kb11')],
    [t('kb12_key'), t('kb12')],
    [`${mod}+G`, t('kb9')],
    [`${mod}+S`, t('kb5')],
    [`${mod}+F`, t('kb6')],
    ['Esc', t('kb7')],
    ['Ctrl Ctrl', t('kb8')],
    [t('kb13_key').replace('{k}', webKeys), t('kb13')],
  ]
}

/** 搜索框语法速览（帮助弹窗与侧栏「可用的语法」共用同一份，别写两份） */
export const QS = (): [string, string][] => [
  ['@', t('qs6')],
  ['ext:pdf', t('qs1')],
  ['size:>10m', t('qs2')],
  ['dm:7d', t('qs3')],
  ['-draft', t('qs4')],
  ['folder/', t('qs5')],
]

/* 第 515 项：帮助页不再列命令表 —— 设置 →「命令」页已经是唯一一份（还带启停开关），
   这里再抄一遍只会两边不同步。shot / verify 没有开关，改在「命令」页底部说明。
   第 523 项：这四张卡以前叫「几个顺手的操作」，四条各说各的（页面 / 点击 / 拖拽 / 常驻入口），
   还夹一个写死的英文 'drop'，只讲「有这功能」不讲「什么时候用」——
   用户直接问「为什么会有这四个、有什么用」。现在统一成「入口 —— 什么时候用」，
   并把「拖进窗口」也走 i18n。细节留给手册，卡片下面一句指过去。 */
const MORE = (): [string, string][] => [
  [t('more1_key'), t('more1')],
  [t('more2_key'), t('more2')],
  [t('more3_key'), t('more3')],
  [t('more5_key'), t('more5')],
]

/* ---------------------------------- 关于 ---------------------------------- */

/** 档位话术：金额只是「心意的大小」，说法要轻松，不能像催付款 */
const DONATE_KEYS: Record<number, string> = {
  1: 'donate_1',
  2: 'donate_2',
  5: 'donate_5',
  6: 'donate_6',
  10: 'donate_10',
  16: 'donate_16',
  20: 'donate_20',
  30: 'donate_30',
  50: 'donate_50',
  66: 'donate_66',
  100: 'donate_100',
}
function donateNote(amount: number): string {
  if (!amount) return t('donate_default')
  const key = DONATE_KEYS[amount]
  return key ? t(key) : t('donate_thanks')
}

/** 收款码：图片放在 assets/donate*.png，一张或多张（文件名里的数字就是档位）。
 *  每张都由后端算 SHA-256 跟编译进 exe 的常量比：
 *  对不上就**不显示**——有人把安装包拆开换成自己的收款码再发出去时，这里会当场露馅。 */
type DonateItem = { file: string; amount: number; sha?: string; official?: boolean }

/** 「赞助」弹窗（第 185 项）。
 *
 * 之前赞赏码是「关于」最底下的一个小方块：得把关于滚到底才看得见，
 * 还和版本号、授权、更新检查挤在一起。用户要求**做成独立按钮**，
 * 点开是独立弹窗（参考形态：左边档位列表 + 右边大二维码的卡片）。
 *
 * 三条纪律：
 * 1. 按钮在**标题栏 / 顶栏**上，红心 + 文字，一眼知道是赞赏；
 * 2. 点了开**自己的弹窗**，不跳「关于」；
 * 3. 防篡改校验照旧：指纹对不上就整块变红警告，绝不显示别人的收款码。
 *
 * 左栏只在**有多张收款码**时出现（assets/donate-6.png 这种文件名带数字的就是档位）；
 * 只有一张时就单栏居中 —— 空着一个只有一行的列表更难看。
 */
export function SupportModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [items, setItems] = useState<DonateItem[] | null>(null)
  const [pick, setPick] = useState(0)
  const [zoom, setZoom] = useState(false)

  useEffect(() => {
    if (!open) return
    fetch('/api/donate', { headers: { 'Sec-Fetch-Site': 'same-origin' } })
      .then((r) => r.json())
      .then((d: { items?: DonateItem[] }) =>
        setItems((d.items || []).slice().sort((a, b) => a.amount - b.amount)),
      )
      .catch(() => setItems([]))
  }, [open])

  if (!open) return null

  const list = items || []
  const multi = list.length > 1
  const cur: DonateItem | undefined = list[Math.min(pick, Math.max(list.length - 1, 0))]
  const src = cur ? `/donate.png?f=${encodeURIComponent(cur.file)}` : ''
  // official 缺失（后端没配指纹）时不拦；明确 false 才拦
  const trusted = !!cur && cur.official !== false

  const tierBtn = (it: DonateItem, i: number) => (
    <button
      key={it.file}
      onClick={() => setPick(i)}
      title={donateNote(it.amount)}
      className={`flex w-full items-center gap-2 rounded-lg px-1.5 py-1.5 text-left transition-colors ${
        i === pick ? 'bg-accent/10 ring-1 ring-accent/40' : 'hover:bg-card'
      }`}
    >
      <span
        className={`grid h-7 w-7 shrink-0 place-items-center rounded-md text-[10px] font-semibold ${
          i === pick ? 'bg-accent/15 text-accent' : 'bg-card text-sub'
        }`}
      >
        {it.amount > 0 ? `¥${it.amount}` : '¥'}
      </span>
      <span className="min-w-0 flex-1 truncate text-[12px] leading-4">{donateNote(it.amount)}</span>
    </button>
  )

  return (
    <Modal onClose={onClose} title={t('sp_title')} width={multi ? 636 : 476}>
      <div className={multi ? 'grid grid-cols-[204px_minmax(0,1fr)] gap-4' : 'flex flex-col'}>
        {multi && (
          <aside className="flex max-h-[404px] min-h-0 flex-col overflow-hidden rounded-xl border border-line">
            <div className="flex shrink-0 items-center gap-1.5 border-b border-line px-3 py-2">
              <span className="text-accent">
                <IconCoffee size={12} />
              </span>
              <span className="text-[12px] font-medium leading-none">{t('sp_tiers')}</span>
              <span className="ml-auto rounded-full bg-card px-1.5 py-0.5 text-[10px] leading-none text-sub">
                {list.length}
              </span>
            </div>
            <div className="min-h-0 flex-1 space-y-0.5 overflow-auto p-1.5">
              {list.map((it, i) => tierBtn(it, i))}
            </div>
            <div className="shrink-0 border-t border-line px-3 py-1.5 text-[10px] leading-4 text-sub">
              {t('sp_pick_hint')}
            </div>
          </aside>
        )}

        <div className="flex min-w-0 flex-col">
          <div className="flex items-center gap-1.5">
            {/* 第 188 项：红心 → 咖啡杯、红 → 主题色。用户原话「红色感觉不咋搭，
                现在的主题色是蓝白黑这样的」；心形也容易和"收藏"混。 */}
            <span className="text-accent">
              <IconCoffee size={16} />
            </span>
            <span className="text-[14px] font-semibold leading-5">{t('sp_head')}</span>
          </div>
          <p className="mt-1.5 text-[12px] leading-5 text-sub">{t('sp_body')}</p>

          <div className="mt-3">
            {items === null ? (
              <div className="grid h-[232px] place-items-center rounded-xl border border-line bg-card text-[11px] text-sub">
                {t('checking')}
              </div>
            ) : !list.length ? (
              <div className="grid h-[232px] place-items-center rounded-xl border border-dashed border-line px-4 text-center text-[11px] leading-5 text-sub">
                <div>
                  <div className="text-[12px] text-ink">{t('sp_none')}</div>
                  <div>{t('sp_none_hint')}</div>
                </div>
              </div>
            ) : !trusted ? (
              <div className="rounded-xl border border-red-300 bg-red-50 p-3 text-[11px] leading-5 text-red-700">
                <div className="font-semibold">{t('about_fp_bad')}</div>
                <div>{t('about_fp_bad_hint')}</div>
                {cur?.sha && <div className="font-mono opacity-70">{cur.sha.slice(0, 16)}</div>}
              </div>
            ) : (
              <button onClick={() => setZoom(true)} title={t('donate_zoom')} className="block w-full">
                <span className="grid place-items-center rounded-xl border border-line bg-gradient-to-br from-[#fff1f2] via-[#fff7ed] to-[#fef9c3] px-4 py-4 dark:from-[#2b1f24] dark:via-[#2a2320] dark:to-[#2b2718]">
                  <img
                    src={src}
                    alt={t('donate_alt')}
                    className="h-[210px] w-[210px] rounded-lg bg-white object-contain p-1 shadow-sm"
                  />
                </span>
              </button>
            )}
          </div>

          {list.length > 0 && trusted && (
            <p className="mt-2 text-center text-[11px] leading-4 text-sub">{t('sp_scan')}</p>
          )}
          {list.length > 0 && (
            <p className="mt-0.5 text-center text-[10px] leading-4 text-sub/80">{t('sp_note')}</p>
          )}

          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-line pt-2 text-[10px] leading-4 text-sub">
            <span>{t('sp_footer')}</span>
            {cur?.sha && trusted && (
              <span className="font-mono text-[9px] text-sub/70" title={`SHA-256 ${cur.sha}`}>
                {t('about_fp')} {cur.sha.slice(0, 12)} · {t('about_fp_ok')}
              </span>
            )}
          </div>
        </div>
      </div>

      {zoom && cur && (
        <div
          className="fixed inset-x-0 bottom-0 z-[60] grid place-items-center bg-black/60 p-6"
          style={{ top: 'var(--sb-title, 0px)' }}
          onClick={() => setZoom(false)}
          title={t('donate_close')}
        >
          <img
            src={src}
            alt={t('donate_alt')}
            className="max-h-[86vh] max-w-[86vw] rounded-lg bg-white p-3 shadow-2xl"
          />
        </div>
      )}
    </Modal>
  )
}

/** 官方地址区：地址来自 /api/ping（后端常量），点击走 /api/open_url 白名单 */
function OfficialLinks({ ping }: { ping: Ping }) {
  const [copied, setCopied] = useState(false)
  if (!ping.repo) return null
  const rows: [string, string][] = [
    [t('about_repo'), ping.repo],
    [t('about_releases'), ping.releases || ''],
    [t('about_mirror'), ping.manual_page || ''],
    // 「GitHub 议题」已搬到「体检与报错」弹窗（第 184 项）：报错的人第一步不会来关于页
  ]
  const go = async (u: string) => {
    if (!u) return
    const ok = await openUrl(u)
    if (!ok) {
      copyText(u)
      setCopied(true)
    }
  }
  return (
    <div className="mt-3 rounded-xl border border-line bg-card/30 p-3.5">
      <div className="mb-1.5 text-[12px] font-medium text-sub">{t('about_official')}</div>
      <div className="grid grid-cols-[auto_1fr] gap-y-1">
        {rows
          .filter(([, u]) => !!u)
          .map(([label, u]) => (
            /* 两格拼成一行（第 189 项）：名称和地址分别落在同一张网格的两列上，
               **所有行的地址起点才是同一条竖线**。原来是一个 flex 行 + ml-auto，
               短的那条（源码仓库）被推到右边，两行的地址一头一尾，看着参差。
               display:contents 的壳只为 group-hover 存在，它自己不产生盒子。 */
            <div key={label} className="group contents">
              <button
                onClick={() => go(u)}
                title={u}
                className="flex items-center rounded-l-md border border-r-0 border-line/70 px-2 py-1 text-left text-[12px] group-hover:border-accent"
              >
                <span className="whitespace-nowrap">{label}</span>
              </button>
              <button
                onClick={() => go(u)}
                title={u}
                className="flex min-w-0 items-center rounded-r-md border border-l-0 border-line/70 px-2 py-1 text-left group-hover:border-accent"
              >
                <span className="truncate font-mono text-[10px] text-sub">{u}</span>
              </button>
            </div>
          ))}
      </div>
      {copied && <div className="pt-1 text-[10px] leading-4 text-sub">{t('about_open_fail')}</div>}
      <div className="pt-1.5 text-[10px] leading-4 text-sub/80">{t('about_only_official')}</div>
    </div>
  )
}

/** 授权区：免费版给输入框，Pro 显示署名和到期。**纯本地校验，不联网**。
 *
 *  设计上有意做成「低调的一小块」：免费用户不该为它分心，Pro 用户找得到就行。
 *  另外错误原因必须说清楚（格式错 / 签名错 / 过期），否则用户只会觉得「我买的东西坏了」。
 */
function LicenseBox({ open, pushedRight }: { open: boolean; pushedRight?: boolean }) {
  const [st, setSt] = useState<LicenseState | null>(null)
  const [code, setCode] = useState('')
  const [busy, setBusy] = useState(false)
  const [editing, setEditing] = useState(false)
  const [expanded, setExpanded] = useState(false)
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null)

  useEffect(() => {
    if (!open) return
    setMsg(null)
    setEditing(false)
    setExpanded(false)
    setCode('')
    getLicense()
      .then((r) => setSt(r.state))
      .catch(() => {})
  }, [open])

  const reasonText = (r: string) => {
    switch (r) {
      case 'empty':
        return t('lic_err_empty')
      case 'format':
        return t('lic_err_fmt')
      case 'signature':
        return t('lic_err_sig')
      case 'expired':
        return t('lic_err_exp')
      case 'hwid':
      case 'bound':
        return t('lic_err_hw')
      case 'revoked':
        return t('lic_err_revoked')
      case 'readonly':
        return t('lic_err_io')
      case 'version':
        return t('lic_err_ver')
      default:
        return t('lic_err_other')
    }
  }

  const doActivate = async () => {
    if (!code.trim()) {
      setMsg({ ok: false, text: t('lic_err_empty') })
      return
    }
    setBusy(true)
    try {
      const r = await activateLicense(code)
      setSt(r.state)
      if (r.ok) {
        setMsg({ ok: true, text: t('lic_ok') })
        setCode('')
        setEditing(false)
      } else {
        setMsg({ ok: false, text: reasonText(r.reason) })
      }
    } catch {
      setMsg({ ok: false, text: t('lic_err_other') })
    } finally {
      setBusy(false)
    }
  }

  const doClear = async () => {
    if (!window.confirm(t('lic_clear_ask'))) return
    try {
      const r = await clearLicense()
      setSt(r.state)
      setMsg(null)
      setCode('')
      setEditing(true)
    } catch {
      setMsg({ ok: false, text: t('lic_err_other') })
    }
  }

  if (!st) return null
  const active = st.valid && st.edition === 'pro'
  const showInput = expanded && (!active || editing)

  // 第 168 项：授权不再单独占一整块，改成「版本」那一行右侧的小胶囊；
  // 点胶囊才展开输入框 —— 免费用户不必天天看它，Pro 用户点一下就能换码。
  return (
    <>
      <button
        onClick={() => setExpanded((v) => !v)}
        title={t('lic_title')}
        className={`${
          pushedRight ? 'ml-auto' : ''
        } flex shrink-0 items-center gap-1.5 rounded-md border border-line px-2 py-1 text-[11px] hover:bg-card`}
      >
        <span className="text-sub">{t('lic_title')}</span>
        <span
          className={`rounded px-1.5 py-0.5 text-[10px] ${
            active ? 'bg-accent text-white' : 'border border-line text-sub'
          }`}
        >
          {active ? 'Pro' : t('lic_free')}
        </span>
        {active && <span className="text-sub">{st.exp || t('lic_forever')}</span>}
      </button>

      {expanded && (
        <div className="w-full space-y-0.5 pt-0.5">
          {active && st.name && (
            <div className="truncate text-[11px] text-ink">{st.name}</div>
          )}

          {active && !editing && (
            <div className="space-y-0.5 text-[11px] leading-5 text-sub">
              <div>
                {st.exp ? `${t('lic_exp')} ${st.exp}` : t('lic_forever')}
                {st.days_left !== null && st.days_left >= 0
                  ? ` · ${t('lic_days').replace('{n}', String(st.days_left))}`
                  : ''}
              </div>
              <div
                className="truncate font-mono text-[10px] opacity-70"
                title={t('lic_masked_hint')}
              >
                {st.code_masked}
              </div>
              {st.clock_warn && <div className="text-amber-600">{t('lic_clock')}</div>}
            </div>
          )}

          {showInput && (
            <div className="space-y-1.5 pt-1">
              <input
                value={code}
                onChange={(e) => {
                  setCode(e.target.value)
                  setMsg(null)
                }}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') doActivate()
                }}
                placeholder={t('lic_ph')}
                spellCheck={false}
                className="w-full rounded-md border border-line bg-card px-2 py-1 font-mono text-[11px] outline-none focus:border-accent"
              />
              <div className="flex items-center gap-2">
                <button
                  onClick={doActivate}
                  disabled={busy}
                  className="rounded-md bg-accent px-2.5 py-1 text-[12px] text-white hover:opacity-90 disabled:opacity-60"
                >
                  {busy ? t('lic_busy') : t('lic_act')}
                </button>
                {active && editing && (
                  <button
                    onClick={() => {
                      setEditing(false)
                      setCode('')
                      setMsg(null)
                    }}
                    className="rounded-md border border-line px-2.5 py-1 text-[12px] hover:bg-card"
                  >
                    {t('lic_cancel')}
                  </button>
                )}
                <span className="ml-auto text-[10px] text-sub/70">{t('lic_offline')}</span>
              </div>
              <div className="text-[10px] leading-4 text-sub/80">{t('lic_hint')}</div>
            </div>
          )}

          {msg && (
            <div className={`pt-0.5 text-[11px] ${msg.ok ? 'text-accent' : 'text-red-500'}`}>
              {msg.text}
            </div>
          )}

          {active && !editing && (
            <div className="flex gap-3 pt-1">
              <button
                onClick={() => setEditing(true)}
                className="text-[10px] text-sub underline-offset-2 hover:underline"
              >
                {t('lic_change')}
              </button>
              <button
                onClick={doClear}
                className="text-[10px] text-sub underline-offset-2 hover:underline"
              >
                {t('lic_clear')}
              </button>
            </div>
          )}
        </div>
      )}
    </>
  )
}

/** 第 482 项：性能与使用统计从「关于」挪到「文件搜索 → 更多维护」。它测的是
 *  搜索通道和本机调用量，不是软件身份/版本信息；放在关于里会让人误以为
 *  是产品介绍。组件只在展开「更多维护」时挂载，不会每次进设置都打 /api/metrics。 */
function PerfStats() {
  const [bench, setBench] = useState<{ state: 'idle' | 'busy' | 'done' | 'err'; text?: string }>({ state: 'idle' })
  const [metrics, setMetrics] = useState<{ name: string; calls: number; p50?: number; p95?: number; h24?: { calls: number; bad: number; bad_rate: number } }[]>([])

  useEffect(() => {
    // 只读本机聚合数（调用次数/耗时），不含搜索词与路径
    fetch('/api/metrics')
      .then((r) => r.json())
      .then((m) => {
        const rows = Array.isArray(m?.features) ? m.features : []
        rows.sort((a: { calls?: number }, b: { calls?: number }) => Number(b.calls || 0) - Number(a.calls || 0))
        setMetrics(rows.slice(0, 6))
      })
      .catch(() => {})
  }, [])

  /* 固定查询跑 1 次预热 + 3 次计时，取中位数；走主界面同一条 /api/files 通道。 */
  const doBench = async () => {
    setBench({ state: 'busy', text: t('about_bench_running') })
    const one = async () => {
      const t0 = performance.now()
      const r = await fetch('/api/files?q=e&s=rel')
      const d = await r.json()
      return { ms: performance.now() - t0, n: Array.isArray(d?.items) ? d.items.length : 0 }
    }
    try {
      await one()
      const runs = [await one(), await one(), await one()].sort((a, b) => a.ms - b.ms)
      const med = runs[1]
      setBench({
        state: 'done',
        text: t('about_bench_done')
          .replace('{ms}', String(Math.round(med.ms)))
          .replace('{n}', String(med.n)),
      })
    } catch {
      setBench({ state: 'err', text: t('about_bench_fail') })
    }
  }

  return (
    <div className="mt-3 border-t border-line/60 pt-3">
      <div className="mb-1.5 text-[12px] text-sub">{t('about_perf')}</div>
      <div className="flex flex-wrap items-center gap-2">
        <button
          onClick={doBench}
          disabled={bench.state === 'busy'}
          data-act="bench-search"
          className="rounded-md border border-line px-2.5 py-1 text-[12px] hover:bg-card disabled:opacity-60"
        >
          {bench.state === 'busy' ? t('about_bench_running') : t('about_bench')}
        </button>
        <span className={`text-[12px] ${bench.state === 'err' ? 'text-red-500' : 'text-sub'}`}>
          {bench.text || ''}
        </span>
      </div>
      {metrics.length > 0 && (
        <div className="mt-2 overflow-hidden rounded-md border border-line">
          <div className="flex items-center justify-between bg-card px-2 py-1 text-[11px] text-sub">
            <span>{t('about_usage')}</span>
            <span className="tabular-nums">{t('about_usage_hint')}</span>
          </div>
          {metrics.map((m) => (
            <div key={m.name} className="flex items-center gap-2 border-t border-line px-2 py-1 text-[11px]">
              <span className="min-w-0 flex-1 truncate font-mono">{m.name}</span>
              <span className="shrink-0 tabular-nums text-sub">
                {Number(m.calls || 0).toLocaleString()} {t('about_usage_calls')}
              </span>
              {m.p95 != null && (
                <span className="shrink-0 tabular-nums text-sub">p95 {Math.round(Number(m.p95))} ms</span>
              )}
              {m.h24 && m.h24.bad > 0 && (
                <span className="shrink-0 tabular-nums text-red-500">
                  {m.h24.bad}/{m.h24.calls}
                </span>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

/** 第 301 项：原来是独立的 AboutModal（设置和侧栏各自弹一个窗）。
 *  现在整块内容搬进设置的「关于」分区，不再有单独的关于页 —— 但里面
 *  查更新 / 授权胶囊 / 官方链接 / 赞助入口的逻辑一行没动。 */
export function AboutSection({
  onSupport,
  isMac = false,
  usage = null,
  usageBusy = false,
  usageShow = false,
  usageText = '',
  usageMsg = '',
  usageStateText = '',
  onUsageToggle = () => {},
  onUsagePreview = () => {},
}: {
  /** 打开独立的「赞助」弹窗（第 185 项）；关于里只留入口，不再内嵌二维码 */
  onSupport: () => void
  /** macOS 预览版没有 Windows 的 zip/bat 自动更新，关于页改为手动换 dmg */
  isMac?: boolean
  /** 第 494 项：匿名使用统计从「常规设置」挪到「关于」；状态仍由设置容器持有 */
  usage?: UsageStatus | null
  usageBusy?: boolean
  usageShow?: boolean
  usageText?: string
  usageMsg?: string
  usageStateText?: string
  onUsageToggle?: () => void
  onUsagePreview?: () => void
}) {
  const [stats, setStats] = useState<Stats>({ files: 0, docs: 0 })
  const [ping, setPing] = useState<Ping>({ ver: '…' })
  // 检查更新：只有点按钮才发请求（要连 GitHub，不能跟着弹窗自动跑）
  const [up, setUp] = useState<{ state: 'idle' | 'busy' | 'done' | 'err'; text?: string; info?: UpdateInfo }>({
    state: 'idle',
  })
  const [installing, setInstalling] = useState(false)
  /** 第 380 项：开源组件弹窗（许可清单 + 模型工件指纹） */
  const [ossOpen, setOssOpen] = useState(false)
  /** 一键升级的下载进度（-1 = 还没拿到第一拍）；后端异步下载，前端轮询 */
  const [dlPct, setDlPct] = useState(-1)
  /** 数据目录复制后的短暂提示（1.6 秒自己回去） */
  const [dirCopied, setDirCopied] = useState(false)
  const dlTimer = useRef<number | null>(null)
  useEffect(() => {
    // 分区是按需挂载的（切到别的分区就卸载），所以这里不用再判 open
    getStats().then(setStats).catch(() => {})
    getPing().then(setPing).catch(() => {})
    setUp({ state: 'idle' })
    return () => {
      if (dlTimer.current) window.clearInterval(dlTimer.current)
      dlTimer.current = null
    }
  }, [])

  const doCheck = async () => {
    setUp({ state: 'busy', text: t('about_checking') })
    const r = await checkUpdate()
    if (!r.ok) {
      // 国内直连 GitHub 经常超时，这里说人话，并把「手动下载」入口给出来
      setUp({
        state: 'err',
        text: t('up_offline'),
      })
      return
    }
    if (r.newer) setUp({ state: 'done', text: t('up_new').replace('{v}', String(r.latest)), info: r })
    else if (r.norelease) setUp({ state: 'done', text: t('up_uptodate').replace('{v}', String(r.latest || ping.ver)), info: r })
    else setUp({ state: 'done', text: t('up_uptodate').replace('{v}', String(r.latest || ping.ver)), info: r })
  }

  const doInstall = async () => {
    setInstalling(true)
    setDlPct(-1)
    let r: { ok: boolean; err?: string; started?: boolean }
    try {
      r = await applyUpdate()
    } catch (e) {
      r = { ok: false, err: String(e) }
    }
    if (!r.ok) {
      setInstalling(false)
      setUp({ state: 'err', text: t('about_dl_fail').replace('{e}', String(r.err || t('about_unknown'))) })
      return
    }
    // 后端已改异步：立即返回 started，下载进度用 /api/update_status 轮询
    const id = window.setInterval(async () => {
      try {
        const s = await updateStatus()
        if (s.state === 'download' || s.state === 'unpack') {
          setDlPct(s.pct ?? 0)
        } else if (s.state === 'done') {
          window.clearInterval(id)
          setDlPct(100)                       // 到这步程序马上自己重启，保持「完成」显示
        } else if (s.state === 'error') {
          window.clearInterval(id)
          setInstalling(false)
          setDlPct(-1)
          setUp({
            state: 'err',
            text: t('about_dl_fail').replace('{e}', String(s.err || t('about_unknown'))),
          })
        }
      } catch {
        /* 后端正在退出重启时读不到，下一轮再说 */
      }
    }, 700)
    dlTimer.current = id
  }

  const openMacDownload = async () => {
    const u = (up.info?.asset && typeof up.info.asset === 'object' ? up.info.asset.url : '')
      || up.info?.page || up.info?.manual_page || ''
    if (!u) return
    await openUrl(u)
  }

  const copyDir = () => {
    if (!ping.dir) return
    copyText(ping.dir)
    setDirCopied(true)
    window.setTimeout(() => setDirCopied(false), 1600)
  }

  return (
    <>
      {/* 第 566 项：整页收在 860px 以内 —— 关于页的内容都是短句和数字，
          铺满设置栏右侧那一千多像素会散成一片，读起来没有焦点。 */}
      <div className="max-w-[860px]">
      <div className="pb-3 text-[15px] font-semibold">{t('about_title')}</div>

      {/* 第 566 项：关于页重做。原来是图标、名字、副标语、22px 蓝色版本号一路居中堆叠，
          左右两片空白，像一张启动画面；数字和路径只能挤成两行小字。
          改成一张品牌卡：左上图标 + 名字/版本胶囊/定位，中间两个数字块，
          底下一条数据目录（可复制、可在资源管理器里打开）。 */}
      <div className="rounded-xl border border-line bg-card/40 p-4">
        <div className="flex items-start gap-3.5">
          <img
            src="/logo.png"
            alt=""
            width={48}
            height={48}
            className="h-12 w-12 shrink-0 rounded-xl"
            onError={(e) => {
              ;(e.currentTarget as HTMLImageElement).style.display = 'none'
            }}
          />
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
              {/* 品牌名统一 Memex；副标语跟随界面语言 */}
              <span className="text-[16px] font-semibold leading-5">Memex</span>
              <span className="rounded-full bg-accent/10 px-2 py-[1px] font-mono text-[11px] tabular-nums text-accent">
                {ping.ver}
              </span>
              <span className="text-[12px] text-sub">{t('about_sub')}</span>
            </div>
            <div className="mt-1 text-[11.5px] leading-5 text-sub">{t('about_local')}</div>
          </div>
        </div>

        {/* 两格数字：数字大、单位小，别再做成一整句「可搜 X 个文件名 · Y 篇正文」 */}
        <div className="mt-3.5 grid grid-cols-2 gap-2">
          <div className="rounded-lg border border-line/60 bg-bg/60 px-3 py-2">
            <div className="text-[19px] font-semibold leading-7 tabular-nums">
              {stats.files.toLocaleString()}
            </div>
            <div className="text-[11px] text-sub">{t('about_stats1')}</div>
          </div>
          <div className="rounded-lg border border-line/60 bg-bg/60 px-3 py-2">
            <div className="text-[19px] font-semibold leading-7 tabular-nums">
              {stats.docs.toLocaleString()}
            </div>
            <div className="text-[11px] text-sub">{t('about_stats2')}</div>
          </div>
        </div>

        {ping.dir && (
          <div className="mt-2 flex items-center gap-2 rounded-lg border border-line/60 bg-bg/60 px-2.5 py-1.5">
            <span className="shrink-0 text-sub">
              <IconFolder size={13} />
            </span>
            <span className="shrink-0 text-[11px] text-sub">{t('about_datadir')}</span>
            <span className="min-w-0 flex-1 truncate font-mono text-[11px] text-sub" title={ping.dir}>
              {ping.dir}
            </span>
            {ping.fallback && (
              <span className="shrink-0 text-[10.5px] text-amber-600">{t('about_fallback')}</span>
            )}
            <button
              onClick={() => openPath(ping.dir || '')}
              className="shrink-0 rounded-md px-1.5 py-0.5 text-[11px] text-sub transition-colors hover:bg-card hover:text-ink"
            >
              {t('open')}
            </button>
            <button
              onClick={copyDir}
              data-act="copy-datadir"
              className="shrink-0 rounded-md border border-line px-1.5 py-0.5 text-[11px] text-sub transition-colors hover:bg-card hover:text-ink"
            >
              {dirCopied ? t('copy_ok') : t('ai_copy')}
            </button>
          </div>
        )}
      </div>

      {/* 检查更新 + 授权：同一行，授权用胶囊占住右侧空位（第 168 项）
          第 566 项：从「一条分割线 + 小标签」改成卡片，跟品牌卡同一套边框，整页才成组。 */}
      <div className="mt-3 rounded-xl border border-line bg-card/30 p-3.5">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[12px] font-medium text-sub">{t('about_ver2')}</span>
          <span className="font-mono text-[11px] tabular-nums text-sub">{ping.ver}</span>
          <button
            onClick={doCheck}
            disabled={up.state === 'busy' || installing}
            className="rounded-md border border-line px-2.5 py-1 text-[12px] hover:bg-card disabled:opacity-60"
          >
            {up.state === 'busy' ? t('about_checking') : t('about_check')}
          </button>
          <span
            className={`text-[12px] ${
              up.state === 'err' ? 'text-red-500' : up.info?.newer ? 'text-accent' : 'text-sub'
            }`}
          >
            {up.text || ''}
          </span>
          {isMac && up.info?.newer && (
            <button
              onClick={() => void openMacDownload()}
              className="ml-auto rounded-md bg-accent px-2.5 py-1 text-[12px] text-white hover:opacity-90"
            >
              {t('about_download')}
            </button>
          )}
          {isMac && up.info?.arch && (
            <span className="text-[11px] text-sub">
              {t('about_mac_arch').replace('{a}', up.info.arch === 'arm64' ? 'Apple silicon' : 'Intel')}
            </span>
          )}
          {!isMac && up.info?.newer && (
            <button
              onClick={doInstall}
              disabled={installing}
              className="ml-auto rounded-md bg-accent px-2.5 py-1 text-[12px] text-white hover:opacity-90 disabled:opacity-60"
            >
              {installing
                ? dlPct >= 0
                  ? `${t('about_downloading')} ${dlPct}%`
                  : t('about_downloading')
                : t('about_download')}
            </button>
          )}
          <LicenseBox open pushedRight={isMac ? true : !up.info?.newer} />
        </div>
        {isMac && (
          <div className="pt-2 text-[11px] leading-5 text-sub">{t('about_mac_manual')}</div>
        )}
        {installing && (
          <div className="pt-2">
            <div className="h-1.5 overflow-hidden rounded-full bg-line">
              {dlPct >= 0 && (
                <div className="h-full bg-accent transition-all" style={{ width: `${dlPct}%` }} />
              )}
            </div>
            <div className="pt-1 text-[11px] leading-4 text-sub">
              {dlPct >= 100 ? t('about_dl_hint') : t('about_downloading')}
            </div>
          </div>
        )}
      </div>

      {/* 官方地址：链接本身写在 brain.py 里（跟着 exe 编译），前端只显示。
          别人改一行 JS 就能换掉写死在前端的链接，但要换这里的得重新打包。 */}
      <OfficialLinks ping={ping} />

      {/* 第 494 项：匿名使用统计放到「关于」——它和版本、隐私说明属于同一类
          产品信息，不再占常规设置的主位；开关默认开，可在这里关掉并预览。 */}
      <div className="mt-3 rounded-xl border border-line bg-card/30 p-3.5" data-usage-share>
        <div className="flex items-start justify-between gap-7">
          <div className="min-w-0 flex-1">
            <div className="text-[12px] font-medium text-sub">{t('usage_share')}</div>
            <div className="mt-0.5 text-[11px] leading-5 text-sub">{t('usage_share_tip')}</div>
          </div>
          <div className="flex max-w-[310px] shrink-0 flex-col items-end gap-1.5 pt-0.5">
            <Toggle
              label={t('usage_share_short')}
              on={!!usage?.share}
              onClick={onUsageToggle}
            />
            <div className={`text-right text-[10.5px] leading-4 ${usage?.last_error && usage?.share ? 'text-amber-600' : 'text-sub'}`}>
              {usageStateText}
            </div>
            {usageMsg && <div className="text-right text-[10.5px] leading-4 text-accent">{usageMsg}</div>}
          </div>
        </div>
        {usage?.share && (
          <div className="mt-2 flex items-center justify-between gap-4">
            <div className="min-w-0 text-[11px] leading-5 text-sub">{t('usage_preview_tip')}</div>
            <button
              type="button"
              disabled={usageBusy}
              onClick={onUsagePreview}
              className="shrink-0 rounded-md border border-line bg-card px-3 py-1.5 text-[12px] text-ink transition-colors hover:border-accent/60 disabled:opacity-50"
            >
              {usageShow ? t('usage_hide') : t('usage_show')}
            </button>
          </div>
        )}
        {usageShow && (
          <pre
            data-usage-preview
            className="mt-2 max-h-56 overflow-auto rounded-md border border-line bg-card/50 p-2.5 text-[10.5px] leading-4 text-sub whitespace-pre-wrap"
          >
            {usageText || t('usage_empty')}
          </pre>
        )}
      </div>

      {/* 第 380 项：开源许可 —— Apache-2.0 / MIT / BSD 都要求随分发附许可原文，
          这里给出组件清单和原文所在目录；正文从 _internal\THIRD-PARTY-NOTICES.md 读。 */}
      <div className="mt-3 rounded-xl border border-line bg-card/30 p-3.5">
        <div className="mb-1.5 text-[12px] font-medium text-sub">{t('oss_entry')}</div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => setOssOpen(true)}
            data-act="open-licenses"
            className="flex items-center gap-1.5 rounded-md border border-line px-2.5 py-1 text-[12px] hover:bg-card"
          >
            <IconFile size={13} />
            {t('oss_open')}
          </button>
          <div className="min-w-0 flex-1 text-[11px] leading-5 text-sub">{t('oss_entry_hint')}</div>
        </div>
      </div>

      {ossOpen && <LicensesModal onClose={() => setOssOpen(false)} />}

      {/* 支持一下：第 185 项起**只留一个入口按钮**，二维码搬进独立弹窗（SupportModal）。
          原来当小方块埋在关于最底下，得滚到底才看得见 —— 用户实测反馈。 */}
      <div className="mt-3 rounded-xl border border-line bg-card/30 p-3.5">
        <div className="mb-1.5 text-[12px] font-medium text-sub">{t('about_support')}</div>
        <div className="flex flex-wrap items-center gap-3">
          <button
            onClick={onSupport}
            data-act="support-about"
            className="flex shrink-0 items-center gap-1.5 rounded-md border border-line px-2.5 py-1 text-[12px] hover:bg-card"
          >
            <span className="text-accent">
              <IconCoffee size={13} />
            </span>
            {t('sponsor')}
          </button>
          <div className="min-w-0 flex-1 text-[11px] leading-5 text-sub">
            {t('about_free')}
            <br />
            {t('about_thanks')}
          </div>
        </div>
      </div>
      </div>
    </>
  )
}

export function Modal({
  title,
  onClose,
  width,
  children,
}: {
  title: string
  onClose: () => void
  width: number
  children: React.ReactNode
}) {
  /* 第 381 项：遮罩必须铺满整个窗口。
     原来这里是 `absolute inset-x-0 bottom-0` + `top: var(--sb-title)`，依赖
     「Modal 挂在页面根节点下」这一前提。但这些弹窗（关于页开源组件、赞助、诊断、
     批量 OCR）都挂在设置抽屉内部，absolute 的参照系变成了抽屉的内容区 ——
     遮罩只从内容区往下铺，上方「设置 / 关于」标题带整条保持亮色，出现
     「上半白、下半灰」的断层（用户截图反馈「一半黑一半白」）。
     改为 portal 到 body + fixed inset-0：与 docview 的灯箱同一套做法，压满全窗。 */
  return createPortal(
    <div
      className="fixed inset-0 z-30 grid place-items-center bg-black/25"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-label={title}
        onClick={(e) => e.stopPropagation()}
        style={{ width }}
        className="max-h-[calc(100%-32px)] max-w-[94vw] overflow-auto rounded-2xl border border-line bg-bg shadow-2xl"
      >
        {/* 标题栏常驻（第 177 项）：关于面板往下翻到底部二维码时标题会滚走，
            和右侧设置栏不一致。这里把标题粘在滚动容器顶部，正文单独一层 p-5。
            bg-bg 必须和弹窗同色 —— 不然滚动内容会从标题底下透出来。 */}
        <div className="sticky top-0 z-10 flex items-center justify-between gap-3 rounded-t-2xl border-b border-line bg-bg px-5 py-3">
          <span className="text-[15px] font-semibold">{title}</span>
          <button onClick={onClose} className="text-sub hover:text-ink" aria-label={t('close')}>
            <IconClose size={16} />
          </button>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>,
    document.body,
  )
}

/* --------------------------------- 时间轴 --------------------------------- */

function iconForName(p: string) {
  const e = (p.match(/\.([A-Za-z0-9]{1,6})$/) || [, ''])[1].toLowerCase()
  if (['png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'ico', 'svg'].includes(e)) return <IconImage size={15} />
  if (['zip', 'rar', '7z', 'tar', 'gz'].includes(e)) return <IconZip size={15} />
  if (['doc', 'docx', 'pdf', 'txt', 'md', 'xls', 'xlsx', 'ppt', 'pptx', 'csv'].includes(e)) return <IconDoc size={15} />
  if (e) return <IconFile size={15} />
  return <IconFolder size={15} />
}

/* 时间轴卡片也要系统真图标：这里复刻一份 App 里那套（同一个 /api/icon） */
function RowIcon({ row }: { row: { p: string; e?: string } }) {
  const [bad, setBad] = useState(false)
  const ext = String(row.e || '').replace(/^\./, '').toLowerCase()
  if (bad) return <span className="text-[11px] text-sub">{ext ? ext.toUpperCase() : t('kind_file')}</span>
  return (
    <img
      src={`/api/icon?p=${encodeURIComponent(row.p)}&e=${encodeURIComponent(ext)}`}
      width={28}
      height={28}
      alt=""
      loading="lazy"
      className="h-7 w-7 object-contain"
      onError={() => setBad(true)}
    />
  )
}

export function timelineCaption(days: number, total: number): string {
  const L = getLang()
  const n = total.toLocaleString()
  // 第 220 项：侧栏「全部」= 3650 天，说明行显示「全部」而不是「最近 3650 天」
  const all = days >= 3650
  if (L === 'zh') return all ? `全部 · 每天列出前 40 个（共 ${n} 条记录）` : `最近 ${days} 天 · 每天列出前 40 个（共 ${n} 条记录）`
  if (L === 'es') return all ? `Todo · primeros 40 por día (${n} en total)` : `${days} días · primeros 40 por día (${n} en total)`
  if (L === 'pt') return all ? `Tudo · primeiros 40 por dia (${n} no total)` : `${days} dias · primeiros 40 por dia (${n} no total)`
  if (L === 'hi') return all ? `सब · रोज़ पहले 40 (कुल ${n})` : `${days} दिन · रोज़ पहले 40 (कुल ${n})`
  return all ? `All · first 40 per day (${n} in total)` : `${days} days · first 40 per day (${n} in total)`
}

/* 第 315 项：这个组件 App 已经不再渲染了（首页改走搜索结果的网格/列表，一套布局）。
   留着是因为它自带「最近 N 天分组」的取数逻辑和 6 条测试，将来要做「按日期分组的首页」
   可以直接拿来；**但不要在 App 里再接第二份渲染路径** —— 两套 JSX 各管一套点击语义，
   才会出现「修好搜索页、首页还是坏的」。真要复活它，先把交互改造成和网格卡片同一套状态。 */
export function Timeline({
  onPick,
  onOpen,
  kind = 'all',
  sort = 'new',
  view = 'list',
  onHover,
  selected,
  onMenu,
  days = 14,
  onTotal,
}: {
  /** 第 314 项补：单击 = 钉住并在右侧详情里预览（不再直接打开） */
  onPick: (p: string) => void
  /** 双击才打开文件 */
  onOpen?: (p: string) => void
  /** 时间轴天数由顶栏控制（第 179 项）：说明行与「7/30 天」搬到顶栏那一行，
      state 跟着上提，否则两处各存一份会互相打架。这里只读。 */
  days?: number
  /** 把「共 N 条记录」报给顶栏，说明行在那边渲染 */
  onTotal?: (n: number) => void
  kind?: string
  /** 排序：时间轴默认按时间倒序，用户换排序时这里也跟着变，否则按钮像坏的 */
  sort?: 'rel' | 'new' | 'old' | 'big' | 'name'
  view?: 'list' | 'grid'
  /** 鼠标划到某一行 → 右侧详情面板跟着显示（没搜索结果时也能用详情） */
  onHover?: (row: { p: string; n?: string; s?: number; m?: number }) => void
  selected?: string
  /** 右键 → 交给 App 渲染那一套「打开 / 在文件夹里定位 / 复制路径 / …」菜单 */
  onMenu?: (e: ReactMouseEvent, p: string) => void
}) {
  const [groups, setGroups] = useState<TimelineGroup[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let alive = true
    setLoading(true)
    getTimeline(days, kind)
      .then((r) => alive && setGroups(r.groups || []))
      .catch(() => alive && setGroups([]))
      .finally(() => alive && setLoading(false))
    return () => {
      alive = false
    }
  }, [days, kind])

  const total = useMemo(() => groups.reduce((a, g) => a + g.n, 0), [groups])

  // 说明行搬到顶栏了：这里只负责把条数交出去（第 179 项）
  useEffect(() => {
    onTotal?.(total)
  }, [total, onTotal])

  // 列宽可拖拽（用户要自己拉宽「路径」列看全路径）：纯前端 localStorage 持久化，
  // 与 view 列表/网格模式同套路（sb_ 前缀），不动后端。表头与数据行共用同一份 grid 模板保证对齐。
  type ColW = { name: number; path: number; size: number; mtime: number }
  const DEFAULT_COLW: ColW = { name: 240, path: 240, size: 48, mtime: 112 }
  const MIN_COLW: ColW = { name: 80, path: 80, size: 44, mtime: 64 }
  const [colW, setColW] = useState<ColW>(() => {
    try {
      const raw = localStorage.getItem('sb_colw')
      if (raw) return { ...DEFAULT_COLW, ...JSON.parse(raw) }
    } catch {}
    return DEFAULT_COLW
  })
  useEffect(() => {
    try { localStorage.setItem('sb_colw', JSON.stringify(colW)) } catch {}
  }, [colW])
  const dragRef = useRef<{ key: keyof ColW; startX: number; startW: number } | null>(null)
  const onColResizeStart = (key: keyof ColW) => (e: ReactMouseEvent) => {
    e.preventDefault()
    e.stopPropagation()
    dragRef.current = { key, startX: e.clientX, startW: colW[key] }
    const move = (ev: MouseEvent) => {
      const r = dragRef.current
      if (!r) return
      const next = Math.max(MIN_COLW[key], r.startW + (ev.clientX - r.startX))
      setColW((w) => ({ ...w, [key]: next } as ColW))
    }
    const up = () => {
      document.removeEventListener('mousemove', move)
      document.removeEventListener('mouseup', up)
      document.body.style.cursor = ''
      document.body.style.userSelect = ''
      dragRef.current = null
    }
    document.addEventListener('mousemove', move)
    document.addEventListener('mouseup', up)
    document.body.style.cursor = 'col-resize'
    document.body.style.userSelect = 'none'
  }
  // 拖拽手柄：故意跨在「列右边界」上（right:-6px + 12px 宽），让用户在两列之间的缝隙处
  // 也能抓住——否则 6px 的细条贴在列内侧，点缝隙就抓空（实测只有最宽的「名称」列好抓，
  // 其余三列用户点不到）。中间画一条 1px 分隔线常驻可见，悬停高亮，提示这里能拖。
  const colHandle = (k: keyof ColW) => (
    <span
      onMouseDown={onColResizeStart(k)}
      className="group absolute right-[-6px] top-0 z-10 flex h-full w-3 cursor-col-resize select-none items-stretch justify-center hover:bg-accent/30"
      title={t('col_resize_hint')}
    >
      <span className="h-full w-px bg-line group-hover:bg-accent" />
    </span>
  )
  const gridCols = `16px minmax(${MIN_COLW.name}px, ${colW.name}fr) minmax(${MIN_COLW.path}px, ${colW.path}fr) minmax(${MIN_COLW.size}px, ${colW.size}fr) minmax(${MIN_COLW.mtime}px, ${colW.mtime}fr)`

  // 每组内部按当前排序重排：相关度在这里退化成时间倒序（时间轴本来就没有相关度）
  const sorted = useMemo(
    () =>
      groups.map((g) => ({
        ...g,
        items: [...g.items].sort((a, b) => {
          if (sort === 'name') return String(a.n || a.p).localeCompare(String(b.n || b.p), 'zh')
          if (sort === 'big') return (b.s || 0) - (a.s || 0)
          if (sort === 'old') return (a.m || 0) - (b.m || 0)
          return (b.m || 0) - (a.m || 0)
        }),
      })),
    [groups, sort],
  )

  if (loading) return <div className="grid h-full place-items-center text-[12px] text-sub">{t('tl_reading')}</div>
  if (!groups.length)
    return (
      <div className="grid h-full place-items-center text-center text-sub">
        <div>
          <div className="text-[14px] text-ink">
            {t(kind === 'dir' ? 'tl_empty_dir' : kind === 'all' ? 'tl_empty_all' : 'tl_empty_kind')
              .replace('{n}', String(days))}
          </div>
          <div className="mt-1 text-[12px]">{t('type_to_search')}</div>
        </div>
      </div>
    )

  return (
    <div className="pb-6">
      {/* 列头：搜索结果的列表有「名称/路径/大小/时间」表头，时间轴以前没有——
          用户不知道右边两列是什么。列宽与下面的行严格对齐；缩略图（grid）模式没有列，不渲染。 */}
      {view === 'list' && (
        <div
          className="sticky top-0 z-[1] grid items-center gap-x-2 border-b border-line bg-bg px-2 pb-1 pt-1 text-[11px] text-sub"
          style={{ gridTemplateColumns: gridCols }}
        >
          <span className="w-4 shrink-0" />
          <span className="relative min-w-0 pr-2">
            <span className="block truncate">{t('col_name_only')}</span>
            {colHandle('name')}
          </span>
          <span className="relative min-w-0 pr-2">
            <span className="block truncate">{t('col_path')}</span>
            {colHandle('path')}
          </span>
          <span className="relative min-w-0 pr-2 text-left">
            <span className="block truncate">{t('col_size')}</span>
            {colHandle('size')}
          </span>
          <span className="relative min-w-0 pr-2 text-left">
            <span className="block truncate">{t('col_mtime')}</span>
            {colHandle('mtime')}
          </span>
        </div>
      )}
      {sorted.map((g) => (
        <section key={g.d}>
          <div className="flex items-baseline gap-2 px-2 pb-1 pt-3">
            <span className="text-[12px] font-semibold text-ink">{dayLabel(g.items[0]?.m ?? 0, undefined, getLang()) || g.label}</span>
            <span className="text-[11px] text-sub">{g.n.toLocaleString()}</span>
            {g.more && (
              <span className="text-[11px] text-sub">
                {getLang() === 'zh' ? `· 只列前 ${g.items.length} 个`
                  : getLang() === 'es' ? `· primeros ${g.items.length}`
                  : getLang() === 'pt' ? `· primeiros ${g.items.length}`
                  : getLang() === 'hi' ? `· पहले ${g.items.length}`
                  : `· first ${g.items.length}`}
              </span>
            )}
          </div>
          {view === 'grid' ? (
            <div className="grid grid-cols-[repeat(auto-fill,minmax(132px,1fr))] gap-2 px-2 pb-2">
              {g.items.map((it) => {
                const name = it.n || baseName(it.p)
                return (
                  <button
                    key={it.p}
                    onClick={() => onPick(it.p)}
                    onDoubleClick={() => onOpen?.(it.p)}
                    onMouseEnter={() => onHover?.({ p: it.p, n: name, s: it.s, m: it.m })}
                    onContextMenu={(e) => {
                      e.preventDefault()
                      onMenu?.(e, it.p)
                    }}
                    className={`overflow-hidden rounded-lg border bg-card text-left ${
                      selected === it.p ? 'border-accent' : 'border-line hover:border-accent/60'
                    }`}
                  >
                    <span className="relative grid h-[86px] place-items-center overflow-hidden bg-bg">
                      {/* 底下永远先放类型图标（系统真图标），缩略图能拿到就盖在上面，
                          拿不到（204）就自然露出来，不会是一块空白 */}
                      <span className="scale-[1.6]">
                        <RowIcon row={{ p: it.p, e: (it.p.match(/\.([A-Za-z0-9]{1,6})$/) || [, ''])[1] }} />
                      </span>
                      <img
                        src={`/api/thumb?p=${encodeURIComponent(it.p)}`}
                        alt=""
                        loading="lazy"
                        className="absolute inset-0 m-auto max-h-[86px] max-w-full object-contain"
                        onError={(e) => {
                          ;(e.currentTarget as HTMLImageElement).style.display = 'none'
                        }}
                      />
                    </span>
                    <span className="block truncate px-1.5 py-1 text-[12px]">{midName(name, 24)}</span>
                    <span className="block px-1.5 pb-1 text-[10px] text-sub">{fmtSize(it.s)}</span>
                  </button>
                )
              })}
            </div>
          ) : (
          g.items.map((it) => {
            const name = it.n || baseName(it.p)
            return (
              <button
                key={it.p}
                onClick={() => onPick(it.p)}
                onDoubleClick={() => onOpen?.(it.p)}
                onMouseEnter={() => onHover?.({ p: it.p, n: name, s: it.s, m: it.m })}
                onContextMenu={(e) => {
                  e.preventDefault()
                  onMenu?.(e, it.p)
                }}
                className={`grid w-full items-center gap-x-2 rounded-md px-2 py-[5px] text-left ${
                  selected === it.p ? 'bg-card' : 'hover:bg-card'
                }`}
                style={{ gridTemplateColumns: gridCols }}
              >
                <span className="w-4 shrink-0 text-sub">{iconForName(it.p)}</span>
                <span className="min-w-0 truncate">{midName(name, 80)}</span>
                <span className="min-w-0 truncate text-[11px] text-sub">{dirName(it.p)}</span>
                <span className="min-w-0 truncate text-left text-[11px] text-sub">{fmtSize(it.s)}</span>
                <span className="min-w-0 truncate text-left font-mono text-[11px] text-sub">{fmtTime(it.m)}</span>
              </button>
            )
          })
          )}
        </section>
      ))}
    </div>
  )
}

/** 把后端用 … 标的命中片段渲染成高亮 */
/** 第 395 项：表格/幻灯片预览里的关键词高亮。
 *  以前只有下面那段「命中的正文」会标红，表格单元格是原样文字 —— 用户要的「深信服」
 *  全在表格里，却得自己一行行找。规则和列表标题高亮一致：按空格拆词、去掉
 *  ext:/size:/dm:/content: 这类语法项和 - 排除项，大小写不敏感。 */
export function qTokens(q: string): string[] {
  return q
    .split(/\s+/)
    .map((s) => s.trim())
    .filter((s) => {
      if (!s) return false
      if (/^[-－]/.test(s)) return false
      if (/^(ext|type|size|dm|content|内容|c):/i.test(s)) return false
      return true
    })
}

export function HiText({ text, q, strong = false }: { text: string; q: string; strong?: boolean }) {
  const raw = String(text ?? '')
  if (!raw || !q) return <>{raw}</>
  const toks = qTokens(q)
  if (!toks.length) return <>{raw}</>
  const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  const parts = raw.split(new RegExp(`(${toks.map(esc).join('|')})`, 'gi'))
  return (
    <>
      {parts.map((seg, i) =>
        i % 2 === 1 ? (
          <mark key={i} className={strong ? 'hl hl-strong' : 'hl'}>
            {seg}
          </mark>
        ) : (
          <span key={i}>{seg}</span>
        ),
      )}
    </>
  )
}

/** 第 401 项：多表 xlsx 里定位命中位置。
 *  以前详情只铺第 1 张表的前 25 行 × 14 列 —— 命中在第 2 张表、或第 81 行 / 第 25 列，
 *  用户就永远看不见（「这个表在详情页看不到命中的，他是多表结构」）。
 *  返回 {si: 表下标, ri: 行下标, ci: 列下标}；先按「命中的正文」片段整行比对，再按词。 */
export type SheetHit = { si: number; ri: number; ci: number }

export function findSheetHit(sheets: SheetTable[], q: string, ctx = ''): SheetHit {
  const none: SheetHit = { si: 0, ri: -1, ci: -1 }
  if (!sheets.length) return none
  const flat = (s: string) => String(s ?? '').replace(/\s+/g, '').toLowerCase()
  const c = flat(ctx)
  if (c.length >= 6) {
    for (let si = 0; si < sheets.length; si++) {
      const rs = sheets[si].rows
      for (let ri = 0; ri < rs.length; ri++) {
        if (flat(rs[ri].join(' ')).includes(c)) return { si, ri, ci: -1 }
      }
    }
  }
  const toks = qTokens(q).map((t) => t.toLowerCase())
  if (!toks.length) return none
  for (let si = 0; si < sheets.length; si++) {
    const rs = sheets[si].rows
    for (let ri = 0; ri < rs.length; ri++) {
      const row = rs[ri]
      for (let ci = 0; ci < row.length; ci++) {
        const cell = String(row[ci] ?? '').toLowerCase()
        if (cell && toks.some((t) => cell.includes(t))) return { si, ri, ci }
      }
    }
  }
  return none
}

function Marked({ text }: { text: string }) {
  const parts = String(text || '').split(/[]/)
  return (
    <span className="break-words">
      {parts.map((seg, i) =>
        i % 2 === 1 ? (
          <mark key={i} className="hl">
            {seg}
          </mark>
        ) : (
          <span key={i}>{seg}</span>
        ),
      )}
    </span>
  )
}

/* --------------------------------- 详情面板 -------------------------------- */

/** 第 413 项：每个预览请求一个短诊断编号，失败卡能把它交给后端换回错误码/原因。 */
function newPreviewId(): string {
  return `pv-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`
}

export function Preview({
  row,
  q = '',
  defaultExpand = false,
  onClose,
  onOpen,
  onReveal,
  onCopy,
  onStep,
  orn = '',
}: {
  row: { p: string; n?: string; s?: number; m?: number; e?: string; b?: string; snip?: string; t?: string }
  /** 当前搜索词：取正文时用它定位命中位置 */
  q?: string
  /** 第 386 项：详情栏默认展开（设置里那个开关；缺省 = 原来那条窄栏） */
  defaultExpand?: boolean
  onClose: () => void
  onOpen: () => void
  onReveal: () => void
  onCopy: () => void
  /** 第 318 项：灯箱里左右翻上一张 / 下一张图（App 传进来，只在图片之间走） */
  onStep?: (d: number) => void
  /** 第 568 项：当前配色的主题小景 id（空串 = 这套配色没有图）。
   *  画在详情栏**正文列的末尾**：内容短就贴在栏底右侧，内容长就跟着正文滚下去。
   *  不单开条带、不绝对定位 —— 既不占内容高度，也不会压到字或被切半截。 */
  orn?: string
}) {
  const name = row.n || baseName(row.p)
  // 第 312 项：图片 / PDF 在详情里给一张预览图；Word / Excel / PPT 给正文首段。

  // 用户原话「在查看图片，pdf，word，excel 的时候，'详情'应该能够显示出来」——
  // 之前详情面板只有类型/大小/修改时间，图片还得跳出去用系统看图器。

  // Word/Excel 不做成图：本机 WPS 没注册 Shell 缩略图处理器（实测 docx 全是 None），

  // 硬撑一张图只会是空白破图；正文首段才是用户真正想确认「这是哪份文件」。

  // 预览取不到（204/解码失败）就安静隐藏，绝不留一块破图占位置。

  /* 第 314 项再补：时间轴的行只有 {p, n}，没有 e（扩展名）——不退回从路径里取后缀，
     从时间轴点出来的图片在详情里就永远不出图（用户看到的「点了还是没法预览」）。 */
  const thumbExt = String(row.e || row.p.split('.').pop() || '')
    .replace(/^\./, '')
    .toLowerCase()
  /* 第 336 项：视频也要在详情里出图 —— 后端 /api/thumb 早就有视频分支
     （VIDEO_EXTS 走 Windows 自带缩略图服务取一帧，8 秒超时 + 磁盘缓存），
     这里只是没把这个扩展名放进详情白名单。详情一次只选一个文件，
     最多一个请求，不存在网格那种几十个并发把 HTTP 线程占死的问题。 */
  const THUMB_IN_DTL = [
    'png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'tif', 'tiff', 'pdf',
    'mp4', 'mkv', 'avi', 'mov', 'wmv', 'flv', 'm4v', 'ts', 'webm', 'mpg', 'mpeg',
    /* 第 385 项：Word/PPT 也出页图 —— 后端先用本机 Office/WPS 转 PDF，
       再和 PDF 走同一个渲染分支（文本框、图表、SmartArt 都能画出来）。
       Excel 不在这里：宽表印成 PDF 只是左上角一小块（实测 10 页里 9 页空白），
       所以 xlsx 走下面「单元格表格」那套，字才是可读的。 */
    'doc', 'docx', 'wps', 'rtf', 'ppt', 'pptx', 'dps',
  ]
  const canThumb = row.t !== 'dir' && THUMB_IN_DTL.includes(thumbExt)
  const [thumbBad, setThumbBad] = useState(false)
  /* 第 314 项补充：详情里那张缩略图以前「点一下就打开文件」，用户原话
     「单击鼠标图片就是打开不是预览」。现在点图 = 原地放大（灯箱），只有「打开」按钮才启动外部程序。 */
  const [zoom, setZoom] = useState(false)
  /* 第 379 项：docx/xlsx 按原版式渲染（读原始文件字节 + 前端渲染器），
     其它格式仍旧只有纯文本 + 「打开」。 */
  const canLayoutView = row.t !== 'dir' && canLayout(row.e || row.p)
  const [docOpen, setDocOpen] = useState(false)
  /* 第 318 项：灯箱里滚轮放大 / 左右翻图。
     - 滚轮必须挂原生监听才能 preventDefault（React 的 onWheel 是 passive 的，拦不住页面滚动）；
     - 缩放用「宽度百分比」，因为 transform 的缩放不改变布局尺寸，滚不出被挡住的部分。 */
  const [scale, setScale] = useState(1)
  /* 第 325 项：PDF 翻页 + 「展开」。
     用户明确要求：默认宽度保持原样，只有点「展开」才把面板与页面图放大。
     页码从 1 开始（用户看到的就是「12 / 36」），后端按 0 基收。 */
  /* 第 386 项：初始是否展开由设置决定；用户点右上角「展开/收起」仍可随时改，
     只在设置里的值真的变了时才重新套一次（选别的文件不会被重置）。 */
  const [expand, setExpand] = useState(!!defaultExpand)
  useEffect(() => {
    setExpand(!!defaultExpand)
  }, [defaultExpand])
  const [page, setPage] = useState(1)
  const [pages, setPages] = useState(0)
  /* 第 390 项：关键词命中第几页（0 = 不知道/没命中，Word 文本框里的字 Find 搜不到就会是 0） */
  const [hitPg, setHitPg] = useState(0)
  /* 第 476 项：所有命中页 + 当前第几处。Gety 预览右上角会给「34/142」并逐处跳，
     这里先落 PDF/Office 页图这一层：点 ‹ › 在命中页之间走，不用自己翻长文档。 */
  const [hitPages, setHitPages] = useState<number[] | null>(null)
  /* 第 399 项：扫描件没有文本层，命中页由后台逐页 OCR 定位；这里显示 [已识别页, 总页数] */
  const [ocrProg, setOcrProg] = useState<[number, number] | null>(null)
  /* 第 406 项：整份 OCR 已经识别完（还没命中就是真的没有，别再让用户干等） */
  const [ocrDone, setOcrDone] = useState(false)
  /* 第 407 项：已识别页数 —— 并进页图 hv，每多识别一页就换个地址重渲 */
  const [ocrN, setOcrN] = useState(0)
  /* 第 397 项：查询词变了要重新问「命中第几页」—— 但别每敲一个字就扫一遍 PDF 文本层，
     停手 400ms 再问。 */
  const [qNow, setQNow] = useState(q)
  useEffect(() => {
    const t = window.setTimeout(() => setQNow(q), 400)
    return () => window.clearTimeout(t)
  }, [q])
  /* 第 332 项：Word/Excel/PPT 没有分页图，正文按 900 字一块当「页」翻。
     textPage 1 基；textPages 由 /api/peek?pg= 返回。 */
  const [textPage, setTextPage] = useState(1)
  /* peek 提前声明：stepBy 里要读 peek.pages 决定箭头是翻页还是换文件，
     键盘监听 effect 的依赖数组也得在声明之后才能引用它。 */
  const [peek, setPeek] = useState<{ ok: boolean; text?: string; why?: string; matched?: boolean; page?: number; pages?: number } | null>(null)
  const [peeking, setPeeking] = useState(false)
  /* 第 385 项：PDF 与 Office 文档共用一套「页图 + 翻页」。名字仍叫 isPdf，
     是因为后面所有翻页/展开/箭头逻辑都挂在它身上，改名只会制造噪音。 */
  const PAGE_EXT = ['pdf', 'doc', 'docx', 'wps', 'rtf', 'ppt', 'pptx', 'dps']
  const isPdf = PAGE_EXT.includes(String(row.e || row.p.split('.').pop() || '').replace(/^\./, '').toLowerCase())
  /* 第 426 项：GIF 不能走 /api/thumb —— 后端会把它缩成静态 PNG 首帧，
     用户看到的就是「不会动」。详情和灯箱都改用原图出口，浏览器才会按 GIF 播放动画。 */
  const isAnimatedGif = thumbExt === 'gif'
  const thumbSrc = (xl: boolean) => {
    if (isAnimatedGif) return `/api/raw?p=${encodeURIComponent(row.p)}`
    return `/api/thumb?p=${encodeURIComponent(row.p)}&big=1${xl ? '&xl=1' : ''}` +
      (isPdf ? `&pg=${page}` : '') +
    /* 第 390 项：Office 页图也带 q —— 后端用它在 Word 里定出命中页、只导那几页。
       第 387 项当初去掉 q 是怕每敲一个字就重排一次转换；现在 key 按文件去重、
       已经排队没开工的任务只会把 q 换新，不会重复转换，所以可以带回来。 */
    (isPdf ? `&q=${encodeURIComponent(qNow)}` : '') +
    /* 第 403 项：扫描件的高亮是后台 OCR 画出来的，第一张图往往在 OCR 跑完之前就发出去了
       （没框），之后浏览器还会按 max-age 缓存一整天 —— 用户就会觉得「扫描件一直不标」。
       把「已识别页数」当成版本号带上：OCR 一有进展地址就变，服务端缓存键也跟着换，
       才会重渲出带黄框的那一页。
       第 407 项：命中页之后 OCR 还在继续识别其余页（同一名字在第 2、3 页也有），
       所以版本号里必须带上 ocrN，不能只用命中页码。 */
    (isPdf && (ocrN > 0 || hitPg)
      ? `&hv=${(hitPg ? 'h' + hitPg : 'o')}-${ocrN}`
      : '') +
    /* 第 413 项：每个预览源一个诊断编号；失败卡拿它去 /api/preview_diag 查可读原因。 */
    `&pid=${encodeURIComponent(pgPid)}` +
    /* 重试用：只用来打破浏览器对 204 的缓存，让同一个地址能真的重发；
       第 412 项：force=1 还要绕过后端 5 分钟失败负缓存，否则重新加载永远 204 */
    (pgTry ? `&t=${pgTry}&force=1` : '')
  }

  /* 第 387 项：Office 首次预览要后台把文档转成 PDF，**几秒到几十秒都有可能**
     （实测 57MB 的 docx 25 秒都转不完，第 385 项那版的同步超时就是在这里把整机拖卡的）。
     所以详情栏不再「失败一次就判死」：隔一会儿自动重发，最多 20 次（约 45 秒）。
     PDF 与图片不依赖转换，仍旧一次失败就回落。 */
  const isOfficePage = isPdf && thumbExt !== 'pdf'
  const [pgTry, setPgTry] = useState(0)
  const [thmbOk, setThmbOk] = useState(false)
  /* 第 413 项：同一份文件/同一页重试时复用同一个诊断编号；换文件或翻页才换新的。 */
  const [pgPid, setPgPid] = useState(() => newPreviewId())
  const [failInfo, setFailInfo] = useState<PreviewDiag | null>(null)
  const [diagCopied, setDiagCopied] = useState(false)
  const retryTimer = useRef<number | null>(null)
  /* 第 390 项：「已经自动跳到命中页」只跳一次 —— 用户自己翻走之后不许再拽回来 */
  const jumpedHit = useRef(false)
  useEffect(() => {
    setPgTry(0)
    setThmbOk(false)
    setThumbBad(false)
    setPgPid(newPreviewId())
    setFailInfo(null)
    setDiagCopied(false)
    if (retryTimer.current) window.clearTimeout(retryTimer.current)
    retryTimer.current = null
  }, [row.p, page])
  useEffect(
    () => () => {
      if (retryTimer.current) window.clearTimeout(retryTimer.current)
    },
    [],
  )

  /* 第 413 项：失败后拿诊断编号换可读原因。网络失败不能把失败卡本身弄没。 */
  const loadPreviewDiag = () => {
    if (!pgPid) return
    getPreviewDiag(pgPid)
      .then((r) => { if (r.diag) setFailInfo(r.diag) })
      .catch(() => {})
  }

  /* 第 413 项：不能永远停在「正在加载」。PDF/图片 30 秒、Office 45 秒没出图就转失败卡，
     用户至少能用「重试 / 打开原件 / 复制诊断编号」，而不是对着空白等。 */
  useEffect(() => {
    if (!canThumb || thmbOk || thumbBad) return
    const ms = isOfficePage ? 45000 : 30000
    const tm = window.setTimeout(() => {
      setThumbBad(true)
      loadPreviewDiag()
    }, ms)
    return () => window.clearTimeout(tm)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [canThumb, row.p, page, thmbOk, thumbBad, isOfficePage, pgPid])
  const previewFailText = (d: PreviewDiag | null): string => {
    const code = d?.code || ''
    if (code === 'PREVIEW_MISSING') return t('preview_fail_missing')
    if (code === 'ENCRYPTED') return t('preview_fail_encrypted')
    if (code === 'TIMEOUT' || code === 'OUT_OF_MEMORY') return t('preview_fail_timeout')
    if (code === 'OFFICE_EXPORT') return t('preview_fail_office_export')
    if (code === 'OFFICE_CONVERT') return t('preview_fail_office_convert')
    if (code === 'OFFICE_ENGINE') return t('preview_fail_office_engine')
    if (code === 'FILE_BUSY') return t('preview_fail_file_busy')
    if (isOfficePage) return t('preview_fail_office')
    if (code === 'PDF_OPEN') return t('preview_fail_pdf_open')
    if (code === 'PDF_RENDER') return t('preview_fail_pdf_render')
    if (isPdf) return t('preview_fail_pdf_render')
    if (code === 'PREVIEW_FORMAT' || code === 'IMAGE_DECODE') return t('preview_fail_image')
    return t('preview_fail_generic')
  }

  const zoomRef = useRef<HTMLDivElement | null>(null)
  /* 第 332 项：← → 的语义改成「先在当前文件里翻页，翻到头才换文件」。
     用户原话：「点击→他会跳转到下一个文件，而不是下一页……如果最后一页也看完了→
     才是下一份文件，这样的逻辑才对。」Word/Excel 在详情里只有正文首段、没有分页图，
     本来就没有「下一页」，所以它们仍然直接换文件。 */
  const stepBy = (d: number) => {
    /* 第 332 项：先在本文件里翻页，翻到头才换文件（规则见 lib/paging.ts，有单测）。 */
    const box = {
      isPdf,
      page,
      pages,
      textPage,
      textPages: peek?.ok ? Number(peek.pages || 0) : 0,
    }
    const r = resolveStep(box, d)
    if (r.to === 'page') {
      setScale(1)
      setPage(r.page)
      return
    }
    if (r.to === 'textPage') {
      setScale(1)
      setTextPage(r.textPage)
      void loadPeek(r.textPage)
      return
    }
    setScale(1)
    onStep?.(d)
  }
  /* 第 318 项：换到另一行时**不要关灯箱** —— 用户就是要在放大状态下左右翻图。
     只重置「这一张取不到图」的标记和缩放倍数。 */
  useEffect(() => { setThumbBad(false); setScale(1) }, [row.p])
  /* 第 325 项：换文件时页码归 1，并问一下这个 PDF 有多少页（不问就没有「/ 36」）。
     第 387 项：Office 是「先排队、几秒后才出图」，刚选中时 pdfmeta 还是 0（PDF 还没转出来）。
     第 388 项：页数要**轮询**到拿到为止，否则翻页器一直不出现（真机截图踩到）。
     第 390 项：后端还会回「关键词命中第几页」，这里拿到就直接停在那一页 ——
     180 页的 docx 用户要看的就那一页，不是第 1 页。用户自己翻过页之后就不再跳。 */
  useEffect(() => {
    setPage(1)
    setPages(0)
    setHitPg(0)
    setHitPages(null)
    setOcrProg(null)
    setOcrDone(false)
    setOcrN(0)
    jumpedHit.current = false
    if (!isPdf) return
    let alive = true
    let tries = 0
    let timer: number | null = null
    const ask = () => {
      /* 第 398 项：把「命中的正文」那一段一起带上 —— 后端用它把命中页对齐到
         片段所在的页，而不是「这份文档里第一个出现这个词的页」。 */
      fetch(`/api/pdfmeta?p=${encodeURIComponent(row.p)}&q=${encodeURIComponent(qNow)}` +
        `&s=${encodeURIComponent((row.b || row.snip || '').replace(/<\/?mark>/gi, ''))}`,
        { headers: { 'Sec-Fetch-Site': 'same-origin' } })
        .then((r) => r.json())
        .then((j: { pages?: number; hit?: number; done?: boolean; state?: string; ocr?: [number, number] | null; ocr_done?: boolean; ocr_n?: number }) => {
          if (!alive || !j) return
          /* 第 391 项：后台明确说「这份转不出来」（卡死/失败冷却中），就别再转圈了 ——
             直接停掉重试、显示失败提示（还能用「打开」看原件）。 */
          if (j.state === 'failed') {
            setThumbBad(true)
            /* 第 417 项：后台已经判死时顺手取诊断原因，别让失败卡先显示泛化文案。 */
            loadPreviewDiag()
            return
          }
          const op = j.ocr ? [Number(j.ocr[0]), Number(j.ocr[1])] as [number, number] : null
          setOcrProg(op)
          setOcrDone(!!j.ocr_done)
          setOcrN(Number(j.ocr_n || 0))
          const p = Number(j.pages || 0)
          if (p) setPages(p)
          const hit = Number(j.hit || 0)
          if (hit !== hitPg) setHitPg(hit)
          if (hit > 1 && !jumpedHit.current) {
            jumpedHit.current = true
            setPage(hit)
          }
          /* 页数到手、而且已按当前查询词算过（done）就不用再问了；
             Office 换了关键词时会重导那一段，done 变 true 之前继续等 → 才能跳到新的命中页 */
          if (p > 0 && j.done !== false) return
          /* 第 399 项：扫描件在 OCR，最多等 60 轮（约 90 秒），找到了就跳过去 */
          const limit = op ? 60 : 20
          if (++tries < limit) timer = window.setTimeout(ask, op ? 1500 : 1500)
        })
        .catch(() => {
          if (alive && ++tries < 20) timer = window.setTimeout(ask, 1500)
        })
    }
    ask()
    return () => {
      alive = false
      if (timer) window.clearTimeout(timer)
    }
  }, [row.p, isPdf, qNow, row.b, row.snip])
  /* 第 476 项：PDF 的全部命中页。只在「用户真的在看一份 PDF 且有关键词」时问一次；
     后端按文件 mtime + 词缓存，翻页/缩放不会重复扫。 */
  useEffect(() => {
    if (!isPdf || !qNow || !String(row.p || '').toLowerCase().endsWith('.pdf')) {
      setHitPages(null)
      return
    }
    let alive = true
    fetch(
      `/api/page_hits?p=${encodeURIComponent(row.p)}&q=${encodeURIComponent(qNow)}` +
        `&s=${encodeURIComponent((row.b || row.snip || '').replace(/<\/?mark>/gi, ''))}`,
      { headers: { 'Sec-Fetch-Site': 'same-origin' } },
    )
      .then((r) => r.json())
      .then((j: { ok?: boolean; pages?: number[] }) => {
        if (!alive) return
        const arr = Array.isArray(j?.pages) ? j!.pages!.map((x) => Number(x)).filter((x) => x > 0) : []
        setHitPages(arr)
      })
      .catch(() => {
        if (alive) setHitPages(null)
      })
    return () => {
      alive = false
    }
  }, [row.p, row.b, row.snip, isPdf, qNow])
  useEffect(() => {
    if (!zoom) return
    const el = zoomRef.current
    if (!el) return
    const onWheel = (e: WheelEvent) => {
      e.preventDefault()
      // 向上滚（deltaY < 0）= 放大
      setScale((s) => Math.min(4, Math.max(0.5, Math.round((s + (e.deltaY < 0 ? 0.15 : -0.15)) * 100) / 100)))
    }
    el.addEventListener('wheel', onWheel, { passive: false })
    return () => el.removeEventListener('wheel', onWheel)
  }, [zoom])
  useEffect(() => {
    if (!zoom) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.stopPropagation()
        setZoom(false)
        return
      }
      // 第 318 项：灯箱里 ← → 翻上一张 / 下一张（会同时把列表选中挪过去）
      // 第 332 项：PDF 先在本文件里翻页，翻到第一/最后一页才换文件。
      if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
        if (!onStep) return
        e.preventDefault()
        e.stopPropagation()
        stepBy(e.key === 'ArrowLeft' ? -1 : 1)
      }
    }
    window.addEventListener('keydown', onKey, true)
    return () => window.removeEventListener('keydown', onKey, true)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [zoom, onStep, isPdf, page, pages, textPage, peek])
  // 命中片段是现成的（搜索时后端已带回），直接展示；
  // 没有片段（只是文件名命中）才让用户点一下按需读正文——docs 表按 path 查是全表扫，
  // 不能挂在 hover 上，否则鼠标一划就几百毫秒。
  useEffect(() => {
    setPeek(null)
    setPeeking(false)
    setTextPage(1)
  }, [row.p])

  /* 第 332 项：pg 传了就是「按块看正文」，箭头才能翻页而不是换文件。 */
  const loadPeek = async (pg = 1) => {
    setPeeking(true)
    try {
      const r = await fetch(
        `/api/peek?p=${encodeURIComponent(row.p)}&q=${encodeURIComponent(q)}&pg=${pg}`,
        { headers: { 'Sec-Fetch-Site': 'same-origin' } },
      )
      const j = (await r.json()) as { ok: boolean; text?: string; why?: string; matched?: boolean; page?: number; pages?: number }
      setPeek(j)
      setTextPage(Number(j.page || pg) || 1)
    } catch {
      setPeek({ ok: false, why: 'error' })
    } finally {
      setPeeking(false)
    }
  }
  const snip = row.b || row.snip || ''
  // 只有「文档类」才值得读正文：exe/音频/视频/文件夹既没正文，点了也是空
  const DOC_EXT = ['doc', 'docx', 'pdf', 'txt', 'md', 'rtf', 'xls', 'xlsx', 'csv', 'ppt', 'pptx', 'wps', 'et', 'dps', 'epub']
  const e0 = String(row.e || '').replace(/^\./, '').toLowerCase()
  const canPeek = row.t !== 'dir' && (DOC_EXT.includes(e0) || (!e0 && row.t === 'doc'))
  /* 第 385 项：Word/Excel/PPT 选中就**自动**内嵌预览，不再要求先点「预览版面」。
     体积超标（>12MB 的扫描件）不自动铺版面 —— 硬铺会把 WebView 卡住，那种还是留给大窗。 */
  const inlineExt = String(row.e || row.p.split('.').pop() || '').replace(/^\./, '').toLowerCase()
  /* 第 385 项：Excel 系（xls/xlsx/et）用「单元格表格」当主预览 —— 可读、可滚，
     不像 Page 图那样被打印分页切成一小块。其余（docx/pptx）先出页图，
     页图取不到时才回落到纯前端渲染。 */
  /* 第 405 项：CSV/TSV 也走「单元格表格」（以前只有 xls/xlsx/et，csv 连预览块都不出现）。
     pptx 的幻灯片文字预览改成「主预览」：WPS 转页图要好几秒（60MB 的课件更久），
     这期间详情栏以前是空的；现在先立刻铺文字，页图转好了再叠在上面。 */
  const SHEET_EXT = ['xls', 'xlsx', 'et', 'csv', 'tsv']
  const INLINE_PRIMARY = [...SHEET_EXT, 'pptx']
  const inlinePrimary = INLINE_PRIMARY.includes(inlineExt)
  const inlineOversize = !!(row.s && row.s > INLINE_MAX_BYTES)
  const canInlineView = row.t !== 'dir' && canInline(inlineExt) && !inlineOversize
  type InlinePreview = {
    st: 'idle' | 'loading' | 'ok' | 'fail'
    pages?: number
    sheets?: SheetTable[]
    slides?: SlideText[]
    why?: string
  }
  const [inline, setInline] = useState<InlinePreview>({ st: 'idle' })
  /* 第 401 项：多表 xlsx 当前显示哪张表（null = 跟着命中走） */
  const [sheetPick, setSheetPick] = useState<number | null>(null)
  const inlineBox = useRef<HTMLDivElement | null>(null)
  const sheetBox = useRef<HTMLDivElement | null>(null)
  const sheetGrid = useRef<HTMLDivElement | null>(null)
  const hitRowRef = useRef<HTMLTableRowElement | null>(null)
  const hitCellRef = useRef<HTMLTableCellElement | null>(null)
  useEffect(() => {
    setInline({ st: 'idle' })
    setSheetPick(null)
    if (!canInlineView) return
    if (!inlinePrimary && !thumbBad) return   // 有页图就别再铺一份
    const el = inlineBox.current
    let alive = true
    setInline({ st: 'loading' })
    const pump = async () => {
      try {
        if (inlineExt === 'docx') {
          // 只有 docx 需要容器（docx-preview 直接把页面挂进去）
          if (!el) {
            if (alive) setInline({ st: 'idle' })
            return
          }
          const pages = await renderDocxInline(row.p, el, INLINE_MAX_BYTES)
          if (alive) setInline({ st: 'ok', pages })
        } else if (SHEET_EXT.includes(inlineExt)) {
          /* 第 401 项：多表文件命中可能在别的表 / 靠后的行与列 —— 行给到 400、列 26，
             全部工作表都读，前端再按命中位置切窗口显示。 */
          const sheets = await readSheets(row.p, 400, 26)
          if (alive) setInline({ st: 'ok', sheets })
        } else if (inlineExt === 'pptx') {
          const slides = await readPptxSlides(row.p, 8, INLINE_MAX_BYTES)
          if (alive) setInline(slides.length ? { st: 'ok', slides } : { st: 'fail', why: t('pv_no_text') })
        } else {
          if (alive) setInline({ st: 'idle' })
        }
      } catch (e) {
        if (alive) setInline({ st: 'fail', why: (e as Error).message || String(e) })
      }
    }
    void pump()
    return () => { alive = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [row.p, canInlineView, inlineExt, thumbBad, inlinePrimary])
  /* 第 401 项：表格铺好后跳到命中单元格 —— 看起来就和「命中页」一样，不用自己翻。
     只滚表格这个盒子（不 scrollIntoView，免得把整个详情栏/页面一起滚跑）。 */
  useEffect(() => {
    if (inline.st !== 'ok' || !inline.sheets) return
    /* 铺表、字体、横向滚动都会改布局，一次可能算不准 —— 连做三次（60/250/600ms）。 */
    const jump = () => {
      const box = sheetGrid.current
      const cellEl = hitCellRef.current
      if (!box || !cellEl) return
      const left = cellEl.offsetLeft - box.clientWidth / 3
      box.scrollLeft = Math.max(0, Math.min(left, box.scrollWidth - box.clientWidth))
    }
    const t1 = window.setTimeout(jump, 60)
    const t2 = window.setTimeout(jump, 250)
    const t3 = window.setTimeout(jump, 600)
    return () => {
      window.clearTimeout(t1)
      window.clearTimeout(t2)
      window.clearTimeout(t3)
    }
  }, [inline, sheetPick])
  // 第 312 项：Word/Excel/PPT 不显示图，改成进面板就把正文首段拉出来。
  // 只在这三类上自动拉；txt/pdf 这类本来就长，还是让用户自己点「读取正文」，
  // 免得选一下就扫全表（/api/peek 是按 path 查 docs）。
  const AUTO_PEEK_EXT = ['doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'wps', 'et', 'dps']
  useEffect(() => {
    if (row.t === 'dir' || snip) return
    if (!AUTO_PEEK_EXT.includes(e0)) return
    if (canThumb && !thumbBad) return   // 第 385 项：已经有页图了，别再拉纯文本
    if (canInlineView) return           // Excel 表格预览 / 页图失败时的回落，都不重复拉文本
    void loadPeek()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [row.p])
  return (
    <aside className={`flex h-full ${expand ? 'w-[560px]' : 'w-[340px]'} shrink-0 flex-col border-l border-line text-[12px]`}>
      <div className="min-h-0 flex-1 overflow-auto px-3 py-2">
      <div className="flex min-h-full flex-col">
      <div className="flex items-center justify-between pb-2">
        <span className="text-[11px] uppercase tracking-wide text-sub">{t('dtl_title')}</span>
        <div className="flex items-center gap-2">
          {/* 第 325 项：展开 / 收起。展开后详情栏和 PDF 页面一起变大，正文小字才读得清。
              第 410 项：表格 / 幻灯片这类内嵌预览也要能展开，否则 340px 宽的详情栏里
              表格挤成一条、幻灯片一行一断，教程和实际使用都看不清。 */}
          <button
            onClick={() => setExpand((x) => !x)}
            title={expand ? t('collapse') : t('expand')}
            className="rounded border border-line px-1.5 py-0.5 text-[10px] text-sub hover:text-ink"
          >
            {expand ? t('collapse') : t('expand')}
          </button>
          <button onClick={onClose} className="text-sub hover:text-ink" aria-label={t('dtl_close')}>
            <IconClose size={14} />
          </button>
        </div>
      </div>
      {canThumb && (
        thumbBad ? (
          <div className="mb-1 grid min-h-[160px] place-items-center rounded-md bg-card px-4 py-6 text-center">
            <div className="w-full">
              <div className="text-[12px] font-medium leading-5 text-ink">
                {previewFailText(failInfo)}
              </div>
              <div className="mt-2 break-all font-mono text-[10px] text-sub/80">
                {t('preview_diag_label')}: {pgPid}
                {failInfo?.code ? ` · ${failInfo.code}` : ''}
              </div>
              <div className="mt-3 flex flex-wrap items-center justify-center gap-2">
                <button
                  onClick={() => { setThmbOk(false); setThumbBad(false); setPgTry((v) => v + 1) }}
                  className="rounded-md border border-line bg-card px-3 py-1 text-[12px] text-ink hover:border-accent/60"
                >
                  {t('preview_retry')}
                </button>
                <button
                  onClick={() => onOpen()}
                  className="rounded-md bg-accent px-3 py-1 text-[12px] text-white hover:opacity-90"
                >
                  {t('preview_open_original')}
                </button>
                <button
                  onClick={() => {
                    if (copyText(pgPid)) setDiagCopied(true)
                  }}
                  className="rounded-md border border-line bg-card px-3 py-1 text-[12px] text-sub hover:border-accent/60 hover:text-ink"
                >
                  {diagCopied ? t('preview_diag_copied') : t('preview_copy_diag')}
                </button>
              </div>
            </div>
          </div>
        ) : (
          <button
            onClick={() => setZoom(true)}
            title={t('preview')}
            className={`mb-1 grid shrink-0 ${expand ? 'max-h-[70vh]' : 'max-h-[420px]'} w-full cursor-zoom-in place-items-center overflow-hidden rounded-md bg-card`}
          >
            {!thmbOk && (
              <div className="grid min-h-[200px] w-full place-items-center px-4 text-center text-[12px] text-sub">
                {isPdf ? t('preview_loading_pdf').replace('{n}', String(page)) : t('preview_loading')}
              </div>
            )}
            <img
              src={thumbSrc(expand)}
              alt=""
              className={`${thmbOk ? 'block' : 'hidden'} ${expand ? 'max-h-[70vh]' : 'max-h-[420px]'} w-auto max-w-full object-contain`}
              onLoad={() => { setThmbOk(true); setThumbBad(false); setFailInfo(null) }}
              onError={() => {
                /* 第 411 项：PDF 页图只要失败一次就永久隐藏，会留下一大片空白；
                   实测大图渲染本身只要 0.2 秒，多半是窗口缩放/切换时请求被中断。
                   所以 PDF 也重试 3 次，仍失败才显示明确的错误与重试按钮。
                   第 413 项：最后一次失败后拿 pid 查后端错误码，给出「打开失败/渲染失败/加密」而不是猜。 */
                const cap = isOfficePage ? 20 : (isPdf ? 3 : 1)
                if (pgTry + 1 < cap) {
                  if (retryTimer.current) window.clearTimeout(retryTimer.current)
                  retryTimer.current = window.setTimeout(
                    () => setPgTry((v) => v + 1),
                    pgTry < 4 ? 1200 : 2500,
                  )
                } else {
                  setThumbBad(true)
                  loadPreviewDiag()
                }
              }}
            />
          </button>
        )
      )}
      {canThumb && isOfficePage && !thmbOk && !inlinePrimary && !thumbBad && (
        <div className="-mt-0.5 mb-2 text-center text-[10px] text-sub">
          {thumbBad
            ? t('pv_thumb_fail')
            : t('pv_thumb_first')}
        </div>
      )}
      {isPdf && pages > 1 && (
        <div className="mb-2 flex items-center justify-center gap-2 text-[11px] text-sub">
          <button
            disabled={page <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            aria-label={t('prev')}
            className="rounded border border-line px-2 py-0.5 hover:text-ink disabled:opacity-40"
          >
            ‹
          </button>
          <span className="tabular-nums">{page} / {pages}</span>
          {/* 第 390 项：命中页 —— 用户翻走了还能一键跳回去；停在命中页时直接标出来。
              第 476 项：PDF 有全部命中页时升级成「命中 3 / 17」，用 ‹ › 逐处跳。 */}
          {hitPages && hitPages.length > 1 ? (
            <span className="inline-flex items-center gap-1 rounded border border-line px-1 py-0.5 text-[10px]">
              <button
                onClick={() => {
                  const i = Math.max(0, hitPages.indexOf(page))
                  setPage(hitPages[Math.max(0, i - 1)])
                }}
                disabled={hitPages.indexOf(page) <= 0}
                title={t('pv_hit_prev')}
                className="px-0.5 hover:text-ink disabled:opacity-30"
              >
                ‹
              </button>
              <span className="tabular-nums">
                {t('pv_hit_count')
                  .replace('{i}', String(Math.max(1, hitPages.indexOf(page) + 1)))
                  .replace('{n}', String(hitPages.length))}
              </span>
              <button
                onClick={() => {
                  const i = hitPages.indexOf(page)
                  setPage(hitPages[Math.min(hitPages.length - 1, (i < 0 ? 0 : i) + 1)])
                }}
                disabled={hitPages.indexOf(page) >= hitPages.length - 1}
                title={t('pv_hit_next')}
                className="px-0.5 hover:text-ink disabled:opacity-30"
              >
                ›
              </button>
            </span>
          ) : hitPages && hitPages.length === 1 ? (
            <span className="text-[10px] opacity-70">{t('pv_hit_one')}</span>
          ) : (
            <>
              {hitPg > 0 && page !== hitPg && (
                <button
                  onClick={() => setPage(hitPg)}
                  title={t('pv_hit_jump_title').replace('{n}', String(hitPg))}
                  className="rounded border border-line px-1.5 py-0.5 text-[10px] hover:text-ink"
                >
                  {t('pv_hit_jump').replace('{n}', String(hitPg))}
                </button>
              )}
              {hitPg > 0 && page === hitPg && (
                <span className="text-[10px] opacity-70">{t('pv_hit_page')}</span>
              )}
            </>
          )}
          <button
            disabled={page >= pages}
            onClick={() => setPage((p) => Math.min(pages, p + 1))}
            aria-label={t('next')}
            className="rounded border border-line px-2 py-0.5 hover:text-ink disabled:opacity-40"
          >
            ›
          </button>
        </div>
      )}
      {/* 第 397/399 项：扫描件的命中页靠后台 OCR 找，识别期间给进度。
          第 406 项：Word/PPT 里贴的扫描图也一样（这时 isOfficePage 为真，也要显示）；
          而且只有「OCR 真的跑过」才提示 —— 普通文字 PDF 搜不到词不该看见这句话。 */}
      {q && hitPg === 0 && pages > 0 && (ocrProg || ocrDone) && (
        <div className="mb-1 text-center text-[10px] text-sub">
          {ocrProg
            ? (ocrProg[1] > 0
              ? t('pv_ocr_progress')
                .replace('{i}', String(ocrProg[0]))
                .replace('{n}', String(ocrProg[1]))
              : t('pv_ocr_progress_one').replace('{i}', String(ocrProg[0])))
            : t('pv_ocr_done')}
        </div>
      )}
      {q && isPdf && hitPages && hitPages.length === 0 && !ocrProg && !ocrDone && (
        <div className="mb-1 text-center text-[10px] text-sub">
          {t('pv_body_miss')}
        </div>
      )}
      {zoom && !thumbBad && (
        <div
          ref={zoomRef}
          className="fixed inset-0 z-[70] overflow-auto bg-black/80 p-6"
          onClick={() => setZoom(false)}
          role="dialog"
          aria-modal="true"
          aria-label={name}
        >
          <div className="mx-auto grid min-h-full w-fit place-items-center">
            {/* 第 318 项：宽度按百分比给（默认 92vw），滚轮在手改这个数 ——
                transform 缩放不占布局，放大后画面会被裁掉、滚不到边。 */}
            <img
              src={thumbSrc(true)}
              alt=""
              className="rounded-md object-contain shadow-2xl"
              style={{ width: `${92 * scale}vw`, maxWidth: 'none' }}
              draggable={false}
            />
          </div>
          {/* 左右翻图：点按钮不关灯箱（onClick 里停掉冒泡）
              第 332 项：PDF 同一份里先翻页，翻到头才换文件（见 stepBy）。 */}
          {onStep && (
            <>
              <button
                onClick={(e) => {
                  e.stopPropagation()
                  stepBy(-1)
                }}
                aria-label={isPdf && pages > 1 ? t('prev') : t('pv_prev_image')}
                className="fixed left-2 top-1/2 z-[71] grid h-10 w-10 -translate-y-1/2 place-items-center rounded-full bg-black/50 text-[18px] text-white hover:bg-black/70"
              >
                ‹
              </button>
              <button
                onClick={(e) => {
                  e.stopPropagation()
                  stepBy(1)
                }}
                aria-label={isPdf && pages > 1 ? t('next') : t('pv_next_image')}
                className="fixed right-2 top-1/2 z-[71] grid h-10 w-10 -translate-y-1/2 place-items-center rounded-full bg-black/50 text-[18px] text-white hover:bg-black/70"
              >
                ›
              </button>
            </>
          )}
          <div className="pointer-events-none fixed bottom-4 left-0 right-0 text-center text-[11px] text-white/80">
            {name}
            {isPdf && pages > 1 ? ` · ${page} / ${pages}` : ''} · {Math.round(scale * 100)}% · {t('pv_zoom_hint')} · ← →{' '}
            {isPdf && pages > 1 ? t('pv_page_word') : t('pv_image_word')} · {t('close')}{t('pv_close_esc')}
          </div>
        </div>
      )}
      <div className="flex items-start gap-2 pb-2">
        <span className="mt-[2px] text-sub">{iconForName(row.p)}</span>
        <span className="break-all text-[13px] font-medium leading-5">{name}</span>
      </div>
      <div className="break-all rounded-md bg-card px-2 py-1.5 font-mono text-[10px] leading-4 text-sub">{row.p}</div>
      <dl className="mt-3 space-y-1.5">
        <div className="flex gap-2">
          <dt className="w-14 shrink-0 text-sub">{t('dtl_type')}</dt>
          <dd>{row.t === 'dir' ? t('kind_dir') : (row.e || t('kind_file')).toString().replace(/^\./, '').toUpperCase()}</dd>
        </div>
        {row.t !== 'dir' && (
          <div className="flex gap-2">
            <dt className="w-14 shrink-0 text-sub">{t('dtl_size')}</dt>
            <dd>{fmtSize(row.s)}</dd>
          </div>
        )}
        <div className="flex gap-2">
          <dt className="w-14 shrink-0 text-sub">{t('dtl_mtime')}</dt>
          <dd className="font-mono text-[11px]">{fmtTime(row.m)}</dd>
        </div>
      </dl>
      {row.t !== 'dir' && !(thumbBad && inline.st === 'fail')
        && ((canInlineView && (inlinePrimary || thumbBad)) || inlineOversize) && inlineExt && (
        <div className="mt-3">
          <div className="mb-1 flex items-center justify-between text-[10px] text-sub">
            <span>
              {inlineExt === 'docx' ? t('pv_layout') : SHEET_EXT.includes(inlineExt) ? t('pv_sheet') : t('pv_slides')}
              {inline.st === 'ok' && inline.pages ? t('pv_pages_suffix').replace('{n}', String(inline.pages)) : ''}
            </span>
            {inline.st === 'loading' && <span>{t('dtl_reading')}</span>}
            {inlineOversize && <span>{t('pv_oversize')}</span>}
          </div>
          {canInlineView && !inlinePrimary && (
            <div
              ref={inlineBox}
              className="max-h-[46vh] overflow-auto rounded-md border border-line bg-card p-1"
            />
          )}
          {inline.st === 'ok' && inline.sheets && inline.sheets.length > 0 && (() => {
            const sheets = inline.sheets
            const hit = findSheetHit(sheets, q, snip)
            const si = sheetPick != null && sheetPick >= 0 && sheetPick < sheets.length ? sheetPick : hit.si
            const sh = sheets[si]
            const focus = si === hit.si ? hit.ri : -1
            /* 命中行放在窗口第 4 行 —— 不再依赖 scrollTop（表格刚铺出来时高度还算不准，
               之前 scrollTop 会被后面的布局变化吃掉）。 */
            const start = focus >= 0 ? Math.max(0, focus - 3) : 0
            const end = focus >= 0 ? Math.min(sh.rows.length, focus + 30) : Math.min(sh.rows.length, 60)
            /* 第 401 项：窗口从命中行附近开始时，把第 1 行（表头）钉在顶部 ——
               不然滚过去只剩数据，看不出哪一列是什么。 */
            const shown: Array<{ ri: number; r: string[]; head: boolean }> = []
            if (start > 0 && sh.rows.length) shown.push({ ri: 0, r: sh.rows[0], head: true })
            for (let i = start; i < end; i++) shown.push({ ri: i, r: sh.rows[i], head: false })
            return (
              <div ref={sheetBox} className="rounded-md border border-line bg-card p-1">
                {sheets.length > 1 && (
                  <div className="mb-1 flex max-h-[52px] flex-wrap gap-1 overflow-auto px-0.5">
                    {sheets.map((s, i) => (
                      <button
                        key={s.name}
                        onClick={() => setSheetPick(i)}
                        title={s.name}
                        className={`max-w-[110px] truncate rounded border px-1.5 py-0.5 text-[10px] ${
                          i === si ? 'border-line bg-bg text-ink' : 'border-transparent text-sub hover:text-ink'
                        }`}
                      >
                        {s.name}
                      </button>
                    ))}
                  </div>
                )}
                <div className="mb-1 flex items-center justify-between gap-2 px-1 text-[10px] text-sub">
                  <span className="truncate">{sh.name}</span>
                  {hit.ri >= 0 && hit.si === si && (
                    <span className="shrink-0 tabular-nums">
                      {t('dtl_sheet_hit_row')} {hit.ri + 1}
                      {hit.ci >= 0 ? ` · ${hit.ci + 1}` : ''}
                    </span>
                  )}
                </div>
                {/* 第 401 项：命中行不一定在开头 —— 只铺命中附近的一段（命中行高亮，自动滚过去），
                    其余行靠点表名/打开原件看；整表 400 行全铺会把详情栏卡住。 */}
                <div ref={sheetGrid} className="max-h-[42vh] overflow-auto">
                  <table className="w-full border-collapse text-[10px] leading-4">
                    <tbody>
                      {shown.map(({ ri, r, head }) => {
                        const isHitRow = ri === focus
                        return (
                          <tr
                            key={`${head ? 'h' : 'r'}${ri}`}
                            ref={isHitRow ? hitRowRef : undefined}
                            className={
                              head
                                ? 'sticky top-0 z-10 bg-bg font-medium'
                                : isHitRow
                                  ? 'bg-card font-medium'
                                  : ''
                            }
                          >
                            {r.map((c, ci) => {
                              const cellHit = isHitRow && ci === hit.ci
                              return (
                                <td
                                  key={ci}
                                  ref={cellHit ? hitCellRef : undefined}
                                  className={`max-w-[120px] truncate border border-line px-1 py-0.5 align-top ${
                                    ci === 0 ? `sticky left-0 ${head ? 'z-20 bg-bg' : 'z-10 bg-card'}` : ''
                                  }`}
                                >
                                  <HiText text={c} q={q} strong />
                                </td>
                              )
                            })}
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            )
          })()}
          {inline.st === 'ok' && inline.slides && inline.slides.length > 0 && (
            <div className="max-h-[46vh] space-y-1 overflow-auto">
              {inline.slides.map((sl) => (
                <div key={sl.n} className="rounded-md border border-line bg-card px-2 py-1.5">
                  <div className="mb-0.5 text-[10px] text-sub">{t('pv_slide_page').replace('{n}', String(sl.n))}</div>
                  <div className="text-[11px] font-medium leading-4">
                    <HiText text={String(sl.title || '')} q={q} strong />
                  </div>
                  {sl.lines.length > 0 && (
                    <ul className="mt-0.5 list-disc pl-4 text-[10px] leading-4 text-ink/80">
                      {sl.lines.slice(0, 6).map((ln, i) => (
                        <li key={i} className="truncate">
                          <HiText text={ln} q={q} />
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              ))}
            </div>
          )}
          {inline.st === 'fail' && !thumbBad && (
            <div className="rounded-md bg-card px-2 py-1.5 text-[10px] leading-4 text-sub">
              {t('pv_fail')}
            </div>
          )}
        </div>
      )}
      {snip ? (
        <div className="mt-3 rounded-md bg-card px-2 py-1.5 text-[11px] leading-5 text-ink/85">
          <div className="mb-1 text-[10px] text-sub">{t('dtl_hit_body')}</div>
          <Marked text={snip} />
        </div>
      ) : peek?.ok ? (
        <div className="mt-3 rounded-md bg-card px-2 py-1.5 text-[11px] leading-5 text-ink/85">
          <div className="mb-1 flex items-center justify-between text-[10px] text-sub">
            <span>{peek.matched ? t('dtl_peek_hit') : t('dtl_peek_head')}</span>
            {/* 第 332 项：正文超过一屏时给页码，箭头/按钮都能翻 */}
            {(peek.pages || 1) > 1 && (
              <span className="tabular-nums">{textPage} / {peek.pages}</span>
            )}
          </div>
          {/* 第 312 项：Word/Excel 自动读正文时只给开头 300 字 ——
              整篇 6000 字糊在 300px 宽的详情里，翻到底反而找不到「打开」按钮。
              第 332 项：能翻页（pages > 1）时给整块（900 字），不再砍成 300 字。 */}
          <Marked
            text={
              peek.matched || (peek.pages || 1) > 1
                ? (peek.text || '')
                : ((peek.text || '').length > 300
                    ? (peek.text || '').slice(0, 300) + '…'
                    : (peek.text || ''))
            }
          />
          {(peek.pages || 1) > 1 && (
            <div className="mt-1.5 flex items-center justify-center gap-2 text-[11px] text-sub">
              <button
                disabled={textPage <= 1}
                onClick={() => { setTextPage((p) => { const n = Math.max(1, p - 1); void loadPeek(n); return n }) }}
                className="rounded border border-line px-2 py-0.5 hover:text-ink disabled:opacity-40"
                aria-label={t('prev')}
              >
                ‹
              </button>
              <button
                disabled={textPage >= (peek.pages || 1)}
                onClick={() => { setTextPage((p) => { const n = Math.min(peek.pages || 1, p + 1); void loadPeek(n); return n }) }}
                className="rounded border border-line px-2 py-0.5 hover:text-ink disabled:opacity-40"
                aria-label={t('next')}
              >
                ›
              </button>
            </div>
          )}
        </div>
      ) : peek && !peek.ok ? (
        <div className="mt-3 rounded-md bg-card px-2 py-1.5 text-[11px] leading-5 text-sub">
          {peek.why === 'not_indexed'
            ? t('dtl_no_body')
            : peek.why === 'no_body'
              ? t('dtl_no_text')
              : t('dtl_peek_fail')}
        </div>
      ) : !canPeek ? null : (
        <button
          onClick={() => { void loadPeek(1) }}
          disabled={peeking}
          className="mt-3 w-full rounded-md border border-line px-2 py-1.5 text-[11px] text-sub hover:text-ink disabled:opacity-60"
        >
          {peeking ? t('dtl_reading') : t('dtl_read_body')}
        </button>
      )}
      <div className="mt-4 flex flex-wrap gap-1.5">
        <button onClick={onOpen} className="rounded-md bg-accent px-2.5 py-1 text-[11px] text-white hover:opacity-90">
          {t('ctx_open')}
        </button>
        {canLayoutView && (
          <button
            onClick={() => setDocOpen(true)}
            className="rounded-md border border-accent px-2.5 py-1 text-[11px] text-accent hover:bg-card"
            title={t('dtl_layout_tip')}
          >
            {t('dtl_layout_btn')}
          </button>
        )}
        <button onClick={onReveal} className="rounded-md border border-line px-2.5 py-1 text-[11px] hover:bg-card">
          {t('dtl_reveal')}
        </button>
        <button onClick={onCopy} className="rounded-md border border-line px-2.5 py-1 text-[11px] hover:bg-card">
          {t('ctx_copy')}
        </button>
      </div>
      <div className="mt-3 text-[10px] leading-4 text-sub">{t('dtl_hint')}</div>
      {docOpen && (
        <DocViewModal
          path={row.p}
          name={name}
          ext={String(row.e || row.p.split('.').pop() || '')}
          onClose={() => setDocOpen(false)}
        />
      )}
      </div>
      </div>
      {/* 第 568/569 项：详情栏栏脚的画。放在**滚动区外面**、钉在栏底：
          内容再长也只在自己的区域里滚，画不会被切半截、也不会压到字。
          高度跟窗口走（clamp 140~260），窄窗不至于把正文挤没。
          第 569 项之前是正文列末尾的 136×96 角标（用户：「设计还是太少了」），
          再之前是 104px 独立条带（用户：「你咋又弄了一行出来」）—— 都不是画。 */}
      {orn && (
        <div
          aria-hidden="true"
          className="pointer-events-none flex h-[clamp(140px,26vh,260px)] shrink-0 items-end justify-center px-3 pb-2 pt-3"
        >
          <div className="h-full w-full">
            <ThemeOrn id={orn} align="center" />
          </div>
        </div>
      )}
    </aside>
  )
}

export function Checkmark() {
  return <IconCheck size={13} />
}

/* ------------------------- 第 380 项：开源组件清单 ------------------------- */

type OssComp = { name: string; version: string; license: string; use: string; url: string }
type OssModel = { name: string; mb: number; sha256: string }

export function LicensesModal({ onClose }: { onClose: () => void }) {
  const [state, setState] = useState<{ loading: boolean; err?: string; comps: OssComp[]; models: OssModel[]; dir: string }>({
    loading: true,
    comps: [],
    models: [],
    dir: '',
  })
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    let alive = true
    fetch('/api/oss/licenses')
      .then((r) => r.json())
      .then((d) => {
        if (!alive) return
        setState({
          loading: false,
          err: d?.ok ? undefined : t('oss_fail'),
          comps: Array.isArray(d?.components) ? d.components : [],
          models: Array.isArray(d?.models) ? d.models : [],
          dir: String(d?.dir || ''),
        })
      })
      .catch(() => alive && setState({ loading: false, err: t('oss_fail'), comps: [], models: [], dir: '' }))
    return () => {
      alive = false
    }
  }, [])

  const copyDir = async () => {
    try {
      await copyText(state.dir)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1600)
    } catch {
      setCopied(false)
    }
  }

  return (
    <Modal title={t('oss_title')} onClose={onClose} width={720}>
      {state.loading && <div className="py-6 text-center text-[12px] text-sub">{t('clip_loading')}</div>}
      {!state.loading && state.err && <div className="py-4 text-[12px] text-sub">{state.err}</div>}
      {!state.loading && !state.err && (
        <>
          <div className="mb-2 text-[11px] leading-5 text-sub">{t('oss_intro')}</div>
          <div className="overflow-hidden rounded-lg border border-line">
            <div className="grid grid-cols-[1.05fr_0.6fr_0.9fr_1.5fr] gap-2 border-b border-line bg-card px-2.5 py-1.5 text-[11px] font-medium text-sub">
              <span>{t('oss_col_comp')}</span>
              <span>{t('oss_col_ver')}</span>
              <span>{t('oss_col_lic')}</span>
              <span>{t('oss_col_use')}</span>
            </div>
            <div className="max-h-[46vh] overflow-auto">
              {state.comps.map((c) => (
                <div
                  key={`${c.name}-${c.version}`}
                  className="grid grid-cols-[1.05fr_0.6fr_0.9fr_1.5fr] gap-2 border-b border-line/60 px-2.5 py-1.5 text-[11px] last:border-b-0"
                >
                  <span className="truncate" title={`${c.name} ${c.url}`}>
                    {c.url ? (
                      <a className="hover:text-accent hover:underline" href={c.url} onClick={(e) => { e.preventDefault(); openUrl(c.url) }}>
                        {c.name}
                      </a>
                    ) : (
                      c.name
                    )}
                  </span>
                  <span className="truncate whitespace-nowrap font-mono text-[10px] text-sub">{c.version}</span>
                  <span className="truncate" title={c.license}>{c.license}</span>
                  <span className="text-sub">{c.use}</span>
                </div>
              ))}
            </div>
          </div>

          {state.models.length > 0 && (
            <div className="mt-3">
              <div className="mb-1 text-[11px] font-medium">{t('oss_models')}</div>
              <div className="text-[10px] leading-4 text-sub">{t('oss_models_hint')}</div>
              <div className="mt-1 space-y-1">
                {state.models.map((m) => (
                  <div key={m.name} className="flex flex-wrap items-center gap-2 font-mono text-[10px] text-sub">
                    <span className="text-ink">{m.name}</span>
                    <span>{m.mb} MB</span>
                    <span>sha256:{m.sha256}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="mt-3 border-t border-line pt-2">
            <div className="text-[11px] text-sub">{t('oss_dir')}</div>
            {state.dir ? (
              <div className="mt-1 flex items-center gap-2">
                <span className="min-w-0 flex-1 break-all rounded-md bg-card px-2 py-1 font-mono text-[10px] text-sub">{state.dir}</span>
                <button onClick={copyDir} className="shrink-0 rounded-md border border-line px-2 py-1 text-[11px] hover:bg-card">
                  {copied ? t('hc_copied') : t('oss_copy')}
                </button>
              </div>
            ) : (
              <div className="mt-1 text-[10px] text-sub">{t('oss_dir_dev')}</div>
            )}
          </div>
        </>
      )}
    </Modal>
  )
}
