import { getLang } from './i18n'

/** 第 429 项：中文界面给目标语言补中文备注；其他界面仍只用该语言自己的写法。 */
export const TRANS_LANG_CN: Record<string, string> = {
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
}

/** auto 与「简体中文」本就看得懂，只给非中文项加备注。 */
export function transLangLabel(code: string, native: string): string {
  const cn = TRANS_LANG_CN[code]
  if (!cn || getLang() !== 'zh') return native
  return `${cn} ${native}`
}
