/** 后端接口的薄封装：只在浏览器里跑（开发时 Vite 代理到 8765）。 */

export type Stats = { files: number; docs: number }
/** 官方地址由后端下发（写在 brain.py 里、跟着 exe 编译），前端只负责显示 */
export type Ping = {
  ver: string
  /** darwin / win32 / linux；macOS 版据此隐藏 Windows 专属入口 */
  platform?: string
  dir?: string
  fallback?: boolean
  repo?: string
  releases?: string
  issues?: string
  /** 国内备用下载页（本机 update_sources.json 配置，空则不显示） */
  manual_page?: string
}

/** 设置抽屉「索引范围」用：后端 scope_report() 的输出 */
export type ScopeInfo = {
  include_dirs: string[]
  exclude_dirs: string[]
  /** 第 537 项：正文范围模式。auto=默认全盘（只维护排除清单），list=老的白名单 */
  body_scope?: 'auto' | 'list'
  /** auto 时的扫描根个数（盘数），用来显示「全部 8 个盘」 */
  body_roots?: number
  drives: [string, number][]
  /** 第 540 项：盘符 -> 卷标（没起名字的盘为空串，界面回退显示盘符） */
  labels?: Record<string, string>
  top: [string, number][]
  files: number
  docs: number
  names_state?: string
  rules: {
    ext: number
    skip: number
    size_limit: number
    // 第 243 项：短音频阈值（秒）、音乐平台目录数、已知软件目录数
    audio_min_seconds: number
    music_apps: number
    software_dirs: number
  }
}
export type ConfigInfo = {
  exists: boolean
  include_dirs: string[]
  exclude_dirs: string[]
  app_dir?: string
  docs: number
  scope?: ScopeInfo
  broken?: boolean
}

export type TimelineItem = { p: string; n?: string; m?: number; s?: number; e?: string; t?: string }
export type TimelineGroup = { d: string; label: string; n: number; more?: boolean; items: TimelineItem[] }

