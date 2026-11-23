import { getLang } from './i18n'

/** 第 431 项：目标语言名按界面语言本地化；原生名保留在后面。 */
export const TRANS_LANG_NAMES: Record<string, Record<string, string>> = {
  zh: {
    en: '英语',
    ja: '日语',
    ko: '韩语',
    fr: '法语',
    de: '德语',
    es: '西班牙语',
    ru: '俄语',
    pt: '葡萄牙语',
    it: '意大利语',
    ar: '阿拉伯语',
    th: '泰语',
    vi: '越南语',
  },
  en: {
    'zh-CN': 'Chinese (Simplified)',
    en: 'English',
    ja: 'Japanese',
    ko: 'Korean',
    fr: 'French',
    de: 'German',
    es: 'Spanish',
    ru: 'Russian',
    pt: 'Portuguese',
    it: 'Italian',
    ar: 'Arabic',
    th: 'Thai',
    vi: 'Vietnamese',
  },
  es: {
    'zh-CN': 'Chino (simplificado)',
    en: 'Inglés',
    ja: 'Japonés',
    ko: 'Coreano',
    fr: 'Francés',
    de: 'Alemán',
    es: 'Español',
    ru: 'Ruso',
    pt: 'Portugués',
    it: 'Italiano',
    ar: 'Árabe',
    th: 'Tailandés',
    vi: 'Vietnamita',
  },
  pt: {
    'zh-CN': 'Chinês (simplificado)',
    en: 'Inglês',
    ja: 'Japonês',
    ko: 'Coreano',
    fr: 'Francês',
    de: 'Alemão',
    es: 'Espanhol',
    ru: 'Russo',
    pt: 'Português',
    it: 'Italiano',
    ar: 'Árabe',
    th: 'Tailandês',
    vi: 'Vietnamita',
  },
  hi: {
    'zh-CN': 'चीनी (सरलीकृत)',
    en: 'अंग्रेज़ी',
    ja: 'जापानी',
    ko: 'कोरियाई',
    fr: 'फ़्रेंच',
    de: 'जर्मन',
    es: 'स्पैनिश',
    ru: 'रूसी',
    pt: 'पुर्तगाली',
    it: 'इतालवी',
    ar: 'अरबी',
    th: 'थाई',
    vi: 'वियतनामी',
  },
}

export const TRANS_CURRENT: Record<string, string> = {
  zh: '当前',
  en: 'Current',
  es: 'Actual',
  pt: 'Atual',
  hi: 'वर्तमान',
}

/** auto 与当前界面语言本身不重复加注；本地名与原生名相同（如 Italiano）也只保留一份。 */
export function transLangLabel(code: string, native: string): string {
  const names = TRANS_LANG_NAMES[getLang()] || TRANS_LANG_NAMES.zh
  const loc = names[code]
  if (!loc || loc.toLowerCase() === native.toLowerCase()) return native
  return `${loc} ${native}`
}
