/**
 * 主题配色（第 191 项）。
 *
 * 为什么要单独一个模块，而不是在 App 里塞几个 if：
 * 「主题配色」和「全局壁纸」将来是要**整体切成 Pro** 的两块（用户原话：
 * 「以后好分割成pro的功能」）。所以这两块的表现层收在
 * `lib/palette.ts` + `ui/appearance.tsx` 两个文件里，
 * 以后加门控只需要在这两个文件的入口加一个 `if`，不用去翻 App。
 * **现在一律免费、不写任何门禁**（本项目的红线：不提前锁功能）。
 *
 * 数据结构：每套配色只声明 7 个 RGB 三元组，直接覆盖 `--sb-*`。
 * 用三元组而不是 hex，是因为 Tailwind 那套 `bg-card/60`、`text-ink/70`
 * 都靠 `rgb(var(--sb-xxx) / <alpha>)` 拼透明度 —— 换成 hex 这些写法全失效。
 *
 * 三档基础色（跟随系统 / 浅色 / 深色）故意**不带 vars**：它们就用 index.css 里的
 * 默认值，这样「跟随系统」才能真的跟着系统走，不会被我在这里写死。
 */

export type PaletteVars = {
  bg: string
  card: string
  ink: string
  sub: string
  line: string
  accent: string
  side: string
}

/**
 * 底纹（第 329 项）：用户要「有点图片感，但图不能抢视觉」。
 * 这里不放照片，只放一层自己算出来的低对比色雾（角上一个暖/冷光斑 + 细颗粒），
 * 铺在窗口最底下，卡片和面板都是实色，所以只有留白处能看见它。
 */
import texPaper from '../assets/tex/paper.webp'
import texMint from '../assets/tex/mint.webp'
import texSakura from '../assets/tex/sakura.webp'
import texCyber from '../assets/tex/cyber.webp'
import texMist from '../assets/tex/mist.webp'
import texDusk from '../assets/tex/dusk.webp'
// 第 568 项：四张插画（lake/wheat/doodle/star.webp）已经不再当底图用了，
// 换成 `ui/themeOrn.tsx` 里的矢量小景；文件先留着，产品图/宣传还能用。


export type Palette = {
  id: string
  /** 底色族：决定 data-theme（滚动条、阴影、原生窗口外框都按它走） */
  dark: boolean
  /** 分组只影响设置里的排列顺序 */
  group: 'basic' | 'paper' | 'soft' | 'deep'
  /** 第 202 项：和别的配色肉眼几乎同色，设置里不再展示；**id 仍保留**，
      避免删 id 牵动前后端列表 / i18n / 用户已保存的 sb_palette。 */
  legacy?: boolean
  /** 不填 = 用 index.css 的默认值 */
  vars?: PaletteVars
  /** 底纹图（第 329 项）：有就在窗口最底层铺这张，卡片/面板都是实色压在上面 */
  tex?: string
  /**
   * 底纹上压多厚的一层底色（0~1，不填 = 0）。
   * 光雾那几套本身就很淡，不用压；**插画那几套必须压**（0.45~0.66），
   * 否则侧栏和列表的字直接压在画上，读不下去 —— 这是和「壁纸」同一个思路，
   * 只是壁纸的遮罩由用户调，主题写死一档。
   */
  texScrim?: number
}

/** 覆盖顺序固定：清空时按这个表清，漏一个就会残留上一套配色的颜色 */
export const VAR_KEYS: (keyof PaletteVars)[] = ['bg', 'card', 'ink', 'sub', 'line', 'accent', 'side']

/** 浅色/深色默认底（与 index.css 的 --sb-bg 一致，preflight 会逐值比对） */
export const BASE_BG = { light: '244 246 250', dark: '24 27 33' }

