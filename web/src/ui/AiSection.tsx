import { useEffect, useMemo, useState } from 'react'
import { createPortal } from 'react-dom'
import { t } from '../lib/i18n'
// 第 481 项：数据来源已从 AI 接入挪到设置侧栏独立页（panels.tsx）。
// 第 448 项：真图标。品牌标来自 LobeHub icons（单体 SVG），用 CSS mask 上品牌色，
// VS Code 官方只给位图，直接当蒙版用也够清晰。
import claudeCodeIcon from '../assets/appicons/claudecode.svg'
import claudeIcon from '../assets/appicons/claude.svg'
import codexIcon from '../assets/appicons/codex.svg'
import doubaoIcon from '../assets/appicons/doubao.svg'
import cursorIcon from '../assets/appicons/cursor.svg'
import vscodeIcon from '../assets/appicons/vscode.png'
import cherryIcon from '../assets/appicons/cherrystudio.svg'
import workbuddyIcon from '../assets/appicons/workbuddy.svg'
import kimiIcon from '../assets/appicons/kimi.svg'
import deepseekIcon from '../assets/appicons/deepseek.svg'
import geminiIcon from '../assets/appicons/gemini.svg'
import lmstudioIcon from '../assets/appicons/lmstudio.svg'
import windsurfIcon from '../assets/appicons/windsurf.svg'
import zaiIcon from '../assets/appicons/zai.svg'

const APP_ICONS: Record<string, string> = {
  claudecode: claudeCodeIcon,
  claude: claudeIcon,
  codex: codexIcon,
  doubao: doubaoIcon,
  cursor: cursorIcon,
  vscode: vscodeIcon,
  cherry: cherryIcon,
  workbuddy: workbuddyIcon,
  kimi: kimiIcon,
  deepseek: deepseekIcon,
  gemini: geminiIcon,
  lmstudio: lmstudioIcon,
  windsurf: windsurfIcon,
  zai: zaiIcon,
}

/** 一个 AI 客户端集成（后端 settings.json 的 ai_integrations 一项）。 */
type AiItem = {
  id: string
  name: string
  created: number
  key_masked: string
  key: string
  approval?: 'auto' | 'ask'
}

type AiPending = {
  id: string
  created: number
  expires: number
  key_id: string
  key_name: string
  tool: string
  query?: string
  client?: string
}

type AiInfo = {
  ok: boolean
  items: AiItem[]
  mcp_url: string
  rest_url: string
  exe?: string
}

type AiCall = {
  ts: number
  key_id: string
  key_name: string
  tool: string
  query?: string
  title?: string
  count?: number
  ms?: number
  ok?: boolean
  client?: string
  decision?: string
  detail?: string
  error?: string
}

type Template =
  | 'doubao'
  | 'deepseek'
  | 'kimi'
  | 'workbuddy'
  | 'claude'
  | 'claude_desktop'
  | 'codex'
  | 'cursor'
  | 'vscode'
  | 'cherry'
  | 'gemini'
  | 'lmstudio'
  | 'windsurf'
  | 'zcode'
  | 'curl'

/** 一个应用卡：name 是品牌名（不翻译），desc 是 i18n 键。 */
type AppDef = {
  id: string
  name: string
  desc: string
  color: string
  badge: string
  kind: Template
  /** 有真图标就用它（APP_ICONS 的 key），没有就退回字母块。 */
  icon?: string
}

/** 第 434 项：照 Gety「AI 集成」的卡片墙重排 —— 一行三个应用卡，点「连接」进详情。 */
const APPS: AppDef[] = [
  { id: 'claude_code', name: 'Claude Code', desc: 'ai_app_claude_code', color: '#D97757', badge: 'C', kind: 'claude', icon: 'claudecode' },
  { id: 'claude_desktop', name: 'Claude Desktop', desc: 'ai_app_claude_desktop', color: '#D97757', badge: 'C', kind: 'claude_desktop', icon: 'claude' },
  { id: 'codex', name: 'Codex', desc: 'ai_app_codex', color: '#0F172A', badge: 'Cx', kind: 'codex', icon: 'codex' },
  { id: 'doubao', name: '豆包', desc: 'ai_app_doubao', color: '#1B62FF', badge: '豆', kind: 'doubao', icon: 'doubao' },
  { id: 'cursor', name: 'Cursor', desc: 'ai_app_cursor', color: '#111827', badge: 'Cu', kind: 'cursor', icon: 'cursor' },
  { id: 'vscode', name: 'VS Code', desc: 'ai_app_vscode', color: '#007ACC', badge: 'V', kind: 'vscode', icon: 'vscode' },
  { id: 'cherry', name: 'Cherry Studio', desc: 'ai_app_cherry', color: '#E45C86', badge: 'Ch', kind: 'cherry', icon: 'cherry' },
  { id: 'workbuddy', name: 'WorkBuddy', desc: 'ai_app_workbuddy', color: '#10B981', badge: 'W', kind: 'workbuddy', icon: 'workbuddy' },
  { id: 'kimi', name: 'Kimi Code', desc: 'ai_app_kimi', color: '#111827', badge: 'K', kind: 'kimi', icon: 'kimi' },
  { id: 'dsh', name: 'DeepSeek Harness', desc: 'ai_app_dsh', color: '#4D6BFE', badge: 'DS', kind: 'deepseek', icon: 'deepseek' },
  { id: 'gemini', name: 'Gemini CLI', desc: 'ai_app_gemini', color: '#4285F4', badge: 'G', kind: 'gemini', icon: 'gemini' },
  { id: 'lmstudio', name: 'LM Studio', desc: 'ai_app_lmstudio', color: '#6366F1', badge: 'LM', kind: 'lmstudio', icon: 'lmstudio' },
  { id: 'windsurf', name: 'Windsurf', desc: 'ai_app_windsurf', color: '#0EA5E9', badge: 'Ws', kind: 'windsurf', icon: 'windsurf' },
  { id: 'zcode', name: 'ZCode', desc: 'ai_app_zcode', color: '#111827', badge: 'Z', kind: 'zcode', icon: 'zai' },
  { id: 'rest', name: 'REST / curl', desc: 'ai_app_rest', color: '#6B7280', badge: '</>', kind: 'curl' },
]