export type Settings = {
  hotkey?: boolean
  /** 第 456 项：截图动作快捷键 {'snip'|'snip_ocr'|'snip_tr': 'chord:...'}；空串=不设置 */
  hotkey_actions?: Record<string, string>
  /** 旧的深浅色开关，已被 palette 取代；留着只为兼容老配置文件 */
  theme?: string
  /** 主题配色 id（第 191 项）：真值以 localStorage.sb_palette 为准 */
  palette?: string
  lang?: string
  /** 第 511 项：用户是否在设置里主动选过语言（还原备份时按它决定要不要认 sb_lang） */
  lang_user?: boolean
  compat?: boolean
  /** 第 462 项 P2：true = 隐藏托盘图标 */
  tray_hidden?: boolean
  /** 自绘标题栏（第 180 项）：窗口样式开机时改，要重启才生效 */
  titlebar?: boolean
  /** 文件对话框一出现就自动弹快搜窗（第 197 项） */
  auto_popup?: boolean
  /** 在资源管理器文件夹里直接打字就搜当前目录（第 197 项） */
  type_search?: boolean
  /** 第 245 项：弹窗样式定稿只剩方案1，qs_style 不再是可写设置项（后端统一归一 rich）。 */
  /** 第 233 项：快搜窗是否连文档正文一起搜（默认开；关掉只搜文件名/文件夹） */
  body_search?: boolean
  /** 第 203 项：网络搜索引擎。url 必须含 {query} 占位符 */
  web_search?: { key: string; title: string; url: string; enabled?: boolean }[]
  /** 第 270 项：出厂默认引擎（只由后端下发、不落盘），供「恢复默认引擎」补回被删掉的条目 */
  web_search_defaults?: { key: string; title: string; url: string; enabled?: boolean }[]
  /** 聚合翻译默认目标语言（auto, zh-CN, en, ja, ko, fr, de, es, ru, pt, it, ar, th, vi） */
  trans_target_lang?: string
  /** 快搜栏输入时是否实时翻译 */
  trans_live?: boolean
  /** 第 268 项：聚合翻译要打哪几个引擎（id 见 translator.ENGINES）；空/缺省=全开 */
  trans_engines?: string[]
  /** 第 274 项：哪几家自带密钥已经配好（只下发布尔，密钥本身永不下发） */
  trans_byok_ready?: Record<string, boolean>
  /** 第 472 项 P3：网络代理模式 system / none / custom / pac / wpad / socks */
  proxy_mode?: string
  /** 自定义 HTTP/SOCKS 代理地址：host、host:port 或 socks5://user:pass@host:port */
  proxy_host?: string
  proxy_port?: number
  /** PAC 脚本地址（proxy_mode=pac 时生效；wpad 自动发现不用填） */
  proxy_pac_url?: string
  /** 后端只读快照：现在实际用的代理（'' = 直连）与检测到的系统代理 */
  proxy_now?: { mode?: string; url?: string; system?: string }
  /** 第 275 项：快搜窗空状态「最近打开」紧凑显示（默认关 = 原来的两排大行） */
  qs_home_compact?: boolean
  /** 第 275 项：空状态列几条（默认 4，1..10） */
  qs_home_count?: number
  /** 第 275 项：最近记录整块显不显示（默认显示） */
  qs_home_show?: boolean
  /** 第 307 项：在资源管理器里点文件夹，开着的打开/保存对话框跟过去（默认开） */
  blank_jump?: boolean
  /** 第 273 项：后端算好的「自动」文案（随界面语言变化） */
  trans_auto_label?: string
  /** 快搜窗唤出方式：'double_ctrl' | 'double_alt' | 'alt_space' | 'ctrl_space' | 'chord:Ctrl+Alt+M' */
  hotkey_mode?: string
  /** 第 458 项：详细搜索唤出方式；缺省 = 双击 Alt */
  detail_hotkey_mode?: string
  /** 第 327 项：左栏三块能不能关掉（默认都开）——类型分类 / 文件夹分组 / 时间筛选 */
  sb_types?: boolean
  sb_folders?: boolean
  sb_time?: boolean
  /** 第 338 项：左栏类型后面那列条数（默认关）；也是老配置缺键时按 false 处理 */
  sb_counts?: boolean
  /** 第 565 项：左栏「大小」筛选（默认关，设置 → 左栏 打开） */
  sb_size?: boolean
  /** 第 565 项返工：这组字怎么排 —— 'range' 只写区间 / 'word' 只写短词 /
   *  'both' 短词 + 右侧灰色区间（默认）。缺键当 'both' */
  sb_size_style?: 'range' | 'word' | 'both'
  /** 第 386 项：详情栏默认展开（默认关 = 原来那条窄栏）；缺键同样按 false 处理 */
  dtl_expand?: boolean
  /** 第 387 项：结果列表行高（px），设置里可选 6 / 14 / 22；缺键按 14 */
  row_h?: number
  /** 界面字号：整体缩放百分比（100 = 原样，可选 100/110/120/130）；缺键按 100 */
  ui_zoom?: number
  /** 桌面常驻悬浮球/悬浮窗开关 */
  floating_ball?: boolean
  floating_ball_x?: number
  floating_ball_y?: number
}

type Bridge = {
  open_path?: (p: string) => Promise<boolean>
  reveal?: (p: string) => Promise<boolean>
  /** 顶栏/标题栏「快搜」按钮：收起详情窗（快搜窗由 open_mini 唤起） */
  hide_main?: () => Promise<boolean>
  open_mini?: () => Promise<boolean>
  /** 原生目录选择框。浏览器里拿不到绝对路径，整本 OCR 入队必须走这个桥 */
  pick_folder?: () => Promise<string>
  /** 自绘标题栏（第 180 项）：拖动交给系统（含 Aero Snap） */
  titlebar_drag?: () => Promise<boolean>
  /** 自绘标题栏三键：min / max / close */
  titlebar_cmd?: (cmd: 'min' | 'max' | 'close') => Promise<boolean>
  /** 当前是否最大化，用来决定画 □ 还是 ❐ */
  titlebar_state?: () => Promise<{ max: boolean }>
  /** 原生文件选择框（壁纸用；也能给别的「选一个文件」场景用） */
  pick_file?: () => Promise<string>
}

function bridge(): Bridge | undefined {
  return (window as unknown as { pywebview?: { api?: Bridge } }).pywebview?.api
}

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
  })
  if (!r.ok) throw new Error(`${path} ${r.status}`)
  return (await r.json()) as T
}

/** 第 452 项：使用场景 → 证据包 + 提示词（不调模型，纯本地检索）。 */
export type SceneBrief = {
  ok: boolean
  scene: string
  scene_name: string
  topic: string
  queries: string[]
  files: {
    i: number
    path: string
    title: string
    folder: string
    ext: string
    mtime: string
    snippet: string
    group: string
    hits: number
  }[]
  groups: { name: string; count: number }[]
  brief: string
  prompt: string
  stats: { queries: number; files: number }
}