export const PALETTES: Palette[] = [
  // ── 系统与基础：不加 vars，跟随 index.css / data-theme ──
  { id: 'auto', dark: false, group: 'basic' },
  { id: 'light', dark: false, group: 'basic', legacy: true },
  { id: 'dark', dark: true, group: 'basic' },

  // ── 纸墨质感：暖色底，长时间看文档比纯白舒服 ──
  // 2026-12-10 用户反馈：「除了跟随系统、深色、高对比，其他看着都不舒服」。
  // 病根是这四套把**字色也染上了调子**（暖纸的墨是棕、清新绿的墨是绿、樱花粉的墨
  // 是紫红），整窗像蒙了一层色片，十几分钟就累。改法：色调只在底/卡片/线上表达，
  // 字色回到接近中性（只带一点点同色偏），accent 也压一档饱和度。
  {
    id: 'paper',
    dark: false,
    group: 'paper',
    vars: {
      bg: '253 253 251',
      card: '255 254 250',
      ink: '36 34 30',
      sub: '110 105 97',
      line: '234 228 218',
      accent: '156 108 56',
      side: '132 127 119',
    },
    tex: texPaper,
  },
  {
    id: 'amber',
    legacy: true,
    dark: false,
    group: 'paper',
    vars: {
      bg: '248 237 220',
      card: '255 250 240',
      ink: '70 50 30',
      sub: '132 102 70',
      line: '238 220 196',
      accent: '190 110 40',
      side: '150 120 90',
    },
  },
  {
    id: 'pure',
    legacy: true,
    dark: false,
    group: 'paper',
    vars: {
      bg: '250 250 251',
      card: '255 255 255',
      ink: '20 22 26',
      sub: '105 112 124',
      line: '232 234 238',
      accent: '30 90 220',
      side: '110 116 128',
    },
  },

  // ── 雅致色调：低饱和，适合一直开着的窗口 ──
  {
    id: 'mint',
    dark: false,
    group: 'soft',
    vars: {
      bg: '252 253 252',
      card: '253 255 254',
      ink: '28 36 33',
      sub: '100 112 107',
      line: '222 233 227',
      accent: '24 124 90',
      side: '118 129 124',
    },
    tex: texMint,
  },
  {
    id: 'blue',
    legacy: true,
    dark: false,
    group: 'soft',
    vars: {
      bg: '240 245 252',
      card: '250 253 255',
      ink: '26 40 64',
      sub: '92 108 134',
      line: '214 226 242',
      accent: '44 104 200',
      side: '108 124 150',
    },
  },
  {
    id: 'lilac',
    legacy: true,
    dark: false,
    group: 'soft',
    vars: {
      bg: '245 242 252',
      card: '252 250 255',
      ink: '44 34 66',
      sub: '108 96 132',
      line: '228 220 244',
      accent: '116 84 210',
      side: '126 112 150',
    },
  },
  {
    id: 'sakura',
    dark: false,
    group: 'soft',
    vars: {
      bg: '253 252 253',
      card: '255 253 254',
      ink: '38 33 36',
      sub: '112 102 107',
      line: '242 228 232',
      accent: '192 86 114',
      side: '130 120 125',
    },
    tex: texSakura,
  },
  {
    id: 'graphite',
    legacy: true,
    dark: true,
    group: 'deep',
    vars: {
      bg: '30 31 34',
      card: '40 41 45',
      ink: '226 228 232',
      sub: '150 154 162',
      line: '58 60 66',
      accent: '150 160 180',
      side: '150 154 162',
    },
  },
  {
    id: 'night',
    legacy: true,
    dark: true,
    group: 'deep',
    vars: {
      bg: '18 24 38',
      card: '26 34 52',
      ink: '226 234 246',
      sub: '146 162 190',
      line: '44 56 82',
      accent: '84 140 246',
      side: '146 162 190',
    },
  },
  {
    id: 'contrast',
    dark: true,
    group: 'deep',
    vars: {
      bg: '0 0 0',
      card: '14 14 14',
      ink: '255 255 255',
      sub: '200 200 200',
      line: '70 70 70',
      accent: '255 214 10',
      side: '200 200 200',
    },
  },
  {
    id: 'black',
    legacy: true,
    dark: true,
    group: 'deep',
    vars: {
      bg: '8 8 9',
      card: '18 18 20',
      ink: '236 236 238',
      sub: '150 150 155',
      line: '44 44 48',
      accent: '120 130 250',
      side: '150 150 155',
    },
  },
  {
    id: 'cyber',
    dark: true,
    group: 'deep',
    vars: {
      /* 第 202 项：原来和 dark(24 27 33) 都是近黑，改成明显偏青的深蓝绿。
         2026-12-10：用户说这套「看着不舒服」—— 原来底和字全偏青（底 4 40 56、
         字 220 246 250），一屏青色发闷。现在底回到近中性深蓝（8 13 21），
         只留青色 accent 当「赛博」的那点电，字色也是正常冷白。 */
      bg: '8 13 21',
      card: '14 21 32',
      ink: '228 236 245',
      sub: '141 158 180',
      line: '39 49 63',
      accent: '32 198 216',
      side: '141 158 180',
    },
    tex: texCyber,
  },
  {
    /* 第 329 项新增：冷调浅色，光晕在右上 —— 和暖纸正好对位 */
    id: 'mist',
    dark: false,
    group: 'soft',
    vars: {
      bg: '250 251 253',
      card: '255 255 255',
      ink: '27 34 44',
      sub: '99 110 126',
      line: '229 235 244',
      accent: '54 110 192',
      side: '112 124 142',
    },
    tex: texMist,
  },
  {
    /* 第 329 项新增：夜里的暖调暗色，光晕在右下（琥珀），不刺眼 */
    id: 'dusk',
    dark: true,
    group: 'deep',
    vars: {
      bg: '20 18 16',
      card: '27 24 21',
      ink: '238 234 227',
      sub: '159 149 137',
      line: '46 41 37',
      accent: '212 158 98',
      side: '159 149 137',
    },
    tex: texDusk,
  },
  {
    /* 第 568 项：这四套从「整张插画 + 同色遮罩」改成「纯色底 + 右下角矢量小景」
       （`ui/themeOrn.tsx`）。用户上一轮的原话是「等于自定义了个图片，然后改了下
       透明度，不是很好看」——所以 bg 全部收成近白/近黑，图只在内容到不了的角落出现。
       配色 id 不动：id 一改，之前选过的人在 localStorage 里就找不到自己那套。 */
    id: 'lake',
    dark: false,
    group: 'soft',
    vars: {
      bg: '245 250 253',
      card: '255 255 255',
      ink: '24 34 46',
      sub: '92 108 126',
      line: '222 232 241',
      accent: '46 108 170',
      side: '104 120 138',
    },
  },
  {
    id: 'wheat',
    dark: false,
    group: 'paper',
    vars: {
      bg: '252 250 245',
      card: '255 254 250',
      ink: '42 34 22',
      sub: '118 104 84',
      line: '238 231 219',
      accent: '176 122 46',
      side: '130 118 100',
    },
  },
  {
    id: 'doodle',
    dark: false,
    group: 'soft',
    vars: {
      bg: '251 252 253',
      card: '255 255 255',
      ink: '26 30 40',
      sub: '100 108 122',
      line: '230 232 238',
      accent: '58 118 218',
      side: '108 116 130',
    },
  },
  {
    id: 'star',
    dark: true,
    group: 'deep',
    vars: {
      bg: '12 16 24',
      card: '19 24 34',
      ink: '230 237 246',
      sub: '146 160 178',
      line: '40 48 62',
      accent: '120 168 230',
      side: '146 160 178',
    },
  },

  // ── 深邃暗色：夜里用，对比度别调太高（纯黑白反而刺眼） ──
]