type AppMeta = {
  id: string
  mode: 'connect' | 'view'
  installed: boolean
  connected: boolean
  path: string
  need_folder: boolean
}

/** 后端能直接写配置的类型；其余只能给提示词让用户粘给 AI。 */
const WRITABLE = new Set<Template>([
  'claude',
  'claude_desktop',
  'codex',
  'cursor',
  'vscode',
  'kimi',
  'workbuddy',
  'deepseek',
])

const EMPTY: AiInfo = { ok: false, items: [], mcp_url: 'http://127.0.0.1:8765/mcp', rest_url: 'http://127.0.0.1:8765/api/v1', exe: '' }

/** `?open=doubao` 直接弹某个应用的连接详情：验收截图用。
 *  必须在模块加载时就取 —— 主界面起来后会把地址栏改回 `/`，组件挂载时已经取不到了。 */
const BOOT_OPEN = (() => {
  try {
    return new URLSearchParams(location.search).get('open') || ''
  } catch {
    return ''
  }
})()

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
  const auth = `Bearer ${key}`
  // macOS 的 .app 里没有 Memex.exe；info.exe 正常由后端给绝对路径，
  // 后端异常时也要给一个 Mac 用户能直接粘贴的兜底，不能再抄 Windows 路径。
  const isMacUI = /Mac/i.test(navigator.platform) || /Macintosh/i.test(navigator.userAgent)
  const exe = info.exe || (isMacUI
    ? '/Applications/Memex.app/Contents/MacOS/Memex'
    : `C:\\Users\\${t('ai_cfg_user')}\\AppData\\Local\\Memex\\App\\Memex.exe`)
  if (kind === 'doubao') {
    return `${t('ai_cfg_server_name')}: memex
${t('ai_cfg_transport')}: HTTP
${t('ai_cfg_server_url')}: ${mcp}
${t('ai_cfg_custom_headers')}:
  Authorization: ${auth}`
  }
  if (kind === 'deepseek') {
    return `${t('ai_cfg_dsh_comment')}
- insert:
  - id: mcp-memex
    name: '@deepseek-ai/dsh-mcp-client'
    config:
      serverName: memex
      transport: streamable-http
      url: ${mcp}
      headers:
        Authorization: ${auth}`
  }
  if (kind === 'claude_desktop') {
    return JSON.stringify(
      { mcpServers: { memex: {
        command: exe,
        args: ['--mcp-stdio'],
        env: { MEMEX_URL: mcp, MEMEX_KEY: key },
      } } },
      null,
      2,
    )
  }
  if (kind === 'codex') {
    return `[mcp_servers.memex]
command = ${JSON.stringify(exe)}
args = ["--mcp-stdio"]
env = { MEMEX_URL = ${JSON.stringify(mcp)}, MEMEX_KEY = ${JSON.stringify(key)} }`
  }
  if (kind === 'kimi') {
    return JSON.stringify(
      { mcpServers: { memex: { url: mcp, headers: { Authorization: auth } } } },
      null,
      2,
    )
  }
  if (kind === 'workbuddy') {
    return JSON.stringify(
      { mcpServers: { memex: { type: 'http', url: mcp, headers: { Authorization: auth } } } },
      null,
      2,
    )
  }
  if (kind === 'claude') {
    return `claude mcp add --transport http memex ${mcp} --header "Authorization: ${auth}"`
  }
  if (kind === 'vscode') {
    return JSON.stringify(
      { servers: { memex: { type: 'http', url: mcp, headers: { Authorization: auth } } } },
      null,
      2,
    )
  }
  if (kind === 'gemini') {
    return JSON.stringify(
      { mcpServers: { memex: { httpUrl: mcp, headers: { Authorization: auth } } } },
      null,
      2,
    )
  }
  if (kind === 'lmstudio') {
    return JSON.stringify(
      { mcpServers: { memex: { url: mcp, headers: { Authorization: auth } } } },
      null,
      2,
    )
  }
  if (kind === 'windsurf') {
    return JSON.stringify(
      { mcpServers: { memex: { serverUrl: mcp, headers: { Authorization: auth } } } },
      null,
      2,
    )
  }
  if (kind === 'cherry') {
    return `URL: ${mcp}
Header: Authorization: ${auth}
${t('ai_cfg_type')}: Streamable HTTP`
  }
  if (kind === 'curl') {
    return `curl -X POST "${rest}/search" \\\n  -H "Authorization: ${auth}" \\\n  -H "Content-Type: application/json" \\\n  -d "{\\"query\\":\\"${t('ai_cfg_example_query')}\\",\\"limit\\":5}"`
  }
  return JSON.stringify(
    { mcpServers: { memex: { type: 'http', url: mcp, headers: { Authorization: auth } } } },
    null,
    2,
  )
}

const WRITE_KINDS: Template[] = ['deepseek', 'kimi', 'workbuddy', 'claude', 'cursor', 'vscode', 'claude_desktop', 'codex']

function canWriteConfig(kind: Template) {
  return WRITE_KINDS.includes(kind)
}

function canAiInstall(kind: Template) {
  return WRITE_KINDS.includes(kind)
}

function clientPath(kind: Template) {
  if (kind === 'deepseek') return '~/.dsh/profiles/*/cordis.patch.yml'
  if (kind === 'claude') return '~/.claude.json'
  if (kind === 'claude_desktop') return '%APPDATA%\\Claude\\claude_desktop_config.json'
  if (kind === 'codex') return '~/.codex/config.toml'
  if (kind === 'kimi') return '~/.kimi-code/mcp.json'
  if (kind === 'workbuddy') return '~/.workbuddy/mcp.json'
  if (kind === 'cursor') return '~/.cursor/mcp.json'
  if (kind === 'vscode') return `<${t('ai_cfg_project')}>/.vscode/mcp.json`
  if (kind === 'gemini') return '~/.gemini/settings.json'
  if (kind === 'lmstudio') return '~/.lmstudio/mcp.json'
  if (kind === 'windsurf') return '~/.codeium/windsurf/mcp_config.json'
  return ''
}