export const sceneBrief = (topic: string, scene: 'ppt' | 'email', limit = 12) =>
  api<SceneBrief>('/api/scene/brief', {
    method: 'POST',
    headers: { 'Sec-Fetch-Site': 'same-origin' },
    body: JSON.stringify({ topic, scene, limit }),
  })

export const getStats = () => api<Stats>('/api/stats')

/** 第 366 项：整理索引库（老库迁移 + FTS 合并 + VACUUM）的进度 */
export type CompactState = {
  state: 'idle' | 'busy' | 'done' | 'err' | string
  phase?: string
  done?: number
  total?: number
  k?: string
  a?: Record<string, string | number>
  msg?: string
  err?: string
  before?: number
  after?: number
  secs?: number
  auto?: boolean
  db_mb?: number
}
export const getCompact = () => api<CompactState>('/api/compact')
export const startCompact = () =>
  api<{ ok?: boolean; k?: string; err?: string }>('/api/compact', { method: 'POST', body: '{}' })

/** 第 308 项：索引健康快照（判断「索引是空的」和失联文件夹） */
export type IndexHealth = {
  ok?: boolean
  files: number
  docs: number
  scope: number
  includes?: string[]
  paused: number
  names?: string
  zero?: boolean
  no_text?: boolean
}
export const getIndexHealth = () => api<IndexHealth>('/api/index/health')
/** 一键重扫：复用现有的增量更新（无 targets 时按 scope.json 里已存范围跑） */
export const startIndexUpdate = () =>
  api<{ ok: boolean }>('/api/update', {
    method: 'POST',
    headers: { 'Sec-Fetch-Site': 'same-origin' },
    body: '{}',
  })

/** 第 493 项：Listary 命令的统一入口（终端 / 新建 / 系统动作）。 */
export type RunCmdResult = { ok?: boolean; err?: string; dir?: string; path?: string }

/** 不能用 api()：后端对失败也回 400 + JSON，api() 会直接抛掉具体 err。 */
export async function runCmd(kind: string, dir = '', name = ''): Promise<RunCmdResult> {
  try {
    const r = await fetch('/api/run_cmd', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
      body: JSON.stringify({ kind, dir, name }),
    })
    return (await r.json()) as RunCmdResult
  } catch (e) {
    return { ok: false, err: String(e).slice(0, 120) }
  }
}

export const getConfig = () => api<ConfigInfo>('/api/config')
export const getPing = () => api<Ping>('/api/ping')

/**
 * Pro：把当前结果导出成 Excel（第 140 项）。
 * 后端自己写文件到「文档/Memex 导出」并定位，前端只负责提示 ——
 * 和「右键打包」同一套做法，免得在 WebView2 里跟 blob 下载打交道。
 * 未授权时返回 `{ ok:false, pro:true }`，不是异常。
 */
export type ExportResult = {
  ok?: boolean
  pro?: boolean
  path?: string
  n?: number
  err?: string
  k?: string
}

export const exportResults = (rows: unknown[], q: string) =>
  api<ExportResult>('/api/export', { method: 'POST', body: JSON.stringify({ rows, q }) })

/* --------- 批量 OCR 队列（第 143 项实现，第 148 项起免费） --------- */
/** 免费索引只识别扫描件前几页；这个队列逐页跑完整本，写回同一个正文索引。 */
export type OcrBatchItem = {
  p: string
  st: 'pending' | 'running' | 'done' | 'failed' | 'skipped'
  chars: number
  pages: number
  err: string
}
export type OcrBatchStatus = {
  ok?: boolean
  pro?: boolean
  run?: 'idle' | 'running' | 'paused' | 'done'
  total?: number
  done?: number
  failed?: number
  skipped?: number
  pending?: number
  pct?: number
  current?: string
  current_path?: string
  page_done?: number
  page_total?: number
  note?: string
  items?: OcrBatchItem[]
  added?: number
  retried?: number
}
export type OcrOp = 'add' | 'pause' | 'resume' | 'cancel' | 'retry' | 'clear'

/** 面板每 1 秒轮询；关掉面板后 5 秒一次，只为让工具栏那个小圆点还准 */
export const getOcrBatch = () => api<OcrBatchStatus>('/api/ocr_batch')