export const PALETTE_IDS = PALETTES.map((p) => p.id)
export const DEFAULT_PALETTE = 'auto'
const LS_KEY = 'sb_palette'

export function getPalette(id: string): Palette {
  return PALETTES.find((p) => p.id === id) || PALETTES[0]
}

/** 这套配色在「系统当前是深/浅」下实际呈现的深色与否 */
export function paletteDark(id: string, systemDark: boolean): boolean {
  const p = getPalette(id)
  if (p.id === 'auto') return systemDark
  return p.dark
}

/** 底色（RGB 三元组）：壁纸的遮罩、原生窗口外框都要用它 */
export function paletteBg(id: string, systemDark: boolean): string {
  const p = getPalette(id)
  if (p.vars) return p.vars.bg
  return paletteDark(id, systemDark) ? BASE_BG.dark : BASE_BG.light
}

/** '#F4F6FA'：给原生窗口（PowerShell/DWM）用的那种格式 */
export function paletteBgHex(id: string, systemDark: boolean): string {
  const rgb = paletteBg(id, systemDark).split(/\s+/).map((n) => Number(n) || 0)
  return '#' + rgb.map((n) => Math.max(0, Math.min(255, n)).toString(16).padStart(2, '0')).join('')
}

/**
 * 三档基础色在 index.css 里实际生效的值（与 index.css 逐字一致）。
 * 卡片这类原生窗口要的是「屏幕上真正显示的颜色」，光知道 id 还不够 ——
 * auto 得先按系统深浅落成 light/dark 才有意义。
 */