function guideKey(kind: Template) {
  if (kind === 'doubao') return 'ai_guide_doubao'
  if (kind === 'deepseek') return 'ai_guide_dsh'
  if (kind === 'claude') return 'ai_guide_claude'
  if (kind === 'vscode') return 'ai_guide_vscode'
  if (kind === 'cherry' || kind === 'gemini' || kind === 'lmstudio' || kind === 'windsurf') return 'ai_guide_ui'
  if (kind === 'curl') return 'ai_guide_curl'
  return 'ai_guide_file'
}

function installText(kind: Template, item: AiItem | undefined, info: AiInfo) {
  const cfg = cfgText(kind, item, info)
  if (kind === 'claude') {
    return `${t('ai_install_cmd')}\n\n${cfg}`
  }
  const target = clientPath(kind)
  return `${t('ai_install_target')}: ${target}\n${t('ai_install_lead')}\n\n${cfg}`
}

/** Gety 那种「把这段提示词发给 AI」的文案：客户端自己去接 MCP。 */
function promptText(app: AppDef, item: AiItem | undefined, info: AiInfo) {
  const key = item?.key || t('ai_need_key')
  let s = t('ai_prompt_tpl')
    .replace('{app}', app.name)
    .replace('{url}', info.mcp_url)
    .replace('{key}', key)
  if (app.kind === 'doubao') {
    s += '\n\n' + t('ai_prompt_doubao').replace('{url}', info.mcp_url).replace('{key}', key)
  }
  if (app.kind === 'curl') {
    s += '\n\n' + t('ai_prompt_curl').replace('{rest}', info.rest_url).replace('{key}', key)
  }
  return s
}

function AppIcon({ app, size = 34 }: { app: AppDef; size?: number }) {
  const icon = app.icon ? APP_ICONS[app.icon] : ''
  if (icon) {
    // SVG 图标只有单色路径，用 CSS 蒙版涂成品牌色，深浅主题都不会变白底黑标；
    // PNG（VS Code）本身是彩色徽标，必须直接 <img>，蒙版会把它压成一块纯色。
    const inner = Math.round(size * 0.62)
    const isPng = !/svg/i.test(icon)
    return (
      <span
        className="flex shrink-0 items-center justify-center rounded-[9px] border border-line/70 bg-white"
        style={{ width: size, height: size }}
        aria-hidden
      >
        {isPng ? (
          <img
            src={icon}
            alt=""
            style={{ width: inner, height: inner, objectFit: 'contain' }}
          />
        ) : (
        <span
          style={{
            width: inner,
            height: inner,
            backgroundColor: app.color,
            WebkitMaskImage: `url("${icon}")`,
            maskImage: `url("${icon}")`,
            WebkitMaskRepeat: 'no-repeat',
            maskRepeat: 'no-repeat',
            WebkitMaskSize: 'contain',
            maskSize: 'contain',
            WebkitMaskPosition: 'center',
            maskPosition: 'center',
          }}
        />
        )}
      </span>
    )
  }
  return (
    <span
      className="flex shrink-0 items-center justify-center rounded-[9px] font-semibold text-white"
      style={{ width: size, height: size, background: app.color, fontSize: size <= 28 ? 10 : 12.5 }}
      aria-hidden
    >
      {app.badge}
    </span>
  )
}