export const ocrBatchOp = (op: OcrOp, extra?: { paths?: string[]; dirs?: string[] }) =>
  api<OcrBatchStatus>('/api/ocr_batch', {
    method: 'POST',
    headers: { 'Sec-Fetch-Site': 'same-origin' },
    body: JSON.stringify({ op, ...(extra || {}) }),
  })

/** 第 308 项：Windows 区域格式（短日期 / 短时间样式 + locale 名） */
export type LocaleInfo = { locale: string; date: string; time: string }
export const getLocaleInfo = () => api<LocaleInfo>('/api/locale')

/** 选文件夹拿完整路径；浏览器里没有原生桥时返回空串 */
export async function pickFolder(): Promise<string> {
  try {
    return (await bridge()?.pick_folder?.()) || ''
  } catch {
    return ''
  }
}

/** 选一个文件拿完整路径（壁纸用）。取消或浏览器模式返回空串 */
export async function pickFile(): Promise<string> {
  try {
    return (await bridge()?.pick_file?.()) || ''
  } catch {
    return ''
  }
}

/* --------- 全局壁纸（第 191 项） ---------
 * 图片只从本机读、只留在本机：后端只肯返回 `settings.json` 里记的那一张，
 * 前端拿不到「随便读一个路径」的能力。 */
export type WallState = {
  on: boolean
  name?: string
  opacity: number
  blur: number
  /** 第 362 项：画面焦点（百分比，50/50 = 居中）与放大（100~200） */
  pos_x: number
  pos_y: number
  zoom: number
  /** 生效范围：详情搜索 / 设置页 / 快搜窗，各自开关 */
  scope_main: boolean
  scope_settings: boolean
  scope_mini: boolean
  /** 文件修改时间：换图 / 重选同一张时用它让浏览器重新取图（缓存键） */
  v?: number
  err?: string
}

export const getWall = () => api<WallState>('/api/wall')

const wallPost = (body: unknown) =>
  api<WallState>('/api/wall', {
    method: 'POST',
    headers: { 'Sec-Fetch-Site': 'same-origin' },
    body: JSON.stringify(body),
  })

export const setWallFile = (path: string) => wallPost({ op: 'set', path })
export type WallTune = Partial<
  Pick<
    WallState,
    'opacity' | 'blur' | 'pos_x' | 'pos_y' | 'zoom' | 'scope_main' | 'scope_settings' | 'scope_mini'
  >
>
/** 第 362 项：只改传进来的字段 —— 位置/缩放/范围都走这里 */
export const tuneWall = (patch: WallTune) => wallPost({ op: 'tune', ...patch })
export const clearWall = () => wallPost({ op: 'clear' })

/** 授权状态。字段与后端 license_core.parse_code 的返回一致，未激活时 edition='free'。 */
export type LicenseState = {
  valid: boolean
  reason: string
  edition: 'free' | 'pro'
  kind: string
  name: string
  ident: string
  exp: string
  issued: string
  features: string[]
  /** 计划名：free / pro / team（第 293 项由码类型推导，商用许可看这个而不是 features） */
  plan: 'free' | 'pro' | 'team'
  days_left: number | null
  code_masked: string
  clock_warn: boolean
  activated: string
}

export const getLicense = () => api<{ ok: boolean; state: LicenseState }>('/api/license')

/** 激活：校验不过后端不会落盘，所以这里失败是「安全」的，原授权保持可用。 */
export const activateLicense = (code: string) =>
  api<{ ok: boolean; reason: string; state: LicenseState }>('/api/license', {
    method: 'POST',
    body: JSON.stringify({ code }),
  })

export const clearLicense = () =>
  api<{ ok: boolean; state: LicenseState }>('/api/license_clear', {
    method: 'POST',
    body: JSON.stringify({}),
  })

/** 保存索引范围：后端只收本机真实存在的目录（不存在/网络路径会被忽略并在 dropped 里回传） */
export type SaveScopeResult = {
  ok: boolean
  err?: string
  k?: string
  include_dirs?: string[]
  exclude_dirs?: string[]
  dropped?: string[]
}
export const saveConfig = (include_dirs: string[] | null, exclude_dirs: string[], body_scope?: string) =>
  api<SaveScopeResult>('/api/config', {
    method: 'POST',
    headers: { 'Sec-Fetch-Site': 'same-origin' },
    // 第 537 项：include_dirs 传 null 表示「别动这一项」—— auto 模式下界面只改
    // 排除清单，不能顺手把用户以前显式加过的目录清空。
    body: JSON.stringify({
      ...(include_dirs ? { include_dirs } : {}),
      exclude_dirs,
      ...(body_scope ? { body_scope } : {}),
    }),
  })