export const BASE_VARS: Record<'light' | 'dark', PaletteVars> = {
  light: { bg: '244 246 250', card: '255 255 255', ink: '26 34 51', sub: '92 104 128', line: '226 231 240', accent: '37 99 235', side: '110 122 148' },
  dark: { bg: '24 27 33', card: '31 35 43', ink: '232 236 244', sub: '154 164 182', line: '52 58 70', accent: '110 141 248', side: '150 162 182' },
}

/** 这套配色此刻真正落地的 7 个颜色（三档基础色也解析成具体值，不给 null） */
export function paletteVarsOf(id: string, systemDark: boolean): PaletteVars {
  const p = getPalette(id)
  if (p.vars) return p.vars
  return paletteDark(id, systemDark) ? BASE_VARS.dark : BASE_VARS.light
}

/** 基础三档不带 vars —— App 用它决定「要不要把底色报给原生窗口」 */
export function hasOwnVars(id: string): boolean {
  return !!getPalette(id).vars
}

/**
 * 这套配色的底纹地址（没有就空串）。
 * 不写进 CSS 变量，是因为 Vite 打包后是带 hash 的 ./assets/xxx.webp，
 * 塞进 `--sb-tex` 再做 `url(var(...))` 会多一层解析，不如直接给 style。
 */
export function paletteTex(id: string): string {
  return getPalette(id).tex || ''
}

/** 底纹上压的底色浓度（0~1）。插画主题 > 0，光雾主题是 0（本身就很淡） */
export function paletteScrim(id: string): number {
  return getPalette(id).texScrim || 0
}

export function readPalette(): string {
  try {
    const v = localStorage.getItem(LS_KEY)
    if (v && PALETTE_IDS.includes(v)) return v
    // 老版本只有 sb_theme（auto/light/dark）：第一次升级上来按它落位，
    // 不然「之前选了深色」的人会被悄悄送回浅色。
    const old = localStorage.getItem('sb_theme')
    if (old === 'dark' || old === 'light') return old
    return DEFAULT_PALETTE
  } catch {
    return DEFAULT_PALETTE
  }
}

/**
 * 把配色写到 <html> 上：data-theme 走基础深浅，7 个变量按需覆盖。
 * 返回实际生效的 dark，调用处拿去同步原生窗口外框。
 *
 * 注意**不要**顺手 clear 别的行内变量：`--sb-title` 也是挂在同一个
 * `documentElement.style` 上的（第 189 项），这里只清自己那 7 个。
 */
export function applyPalette(id: string, systemDark: boolean): { dark: boolean; palette: Palette } {
  const p = getPalette(id)
  const dark = paletteDark(id, systemDark)
  const root = document.documentElement
  root.dataset.theme = dark ? 'dark' : 'light'
  for (const k of VAR_KEYS) root.style.removeProperty('--sb-' + k)
  if (p.vars) {
    for (const k of VAR_KEYS) root.style.setProperty('--sb-' + k, p.vars[k])
  }
  try {
    localStorage.setItem(LS_KEY, p.id)
    // 第 195 项：快搜窗（/mini）是独立的内嵌页面，拿不到这里的模块；
    // 同源 localStorage 是两边唯一零成本的数据通道。
    localStorage.setItem('sb_vars', JSON.stringify({ dark, vars: p.vars || null }))
  } catch {
    /* 隐私模式下 localStorage 会抛，不影响当前这次生效 */
  }
  return { dark, palette: p }
}