/** 第 445 项：没有固定配置文件的应用，点「查看」弹这段，让用户直接粘给 AI。 */
function PromptDialog({ app, onClose }: { app: AppDef; onClose: () => void }) {
  const [text, setText] = useState('')
  const [copied, setCopied] = useState(false)
  const [err, setErr] = useState('')

  useEffect(() => {
    fetch('/api/ai_prompt?id=' + encodeURIComponent(app.id))
      .then((r) => r.json())
      .then((d) => {
        if (d?.ok) setText(d.prompt || '')
        else setErr(d?.k === 'ai_no_key' ? t('ai_no_key') : String(d?.err || ''))
      })
      .catch((e) => setErr(String(e).slice(0, 120)))
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [app.id, onClose])

  return createPortal(
    <div
      className="fixed inset-x-0 bottom-0 z-50 flex items-center justify-center bg-black/40 p-6"
      style={{ top: 'var(--sb-title, 0px)' }}
      onClick={onClose}
    >
      <div
        className="max-h-[86vh] w-[min(760px,94vw)] overflow-auto rounded-xl border border-line bg-card p-5 shadow-xl"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        data-prompt={app.id}
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <AppIcon app={app} />
            <span className="text-[16px] font-semibold">{app.name}</span>
          </div>
          <button onClick={onClose} className="text-[18px] leading-none text-sub hover:text-ink" aria-label={t('ai_close')}>×</button>
        </div>
        <div className="mt-4 text-[13.5px] font-medium">{t('ai_prompt_title')}</div>
        <div className="mt-1 text-[12.5px] leading-6 text-sub">{t('ai_prompt_hint')}</div>
        {err ? <div className="mt-3 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-[12.5px] text-red-600">{err}</div> : null}
        <div className="mt-3 rounded-lg border border-line bg-bg p-3">
          <div className="whitespace-pre-wrap break-words font-mono text-[12px] leading-6">{text || '…'}</div>
          <button
            onClick={() => { copyText(text); setCopied(true); window.setTimeout(() => setCopied(false), 1500) }}
            disabled={!text}
            className="mt-3 rounded-md border border-accent/50 px-3 py-1.5 text-[12px] text-accent hover:bg-accent/10 disabled:opacity-40"
          >
            {copied ? t('ai_copied') : t('ai_prompt_copy')}
          </button>
        </div>
      </div>
    </div>,
    document.body,
  )
}

/** 连接详情弹窗：上半是「提示词」（照 Gety 的交互），下半折叠「手动配置」。 */
function ConnectDialog({
  app,
  items,
  info,
  keyId,
  onKey,
  onClose,
  onChanged,
}: {
  app: AppDef
  items: AiItem[]
  info: AiInfo
  keyId: string
  onKey: (id: string) => void
  onClose: () => void
  onChanged: () => void
}) {
  const item = items.find((x) => x.id === keyId) || items[0]
  const [copied, setCopied] = useState('')
  const [busy, setBusy] = useState('')
  const [msg, setMsg] = useState('')
  const [msgOk, setMsgOk] = useState(false)
  const [test, setTest] = useState<{ busy: boolean; ok?: boolean; text?: string; tools?: number; ms?: number }>({ busy: false })
  const [selfCheck, setSelfCheck] = useState<{ busy: boolean; ok?: boolean; text?: string; tools?: number; ms?: number }>({ busy: false })

  const doCopy = (what: string, text: string) => {
    copyText(text)
    setCopied(what)
    window.setTimeout(() => setCopied(''), 1500)
  }

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [onClose])

  const writeClient = async () => {
    if (!item || !canWriteConfig(app.kind)) return
    let p = clientPath(app.kind)
    let folder = ''
    if (app.kind === 'vscode') {
      const api = (window as unknown as {
        pywebview?: { api?: { pick_folder?: () => Promise<string> } }
      }).pywebview?.api
      if (!api?.pick_folder) {
        setMsgOk(false)
        setMsg(t('ai_vscode_need'))
        return
      }
      try {
        folder = (await api.pick_folder()) || ''
      } catch {
        folder = ''
      }
      if (!folder) {
        setMsgOk(false)
        setMsg(t('ai_vscode_need'))
        return
      }
      p = `${folder}\\.vscode\\mcp.json`
    }
    if (!window.confirm(t('ai_write_ask').replace('{p}', p))) return
    setBusy('write')
    setMsg('')
    try {
      const r = await fetch('/api/ai_write_client', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
        body: JSON.stringify({ kind: app.kind, id: item.id, folder }),
      })
      const d = await r.json()
      if (d?.ok) {
        setMsgOk(true)
        setMsg(
          t('ai_write_ok').replace('{p}', d.path || p) +
            (d.backup ? ` · ${t('ai_write_backup').replace('{p}', d.backup)}` : '') +
            (d.restart ? t('ai_write_restart') : ''),
        )
        onChanged()
      } else {
        setMsgOk(false)
        setMsg(t('ai_write_fail').replace('{e}', d?.err || `HTTP ${r.status}`))
      }
    } catch (e) {
      setMsgOk(false)
      setMsg(t('ai_write_fail').replace('{e}', String(e).slice(0, 140)))
    } finally {
      setBusy('')
    }
  }

  const testConn = async () => {
    setTest({ busy: true })
    const t0 = performance.now()
    try {
      const headers = {
        'Content-Type': 'application/json',
        Accept: 'application/json, text/event-stream',
        Authorization: `Bearer ${item?.key || ''}`,
      }
      const r = await fetch(info.mcp_url, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          jsonrpc: '2.0', id: 1, method: 'initialize',
          params: { protocolVersion: '2025-06-18', clientInfo: { name: 'memex-settings' } },
        }),
      })
      const d = await r.json()
      if (!d?.result?.serverInfo) {
        setTest({ busy: false, ok: false, text: d?.error?.message || `HTTP ${r.status}` })
        return
      }
      // initialize 只说明握手成功，再把 tools/list 拉一遍，确认客户端真能看到工具。
      const r2 = await fetch(info.mcp_url, {
        method: 'POST',
        headers,
        body: JSON.stringify({ jsonrpc: '2.0', id: 2, method: 'tools/list', params: {} }),
      })
      const d2 = await r2.json()
      const tools = d2?.result?.tools
      if (!Array.isArray(tools)) {
        setTest({ busy: false, ok: false, text: d2?.error?.message || `HTTP ${r2.status}` })
        return
      }
      setTest({ busy: false, ok: true, tools: tools.length, ms: Math.round(performance.now() - t0) })
    } catch (e) {
      setTest({ busy: false, ok: false, text: String(e).slice(0, 120) })
    }
  }

  /** Claude Desktop / Codex 不用登录：验配置文件与 --mcp-stdio 桥。 */
  const selfCheckApp = async (kind: string) => {
    setSelfCheck({ busy: true })
    try {
      const r = await fetch(`/api/ai_selfcheck?id=${kind}`)
      const d = await r.json()
      setSelfCheck({
        busy: false,
        ok: !!d?.ok,
        text: d?.hint || d?.err || '',
        tools: Array.isArray(d?.tools) ? d.tools.length : 0,
        ms: d?.ms || 0,
      })
    } catch (e) {
      setSelfCheck({ busy: false, ok: false, text: String(e).slice(0, 140) })
    }
  }

  const prompt = promptText(app, item, info)
  const cfg = cfgText(app.kind, item, info)

  return createPortal(
    <div
      className="fixed inset-x-0 bottom-0 z-50 flex items-center justify-center bg-black/40 p-4"
      style={{ top: 'var(--sb-title, 0px)' }}
      onClick={onClose}
      role="dialog"
      aria-modal="true"
    >
      <div
        className="flex max-h-[88vh] w-full max-w-[760px] flex-col overflow-hidden rounded-2xl border border-line bg-card shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-3 border-b border-line px-6 py-4">
          <AppIcon app={app} size={32} />
          <div className="min-w-0">
            <div className="truncate text-[16.5px] font-semibold">{app.name}</div>
            <div className="mt-0.5 text-[11.5px] text-sub">127.0.0.1 · MCP / REST</div>
          </div>
          <button
            onClick={onClose}
            aria-label={t('ai_close')}
            className="ml-auto rounded-md px-2 py-1 text-[16px] leading-none text-sub hover:bg-line/30 hover:text-ink"
          >
            ✕
          </button>
        </div>

        <div className="space-y-4 overflow-auto px-6 py-5 text-[13px] leading-6">
          <div className="text-sub">{t(app.desc)}</div>

          {items.length === 0 ? (
            <div className="rounded-xl border border-amber-400/60 bg-amber-50/40 px-4 py-3 text-[12.5px] text-amber-700">
              {t('ai_empty')}
            </div>
          ) : items.length > 1 ? (
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[12px] text-sub">{t('ai_key_use')}</span>
              <select
                value={item?.id || ''}
                onChange={(e) => onKey(e.target.value)}
                className="rounded-md border border-line bg-bg px-2 py-1 text-[12.5px] outline-none focus:border-accent"
              >
                {items.map((it) => (
                  <option key={it.id} value={it.id}>{it.name}</option>
                ))}
              </select>
            </div>
          ) : null}

          <div>
            <div className="mb-2 flex items-center justify-between">
              <span className="text-[13.5px] font-medium">{t('ai_prompt')}</span>
              <button
                onClick={() => doCopy('prompt', prompt)}
                className="rounded-md border border-line px-2 py-1 text-[12px] text-accent hover:border-accent"
              >
                {copied === 'prompt' ? t('ai_copied') : t('ai_prompt_copy')}
              </button>
            </div>
            <pre className="whitespace-pre-wrap break-words rounded-xl border border-line bg-bg/70 px-4 py-3 font-mono text-[12.5px] leading-6 text-ink">
              {prompt}
            </pre>
            <div className="mt-1.5 text-[11.5px] leading-5 text-sub">{t('ai_prompt_note')}</div>
          </div>

          <details className="rounded-xl border border-line bg-bg/40 px-4 py-3">
            <summary className="cursor-pointer select-none text-[13.5px] font-medium">{t('ai_manual')}</summary>
            <div className="mt-3 space-y-2">
              <pre className="max-h-[260px] overflow-auto whitespace-pre-wrap break-words rounded-lg border border-line bg-card px-3 py-2 font-mono text-[12px] leading-5">
                {cfg}
              </pre>
              {clientPath(app.kind) ? (
                <div className="text-[11.5px] leading-5 text-sub">
                  {t('ai_install_target')}: {clientPath(app.kind)}
                </div>
              ) : null}
              <div className="rounded-md border border-line bg-bg/40 px-2.5 py-1.5 text-[11.5px] leading-5 text-sub">
                <span className="font-medium text-ink">{t('ai_guide_title')}：</span>
                {t(guideKey(app.kind))}
              </div>
              <div className="flex flex-wrap items-center gap-2 pt-1">
                <button
                  onClick={() => doCopy('cfg', cfg)}
                  className="rounded-md bg-accent px-3 py-1.5 text-[12.5px] text-white"
                >
                  {copied === 'cfg' ? t('ai_copied') : t('ai_copy')}
                </button>
                {canWriteConfig(app.kind) && (
                  <button
                    onClick={writeClient}
                    disabled={!item || busy === 'write'}
                    className="rounded-md border border-accent/60 px-3 py-1.5 text-[12.5px] text-accent hover:bg-accent/10 disabled:opacity-50"
                  >
                    {busy === 'write' ? t('ai_working') : t('ai_write_btn')}
                  </button>
                )}
                {canAiInstall(app.kind) && (
                  <button
                    onClick={() => doCopy('install', installText(app.kind, item, info))}
                    className="rounded-md border border-line px-3 py-1.5 text-[12.5px] hover:border-accent hover:text-accent"
                  >
                    {copied === 'install' ? t('ai_copied') : t('ai_copy_install')}
                  </button>
                )}
                <button
                  onClick={() => doCopy('verify', t('ai_verify_text'))}
                  className="rounded-md border border-line px-3 py-1.5 text-[12.5px] text-sub hover:border-accent hover:text-accent"
                >
                  {copied === 'verify' ? t('ai_copied') : t('ai_verify_copy')}
                </button>
                <button
                  onClick={testConn}
                  disabled={!item || test.busy}
                  className="rounded-md border border-line px-3 py-1.5 text-[12.5px] hover:border-accent disabled:opacity-50"
                >
                  {test.busy ? t('ai_testing') : t('ai_test')}
                </button>
                {(app.kind === 'claude_desktop' || app.kind === 'codex') && (
                  <button
                    onClick={() => selfCheckApp(app.kind as string)}
                    disabled={selfCheck.busy}
                    className="rounded-md border border-accent/60 px-3 py-1.5 text-[12.5px] text-accent hover:bg-accent/10 disabled:opacity-50"
                  >
                    {selfCheck.busy ? t('ai_testing') : t('ai_selfcheck')}
                  </button>
                )}
              </div>
              {msg ? (
                <div className={`text-[11.5px] leading-5 ${msgOk ? 'text-green-600' : 'text-red-500'}`}>{msg}</div>
              ) : null}
              {test.ok !== undefined ? (
                <div className={`text-[11.5px] leading-5 ${test.ok ? 'text-green-600' : 'text-red-500'}`}>
                  {test.ok ? '✓ ' : '✗ '}
                  {test.ok ? t('ai_test_ok') : t('ai_test_fail')}
                  {test.ok && test.tools !== undefined
                    ? ` · ${t('ai_test_tools').replace('{n}', String(test.tools))}`
                    : ''}
                  {test.ok && test.ms !== undefined ? ` · ${test.ms} ms` : ''}
                  {!test.ok && test.text ? `：${test.text}` : ''}
                </div>
              ) : null}
              {test.ok ? <div className="text-[11px] leading-5 text-sub">{t('ai_test_note')}</div> : null}
              {selfCheck.ok !== undefined ? (
                <div className={`text-[11.5px] leading-5 ${selfCheck.ok ? 'text-green-600' : 'text-red-500'}`}>
                  {selfCheck.ok ? '✓ ' : '✗ '}
                  {selfCheck.ok ? t('ai_selfcheck_ok') : t('ai_selfcheck_fail')}
                  {selfCheck.ok && selfCheck.tools !== undefined
                    ? ` · ${t('ai_test_tools').replace('{n}', String(selfCheck.tools))}`
                    : ''}
                  {selfCheck.ok && selfCheck.ms !== undefined ? ` · ${selfCheck.ms} ms` : ''}
                  {!selfCheck.ok && selfCheck.text ? `：${selfCheck.text}` : ''}
                </div>
              ) : null}
              {selfCheck.ok ? <div className="text-[11px] leading-5 text-sub">{t('ai_selfcheck_note')}</div> : null}
            </div>
          </details>

          <div className="text-[11.5px] leading-5 text-sub">{t('ai_note')}</div>
        </div>
      </div>
    </div>,
    document.body,
  )
}