/** 打开官方地址：后端有白名单（只认本仓库），桌面端会用系统浏览器打开 */
export async function openUrl(u: string): Promise<boolean> {
  try {
    const r = await fetch(`/api/open_url?u=${encodeURIComponent(u)}`, {
      headers: { 'Sec-Fetch-Site': 'same-origin' },
    })
    const d = (await r.json()) as { ok?: boolean }
    return !!d.ok
  } catch {
    return false
  }
}
export const getTimeline = (days = 14, kind = 'all') => {
  const qs = new URLSearchParams({ days: String(days) })
  if (kind && kind !== 'all') qs.set('t', kind)
  return api<{ days: number; groups: TimelineGroup[] }>(`/api/timeline?${qs.toString()}`)
}
export const getSettings = () => api<Settings>('/api/settings')

/** 第 511 项：保存设置失败要把**后端给的原因**带出来。
 *  原来走 api()，非 2xx 只抛 `/api/settings 400`，而设置页又把错误 catch 掉 ——
 *  用户看到的就是「点了没反应」。现在读错误体里的 err，抛出去的 Error.message
 *  直接就是能给人看的那句话（比如「网址里缺少 {query}」）。 */
export const saveSettings = async (patch: Settings) => {
  const r = await fetch('/api/settings', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(patch),
  })
  const d = (await r.json().catch(() => ({}))) as { ok?: boolean; err?: string }
  if (!r.ok || d.ok === false) throw new Error(String(d.err || `/api/settings ${r.status}`))
  return d as { ok: boolean }
}

/** 第 477 项：恢复默认设置。后端只重置界面/行为/热键/搜索/代理，
 *  保留 AI 密钥、数据来源 Token、语言和窗口位置。 */
export const resetSettings = () =>
  api<{ ok: boolean; warn?: boolean }>('/api/settings/reset', { method: 'POST', body: '{}' })

/** 第 454 项：换热键要当场知道成没成 —— 被别的程序占了要提示并退回。
 *  后端 409/400 会带 k / err，所以这里不用 api()，把错误体也读出来。 */
export const saveHotkeyMode = async (mode: string) => {
  const r = await fetch('/api/settings', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ hotkey_mode: mode, hotkey: true }),
  })
  const d = (await r.json().catch(() => ({}))) as {
    ok?: boolean
    k?: string
    err?: string
    settings?: Settings
  }
  return { ok: r.ok && d.ok !== false, k: d.k || '', err: d.err || '', settings: d.settings }
}

/** 第 458 项：详细搜索唤出键，和快搜窗分开存；保存时立刻注册，冲突回 409。 */
export const saveDetailHotkeyMode = async (mode: string) => {
  const r = await fetch('/api/settings', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ detail_hotkey_mode: mode, hotkey: true }),
  })
  const d = (await r.json().catch(() => ({}))) as {
    ok?: boolean
    k?: string
    err?: string
    settings?: Settings
  }
  return { ok: r.ok && d.ok !== false, k: d.k || '', err: d.err || '', settings: d.settings }
}

/** 第 456 项：动作快捷键（截图 / 识字 / 翻译）。传全量三条，空串表示清除。 */
export const saveHotkeyActions = async (actions: Record<string, string>) => {
  const r = await fetch('/api/settings', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ hotkey_actions: actions }),
  })
  const d = (await r.json().catch(() => ({}))) as {
    ok?: boolean
    k?: string
    err?: string
    action?: string
    settings?: Settings
  }
  return {
    ok: r.ok && d.ok !== false,
    k: d.k || '',
    err: d.err || '',
    action: d.action || '',
    settings: d.settings,
  }
}

/** 第 413 项：预览失败诊断。失败卡复制的是 pid，这里换回可读原因。 */
export type PreviewDiag = {
  pid: string
  at: number
  name: string
  page: number
  code: string
  reason: string
  permanent: boolean
  ttl: number
  status: 'ok' | 'failed'
  dur_ms: number
  attempts: number
  retry_status: '' | 'ok' | 'failed'
  retry_at?: number
}
export const getPreviewDiag = (pid: string) =>
  api<{ ok: boolean; diag: PreviewDiag | null }>(`/api/preview_diag?pid=${encodeURIComponent(pid)}`)

/** 第 414 项：设置页「预览诊断」最近失败列表 + 当前渲染并发/峰值。 */
export const getPreviewDiagList = (limit = 20) =>
  api<{
    ok: boolean
    items: PreviewDiag[]
    count: number
    concurrency: number
    active: number
    peak: number
  }>(`/api/preview_diag?limit=${limit}`)

/** 清空预览失败记录 + 内存/磁盘缩略图，下一次打开会重新渲染。 */
export const clearPreviewCache = () =>
  api<{ ok: boolean; files: number; memory: number; failures: number }>('/api/preview_cache', {
    method: 'POST',
    body: '{}',
  })
export type TranslateItem = { engine: string; text: string; extra?: string }
export type TranslateData = { ok: boolean; src?: string; tgt?: string; text?: string; results: TranslateItem[] }
export const translateText = (text: string, to: string = 'auto', from: string = 'auto') =>
  api<TranslateData>('/api/translate', { method: 'POST', body: JSON.stringify({ text, to, from }) })
export type AutostartState = {
  on: boolean
  run_on?: boolean
  admin_on?: boolean
  source?: 'run' | 'admin' | ''
  cmd?: string
  ok?: boolean
  pending?: boolean
  err?: string
}
export const getAutostart = () => api<AutostartState>('/api/autostart')
export const setAutostart = (on: boolean) =>
  api<AutostartState>('/api/autostart', { method: 'POST', body: JSON.stringify({ on }) })

/** 打开：桌面版走原生桥（.exe/.lnk 只有它放行），浏览器里退回 HTTP /open */
export async function openPath(p: string): Promise<boolean> {
  try {
    if (bridge()?.open_path) return await bridge()!.open_path!(p)
    await api(`/open?p=${encodeURIComponent(p)}`)
    return true
  } catch {
    return false
  }
}

/** 在资源管理器里定位：后端只暴露了 pywebview 桥，没有 HTTP 路由 */
export async function revealPath(p: string): Promise<boolean> {
  try {
    if (bridge()?.reveal) return await bridge()!.reveal!(p)
    return false
  } catch {
    return false
  }
}

export function copyText(t: string): boolean {
  try {
    void navigator.clipboard?.writeText(t)
    return true
  } catch {
    return false
  }
}

/* ------------------------------ 更新与公告 ------------------------------ */

export type UpdateInfo = {
  ok: boolean
  latest?: string
  newer?: boolean
  page?: string
  asset?: { name?: string; url?: string; size?: number } | null
  arch?: string
  size?: number
  note?: string
  norelease?: boolean
  err?: string
  manual_page?: string
}

/** 检查更新：要连 GitHub，前端要显示「检查中…」，不要放在页面加载时调 */
export async function checkUpdate(): Promise<UpdateInfo> {
  try {
    const r = await fetch('/api/update_check', { headers: { 'Sec-Fetch-Site': 'same-origin' } })
    return (await r.json()) as UpdateInfo
  } catch (e) {
    return { ok: false, err: String(e) }
  }
}

/** 下载并安装：后端立即返回 started，下载在后台线程跑（171MB 要几十秒到几分钟），
 *  进度用 updateStatus() 轮询；完成后后端起 bat、自己退出，界面会断开——这是正常的 */
export async function applyUpdate(): Promise<{ ok: boolean; err?: string; started?: boolean }> {
  try {
    const r = await fetch('/api/update_apply', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'same-origin' },
      body: '{}',
    })
    return (await r.json()) as { ok: boolean; err?: string; started?: boolean }
  } catch (e) {
    return { ok: false, err: String(e) }
  }
}

export type UpdateStatus = {
  state?: 'idle' | 'download' | 'unpack' | 'done' | 'error'
  pct?: number
  err?: string
  k?: string
}

/** 一键升级的下载进度（每 700ms 轮询一次） */
export async function updateStatus(): Promise<UpdateStatus> {
  try {
    const r = await fetch('/api/update_status', { headers: { 'Sec-Fetch-Site': 'same-origin' } })
    return (await r.json()) as UpdateStatus
  } catch {
    /* 后端正要退出重启时读不到，下一轮再试 */
    return {}
  }
}