/** 设置 → AI 接入：把本机索引以 MCP / REST 交给外部 AI 客户端。 */
export function AiSection() {
  const [info, setInfo] = useState<AiInfo>(EMPTY)
  const [busy, setBusy] = useState('')
  const [name, setName] = useState('')
  const [selected, setSelected] = useState('')
  const [open, setOpen] = useState(BOOT_OPEN)
  const [tut, setTut] = useState(false)
  const [copied, setCopied] = useState('')
  const [calls, setCalls] = useState<AiCall[]>([])
  const [pending, setPending] = useState<AiPending[]>([])
  // 第 445 项：卡片墙的「装没装 / 连没连」与一键连接
  const [apps, setApps] = useState<Record<string, AppMeta>>({})
  const [promptApp, setPromptApp] = useState('')
  const [toast, setToast] = useState<{ id: string; ok: boolean; text: string } | null>(null)
  // 第 447 项：局域网访问（只开 MCP / REST，界面接口不给外面）
  const [lan, setLan] = useState<{ on: boolean; urls: string[]; port: number } | null>(null)
  const [lanMsg, setLanMsg] = useState('')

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

  const loadCalls = () => {
    fetch('/api/ai_calls')
      .then((r) => r.json())
      .then((d) => {
        if (d?.ok && Array.isArray(d.calls)) setCalls(d.calls)
      })
      .catch(() => {})
  }

  const loadPending = () => {
    fetch('/api/ai_pending')
      .then((r) => r.json())
      .then((d) => {
        if (d?.ok && Array.isArray(d.items)) setPending(d.items)
      })
      .catch(() => {})
  }

  const loadLan = () => {
    fetch('/api/lan')
      .then((r) => r.json())
      .then((d) => {
        if (d?.ok) setLan({ on: !!d.on, urls: Array.isArray(d.urls) ? d.urls : [], port: d.port || 0 })
      })
      .catch(() => {})
  }

  const toggleLan = async () => {
    const want = !lan?.on
    setLanMsg('')
    try {
      const r = await fetch('/api/lan', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
        body: JSON.stringify({ on: want }),
      })
      const d = await r.json()
      if (!d?.ok) {
        setLanMsg(t('ai_conn_fail').replace('{e}', String(d?.err || `HTTP ${r.status}`)))
        return
      }
      setLan({ on: !!d.on, urls: Array.isArray(d.urls) ? d.urls : [], port: d.port || 0 })
      setLanMsg(d.restart ? t('ai_lan_restart') : '')
    } catch (e) {
      setLanMsg(t('ai_conn_fail').replace('{e}', String(e).slice(0, 120)))
    }
  }

  const loadApps = () => {
    fetch('/api/ai_apps')
      .then((r) => r.json())
      .then((d) => {
        if (!d?.ok || !Array.isArray(d.apps)) return
        const m: Record<string, AppMeta> = {}
        for (const a of d.apps) m[a.id] = a
        setApps(m)
      })
      .catch(() => {})
  }

  /** 点「连接」：能写就直接写，写完告诉用户写哪儿、要不要重启；写不了就退回详情弹窗。 */
  const quickConnect = async (app: AppDef) => {
    const meta = apps[app.id]
    if (app.kind === 'vscode' || meta?.need_folder) {
      setOpen(app.id)
      return
    }
    setBusy('conn:' + app.id)
    try {
      const r = await fetch('/api/ai_connect', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
        body: JSON.stringify({ id: app.id }),
      })
      const d = await r.json()
      if (d?.ok) {
        const extra = d.installed ? '' : ' · ' + t('ai_not_installed')
        setToast({ id: app.id, ok: true, text: t('ai_conn_ok').replace('{p}', d.path || '') + extra })
        loadApps()
      } else {
        setToast({
          id: app.id,
          ok: false,
          text:
            d?.k === 'ai_no_key'
              ? t('ai_no_key')
              : d?.k === 'ai_app_missing'
                ? t('ai_app_missing').replace('{n}', String(d?.name || app.name))
                : t('ai_conn_fail').replace('{e}', d?.err || `HTTP ${r.status}`),
        })
      }
    } catch (e) {
      setToast({ id: app.id, ok: false, text: t('ai_conn_fail').replace('{e}', String(e).slice(0, 120)) })
    } finally {
      setBusy('')
    }
  }

  useEffect(() => {
    load()
    loadApps()
    loadCalls()
    loadPending()
    loadLan()
    const timer = window.setInterval(loadCalls, 8000)
    const timer2 = window.setInterval(loadPending, 4000)
    return () => {
      window.clearInterval(timer)
      window.clearInterval(timer2)
    }
  }, [])

  const current = useMemo(() => info.items.find((x) => x.id === selected) || info.items[0], [info.items, selected])

  const create = async () => {
    setBusy('create')
    try {
      const r = await fetch('/api/ai_integrations', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
        body: JSON.stringify({ op: 'create', name: name.trim() || t('nav_ai') }),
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

  const clearCalls = async () => {
    if (!window.confirm(t('ai_calls_clear') + '?')) return
    setBusy('calls')
    try {
      const r = await fetch('/api/ai_calls', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
        body: JSON.stringify({ op: 'clear' }),
      })
      const d = await r.json()
      if (d?.ok) setCalls([])
    } finally {
      setBusy('')
    }
  }

  const setPolicy = async (id: string, approval: 'auto' | 'ask') => {
    setBusy('policy:' + id)
    try {
      const r = await fetch('/api/ai_integrations', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
        body: JSON.stringify({ op: 'policy', id, approval }),
      })
      const d = await r.json()
      if (d?.ok) {
        setInfo((prev) => ({ ...prev, items: d.items }))
        loadPending()
      }
    } finally {
      setBusy('')
    }
  }

  const decide = async (id: string, allow: boolean) => {
    setBusy('pend:' + id)
    try {
      const r = await fetch('/api/ai_pending', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
        body: JSON.stringify({ op: 'decide', id, allow }),
      })
      const d = await r.json()
      if (d?.ok) {
        setPending((prev) => prev.filter((x) => x.id !== id))
        loadCalls()
      }
    } finally {
      setBusy('')
    }
  }

  const openApp = APPS.find((a) => a.id === open)

  return (
    <div className="mx-auto max-w-[1180px] space-y-6 text-[14px]">
      <div>
        <div className="text-[22px] font-semibold leading-8">{t('ai_title')}</div>
        <div className="mt-1 max-w-[760px] text-[13px] leading-6 text-sub">{t('ai_desc')}</div>
        <button
          onClick={() => setTut((v) => !v)}
          className="mt-3 inline-flex items-center gap-1.5 rounded-full border border-accent/50 bg-accent/5 px-3.5 py-1.5 text-[12.5px] text-accent hover:bg-accent/10"
        >
          <span aria-hidden>▤</span>
          {tut ? t('ai_tut_hide') : t('ai_doc_btn')}
        </button>
      </div>

      {tut && (
        <div className="rounded-xl border border-line bg-card p-5 text-[12.5px] leading-6">
          <div className="font-medium">{t('ai_tut_title')}</div>
          <div className="mt-1 text-sub">{t('ai_tut_lead')}</div>
          <div className="mt-3 grid gap-2 md:grid-cols-3">
            <div className="rounded-lg bg-bg/60 p-3">
              <div className="font-medium">{t('ai_tut_s1')}</div>
              <div className="mt-1 text-sub">{t('ai_tut_s1b')}</div>
            </div>
            <div className="rounded-lg bg-bg/60 p-3">
              <div className="font-medium">{t('ai_tut_s2')}</div>
              <div className="mt-1 text-sub">{t('ai_tut_s2b')}</div>
            </div>
            <div className="rounded-lg bg-bg/60 p-3">
              <div className="font-medium">{t('ai_tut_s3')}</div>
              <div className="mt-1 text-sub">{t('ai_tut_s3b')}</div>
            </div>
          </div>
          <div className="mt-3 rounded-lg border border-line bg-bg px-3 py-2">
            <div className="font-medium">{t('ai_tut_use')}</div>
            <div className="mt-1 text-sub">{t('ai_tut_useb')}</div>
            <div className="mt-2 font-mono text-[12px]">{t('ai_tut_example')}</div>
          </div>
          <div className="mt-2 text-[12px] leading-5 text-sub">{t('ai_tut_tip')}</div>
          <div className="mt-3 rounded-lg border border-line bg-bg px-3 py-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="font-medium">{t('ai_rule_title')}</div>
              <button
                onClick={() => doCopy('rule', t('ai_rule_text'))}
                className="rounded-md border border-line px-2 py-1 text-[11px] text-accent hover:border-accent"
              >
                {copied === 'rule' ? t('ai_copied') : t('ai_rule_copy')}
              </button>
            </div>
            <div className="mt-1 text-[12px] leading-5 text-sub">{t('ai_rule_desc')}</div>
            <div className="mt-2 rounded bg-card px-2 py-1 font-mono text-[11px] leading-5 text-sub">
              {t('ai_rule_text')}
            </div>
          </div>
        </div>
      )}

      <div className="space-y-3">
        <div className="text-[15px] font-semibold">{t('ai_apps')}</div>
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {APPS.map((app) => (
            <div
              key={app.id}
              data-app={app.id}
              onClick={() => setOpen(app.id)}
              className="group flex min-h-[132px] cursor-pointer flex-col rounded-[10px] border border-line bg-card p-4 transition-colors hover:border-accent/50"
            >
              <div className="flex items-center gap-2.5">
                <AppIcon app={app} />
                <span className="truncate text-[14.5px] font-medium">{app.name}</span>
              </div>
              <div className="mt-2 flex-1 text-[12.5px] leading-5 text-sub">{t(app.desc)}</div>
              {(() => {
                const meta = apps[app.id]
                const view = meta ? meta.mode === 'view' : !WRITABLE.has(app.kind)
                return (
                  <div className="mt-2 flex items-center justify-between gap-2">
                    <span className="flex items-center gap-1.5 text-[11.5px]">
                      {meta?.connected ? (
                        <>
                          <span className="inline-block h-1.5 w-1.5 rounded-full bg-emerald-500" />
                          <span className="text-emerald-600">{t('ai_connected')}</span>
                        </>
                      ) : meta && !meta.installed ? (
                        <span className="text-sub/80">{t('ai_not_installed')}</span>
                      ) : null}
                    </span>
                    <button
                      onClick={(e) => {
                        e.stopPropagation()
                        if (view) setPromptApp(app.id)
                        else void quickConnect(app)
                      }}
                      disabled={busy === 'conn:' + app.id}
                      className="whitespace-nowrap text-[12.5px] text-accent hover:underline disabled:opacity-50"
                    >
                      {view ? '+ ' + t('ai_view') : meta?.connected ? '↻ ' + t('ai_connect') : '+ ' + t('ai_connect')}
                    </button>
                  </div>
                )
              })()}
              {toast?.id === app.id ? (
                <div className={`mt-1.5 rounded-md px-2 py-1 text-[11.5px] leading-5 ${toast.ok ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-600'}`}>
                  {toast.text}
                </div>
              ) : null}
            </div>
          ))}
        </div>
      </div>

      <div className="rounded-xl border border-line bg-card p-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="font-medium">{t('ai_lan_title')}</div>
            <div className="mt-1 max-w-[640px] text-[12px] leading-5 text-sub">{t('ai_lan_note')}</div>
            {lan?.on && lan.urls.length > 0 ? (
              <div className="mt-1 font-mono text-[11.5px] text-sub">{lan.urls[0]}</div>
            ) : null}
            {lanMsg ? <div className="mt-1 text-[11.5px] text-amber-600">{lanMsg}</div> : null}
          </div>
          <button
            onClick={() => void toggleLan()}
            className={`shrink-0 rounded-md border px-3 py-1.5 text-[12.5px] ${
              lan?.on ? 'border-emerald-500 text-emerald-600' : 'border-line text-sub hover:border-accent hover:text-accent'
            }`}
          >
            {lan?.on ? t('ai_lan_on') : t('ai_lan_off')}
          </button>
        </div>
      </div>

      <div className="rounded-xl border border-line bg-card p-4">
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
                <button
                  onClick={(e) => {
                    e.stopPropagation()
                    setPolicy(it.id, it.approval === 'ask' ? 'auto' : 'ask')
                  }}
                  disabled={busy === 'policy:' + it.id}
                  title={t('ai_policy_note')}
                  className={`rounded border px-2 py-1 text-[11px] ${
                    it.approval === 'ask'
                      ? 'border-amber-400 text-amber-600'
                      : 'border-line text-sub hover:border-accent hover:text-accent'
                  }`}
                >
                  {it.approval === 'ask' ? t('ai_policy_ask') : t('ai_policy_auto')}
                </button>
                <div className="ml-auto flex gap-2">
                  <button
                    onClick={(e) => { e.stopPropagation(); doCopy('k' + it.id, it.key) }}
                    className="rounded border border-line px-2 py-1 text-[12px] hover:border-accent hover:text-accent"
                  >
                    {copied === 'k' + it.id ? t('ai_copied') : t('ai_copy_key')}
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
        <div className="mt-1 text-[11px] leading-5 text-sub">{t('ai_policy_note')}</div>
        <div className="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-[11.5px] text-sub">
          <span>MCP：<code className="text-[11.5px]">{info.mcp_url}</code></span>
          <span>REST：<code className="text-[11.5px]">{info.rest_url}</code></span>
        </div>
      </div>

      {pending.length > 0 && (
        <div className="rounded-xl border border-amber-400/60 bg-amber-50/40 p-4">
          <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
            <span className="font-medium text-amber-700">{t('ai_approve_title')}</span>
            <span className="text-[11px] text-sub">{t('ai_approve_note')}</span>
          </div>
          <div className="space-y-2">
            {pending.map((p) => (
              <div
                key={p.id}
                className="flex flex-wrap items-center gap-2 rounded-md border border-amber-400/50 bg-card px-3 py-2 text-[12px]"
              >
                <span className="font-medium">{p.key_name || '—'}</span>
                <code className="rounded bg-bg px-1.5 py-0.5 text-[11px]">{p.tool}</code>
                {p.client ? <span className="max-w-[160px] truncate text-sub" title={p.client}>{p.client}</span> : null}
                {p.query ? <span className="max-w-[240px] truncate text-sub" title={p.query}>“{p.query}”</span> : null}
                <span className="text-[11px] text-sub">
                  {Math.max(0, p.expires - Math.floor(Date.now() / 1000))}s
                </span>
                <div className="ml-auto flex gap-2">
                  <button
                    onClick={() => decide(p.id, true)}
                    disabled={busy === 'pend:' + p.id}
                    className="rounded-md bg-accent px-2.5 py-1 text-[12px] text-white disabled:opacity-50"
                  >
                    {t('ai_approve_allow')}
                  </button>
                  <button
                    onClick={() => decide(p.id, false)}
                    disabled={busy === 'pend:' + p.id}
                    className="rounded-md border border-line px-2.5 py-1 text-[12px] text-sub hover:border-red-400 hover:text-red-500 disabled:opacity-50"
                  >
                    {t('ai_approve_deny')}
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="rounded-xl border border-line bg-card p-4">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <span className="font-medium">{t('ai_calls_title')}</span>
          <div className="flex gap-2">
            <button
              onClick={loadCalls}
              className="rounded border border-line px-2 py-1 text-[12px] text-sub hover:border-accent hover:text-accent"
            >
              {t('ai_calls_refresh')}
            </button>
            <button
              onClick={clearCalls}
              disabled={busy === 'calls' || calls.length === 0}
              className="rounded border border-line px-2 py-1 text-[12px] text-sub hover:border-red-400 hover:text-red-500 disabled:opacity-50"
            >
              {t('ai_calls_clear')}
            </button>
          </div>
        </div>
        {calls.length === 0 ? (
          <div className="py-3 text-[13px] leading-5 text-sub">{t('ai_calls_empty')}</div>
        ) : (
          <div className="max-h-[260px] overflow-auto rounded-md border border-line bg-bg/50">
            {[...calls].reverse().slice(0, 20).map((c, i) => (
              <div
                key={`${c.ts}-${i}`}
                className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-line/60 px-3 py-1.5 text-[12px] last:border-b-0"
              >
                <span className="w-[58px] shrink-0 text-[11px] text-sub">
                  {new Date(c.ts * 1000).toLocaleTimeString()}
                </span>
                <span className="max-w-[110px] truncate font-medium" title={c.key_name}>
                  {c.key_name || '—'}
                </span>
                <code className="rounded bg-card px-1.5 py-0.5 text-[11px]">{c.tool}</code>
                <span className={c.ok === false ? 'text-red-500' : 'text-green-600'}>
                  {c.ok === false ? '✗' : '✓'}
                </span>
                <span className="text-[11px] text-sub">
                  {t('ai_calls_meta')
                    .replace('{n}', String(c.count ?? 0))
                    .replace('{ms}', String(c.ms ?? 0))}
                </span>
                {c.client ? (
                  <span className="max-w-[180px] truncate text-[11px] text-sub" title={c.client}>
                    {c.client}
                  </span>
                ) : null}
                {c.query || c.title ? (
                  <span className="w-full truncate text-[11px] text-sub" title={c.query || c.title}>
                    {c.query ? `“${c.query}”` : c.title}
                  </span>
                ) : null}
                {c.detail ? (
                  <span className="w-full truncate text-[11px] text-sub/80" title={c.detail}>
                    {t('ai_audit_send').replace('{v}', c.detail)}
                  </span>
                ) : null}
                {c.decision === 'deny' || c.decision === 'timeout' ? (
                  <span className="text-[11px] text-amber-600">
                    {c.decision === 'deny' ? t('ai_audit_deny') : t('ai_audit_timeout')}
                  </span>
                ) : null}
                {c.error ? <span className="w-full text-[11px] text-red-500">{c.error}</span> : null}
              </div>
            ))}
          </div>
        )}
      </div>

      {promptApp && APPS.find((a) => a.id === promptApp) && (
        <PromptDialog app={APPS.find((a) => a.id === promptApp)!} onClose={() => setPromptApp('')} />
      )}

      {openApp && (
        <ConnectDialog
          app={openApp}
          items={info.items}
          info={info}
          keyId={current?.id || ''}
          onKey={setSelected}
          onClose={() => setOpen('')}
          onChanged={load}
        />
      )}
    </div>
  )
}