/* -------- 索引集 / 保存搜索 / 索引诊断 / 页码（新增功能，全部免费） -------- */
export type LibSet = {
  id: string
  name: string
  files: number
  docs: number
  scope: string
  active: boolean
}
export type LibOverview = { ok: boolean; active: string; libs: LibSet[] }
export type LibOpResult = { ok: boolean; err?: string; lib?: { id: string; name: string } }
export const getLibsets = () => api<LibOverview>('/api/libsets')
export const libsetOp = (op: string, extra: Record<string, unknown> = {}) =>
  api<LibOpResult>('/api/libsets', {
    method: 'POST',
    headers: { 'Sec-Fetch-Site': 'same-origin' },
    body: JSON.stringify({ op, ...extra }),
  })

export type AllHit = { p: string; b?: string; lib: string; n: string }
export const searchAllLibs = (q: string) =>
  api<{ ok: boolean; q: string; hits: AllHit[] }>(`/api/libsets?q=${encodeURIComponent(q)}`)

export type SavedItem = { q: string; name: string; t?: number }
export const getSaved = () => api<{ ok: boolean; items: SavedItem[] }>('/api/saved')
export const savedOp = (op: string, extra: Record<string, unknown> = {}) =>
  api<{ ok: boolean; err?: string; items: SavedItem[] }>('/api/saved', {
    method: 'POST',
    headers: { 'Sec-Fetch-Site': 'same-origin' },
    body: JSON.stringify({ op, ...extra }),
  })

export type Diagnose = {
  ok: boolean
  groups: { why: string; n: number }[]
  items: { p: string; why: string }[]
  total: number
}
export const getDiagnose = (n = 60) => api<Diagnose>(`/api/diagnose?n=${n}`)
export const retryDiagnose = (paths: string[] = []) =>
  api<{ ok: boolean; n: number }>('/api/diagnose', {
    method: 'POST',
    headers: { 'Sec-Fetch-Site': 'same-origin' },
    body: JSON.stringify({ op: 'retry', paths }),
  })

/* --------- 第 492 项：单个文件诊断（拖拽 / 选文件） --------- */
export type FileDiagCheck = {
  id: string
  status: 'ok' | 'warn' | 'fail' | 'info'
  title: string
  detail: string
  action?: string
}
export type FileDiagCandidate = { path: string; name: string; size?: number; mtime?: number }
export type FileDiagResult = {
  ok: boolean
  err?: string
  mode?: 'path' | 'lookup'
  path?: string
  name?: string
  in_index?: boolean
  in_scope?: boolean
  body_indexed?: boolean
  checks: FileDiagCheck[]
  summary?: { level: 'ok' | 'warn' | 'fail'; title: string; detail: string }
  candidates?: FileDiagCandidate[]
}
export function diagnoseFile(p: {
  path?: string
  name?: string
  size?: number
  mtime?: number
}): Promise<FileDiagResult> {
  const qs = new URLSearchParams()
  if (p.path) qs.set('path', p.path)
  if (p.name) qs.set('name', p.name)
  if (p.size != null) qs.set('size', String(p.size))
  if (p.mtime != null) qs.set('mtime', String(p.mtime))
  return api<FileDiagResult>(`/api/file_diag?${qs.toString()}`)
}

export const getPage = (p: string, q: string) =>
  api<{ ok: boolean; page: number | null }>(`/api/page?p=${encodeURIComponent(p)}&q=${encodeURIComponent(q)}`)
export const openPage = (p: string, n: number) =>
  api<{ ok: boolean; page?: number; err?: string }>(`/api/open_page?p=${encodeURIComponent(p)}&n=${n}`)


/* -------- 常规设置：错误日志上报 / 设置备份 / 兼容模式（全部免费） -------- */
export type ErrConf = {
  /** 本机记录错误报告，默认开启；与「自动发送」是两件事 */
  collect: boolean
  auto: boolean
  /** 开发者侧是否已配置接收端；地址本身永远不回传前端 */
  ingest: boolean
  include_paths: boolean
  sent: number
  last_error: string
}
export type ErrItem = { id: string; at: string; kind: string; where: string; size: number }
export type ErrState = {
  ok: boolean
  conf: ErrConf
  items: ErrItem[]
  preview: string
  note: string
}
export type ErrOpResult = ErrState & {
  err?: string
  text?: string
  n?: number
  path?: string
  state?: ErrState
}
export const getErrlog = () => api<ErrState>('/api/errlog')
export const errOp = (op: string, extra: Record<string, unknown> = {}) =>
  api<ErrOpResult>('/api/errlog', {
    method: 'POST',
    headers: { 'Sec-Fetch-Site': 'same-origin' },
    body: JSON.stringify({ op, ...extra }),
  })

/* -------- 常规设置：匿名使用统计（默认关闭） -------- */
export type UsageStatus = {
  ok: boolean
  share: boolean
  sent: number
  fail: number
  /** 本地时间字符串；从没发过是空串 */
  last_sent: string
  last_error: string
  /** 开发者侧是否配置了接收端；地址本身不回传 */
  endpoint: boolean
  pending: boolean
}
export type UsageResult = UsageStatus & { text?: string; err?: string }
export const getUsage = () => api<UsageStatus>('/api/usage')
export const usageOp = (op: string, extra: Record<string, unknown> = {}) =>
  api<UsageResult>('/api/usage', {
    method: 'POST',
    headers: { 'Sec-Fetch-Site': 'same-origin' },
    body: JSON.stringify({ op, ...extra }),
  })

/** 设置备份是二进制 zip，得走 fetch + blob，不能套 api<T>() 的 JSON 解析 */
export async function downloadSettingsBackup(): Promise<boolean> {
  const r = await fetch('/api/backup', { headers: { 'Sec-Fetch-Site': 'same-origin' } })
  if (!r.ok) return false
  const u = URL.createObjectURL(await r.blob())
  const a = document.createElement('a')
  a.href = u
  a.download = 'second-brain-settings.zip'
  a.click()
  setTimeout(() => URL.revokeObjectURL(u), 3000)
  return true
}
export const restoreSettingsBackup = (data: string) =>
  api<{ ok: boolean; err?: string; restored?: string[]; backup_dir?: string }>('/api/backup', {
    method: 'POST',
    headers: { 'Sec-Fetch-Site': 'same-origin' },
    body: JSON.stringify({ data }),
  })

/** 环境体检（第 172 项）：后端 /api/env 早就把「问题 + 修复建议」算好了，
 *  这里只是把它接到界面上。level ∈ OK / INFO / WARN / FAIL。 */
export type HealthItem = {
  level: 'OK' | 'INFO' | 'WARN' | 'FAIL'
  key: string
  title: string
  detail?: string
  fix?: string
}
export type Health = {
  ok: boolean
  msg?: string
  issues?: HealthItem[]
  plan?: string[]
  text?: string
  /** 第 281 项：全库校验的最近结论（体检里不再跑 quick_check，结论从磁盘读） */
  verify?: VerifyState
  /** 第 277 项：本机功能计数摘要（只在有失败时出现） */
  metrics?: {
    name: string
    h24_calls: number
    h24_bad: number
    bad_rate: number
    p95: number
    last_err: string
  }[]
}

/** 第 281 项：全库校验（整库 quick_check）单独一个动作，慢，后台跑，状态可查。 */
export type VerifyState = {
  running: boolean
  started_s: number
  last?: {
    state?: string
    ok?: boolean
    at?: string
    elapsed?: number
    mb?: number
    stale?: boolean
  }
}
export const getVerify = () => api<VerifyState>('/api/index/verify')
export const runVerify = () => api<VerifyState>('/api/index/verify', { method: 'POST' })
export const getHealth = (force = false, lang = 'zh', deep = false) => {
  const q = new URLSearchParams()
  if (force) q.set('force', '1')
  // deep=1 才会真的连翻译引擎 / 加载 OCR / 跑截图，只在用户点「深度体检」时传
  if (deep) q.set('deep', '1')
  q.set('lang', lang)
  return api<Health>(`/api/env?${q.toString()}`)
}

/** 第 194 项：把目录送进当前正在使用的打开/保存对话框（Quick Switch）。
 *  items 里 k=open 是资源管理器当前打开的目录，k=recent 是最近打开过的目录。 */
export type OpenDir = { p: string; n: string; k: 'open' | 'recent' }
export type OpenDirs = { items: OpenDir[]; dialog: boolean; title?: string }
export type DialogJump = { ok: boolean; reason?: string; path?: string }

export const getOpenDirs = () => api<OpenDirs>('/api/open_dirs')

export const dialogJump = (p: string) =>
  api<DialogJump>('/api/dialog_jump', {
    method: 'POST',
    headers: { 'Sec-Fetch-Site': 'same-origin' },
    body: JSON.stringify({ p }),
  })
