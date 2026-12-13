import { describe, expect, it } from 'vitest'
import { byokPreviewUrl, joinUrl } from './panels'

/**
 * 第 570 项：设置页「请求：POST …」那一行必须和 translator.byok_base 同口径。
 * 用户踩过的坑：填了中转站之后界面显示的还是官方地址；把整条接口地址粘进来会拼两遍。
 */
describe('joinUrl / byokPreviewUrl（第 570 项：连接地址）', () => {
  it('只拼一次路径', () => {
    expect(joinUrl('https://api.deepseek.com', '/chat/completions')).toBe(
      'https://api.deepseek.com/chat/completions'
    )
  })

  it('尾斜杠不会拼出双斜杠', () => {
    expect(joinUrl('https://api.openai.com/v1/', '/chat/completions')).toBe(
      'https://api.openai.com/v1/chat/completions'
    )
  })

  it('整条接口地址粘进来不重复拼', () => {
    expect(joinUrl('https://relay.example.com/v1/chat/completions', '/chat/completions')).toBe(
      'https://relay.example.com/v1/chat/completions'
    )
  })

  it('留空落回官方默认地址', () => {
    const spec = { id: 'x', base_default: 'https://api.openai.com/v1', path: '/chat/completions' }
    expect(byokPreviewUrl('openai', spec, '', '', '')).toBe(
      'https://api.openai.com/v1/chat/completions'
    )
  })

  it('草稿里的地址优先于已保存的地址', () => {
    const spec = { id: 'x', base_default: 'https://api.openai.com/v1', path: '/chat/completions' }
    expect(byokPreviewUrl('openai', spec, 'https://relay.example.com/v1', 'https://old.example.com/v1', '')).toBe(
      'https://relay.example.com/v1/chat/completions'
    )
  })

  it('清空草稿后回到已保存地址', () => {
    const spec = { id: 'x', base_default: 'https://api.openai.com/v1', path: '/chat/completions' }
    expect(byokPreviewUrl('openai', spec, '   ', 'https://old.example.com/v1', '')).toBe(
      'https://old.example.com/v1/chat/completions'
    )
  })

  it('DeepL 按 :fx 后缀挑免费域名', () => {
    const spec = { id: 'x', base_default: 'https://api.deepl.com', path: '/v2/translate' }
    expect(byokPreviewUrl('deepl', spec, '', '', 'abc:fx')).toBe('https://api-free.deepl.com/v2/translate')
    expect(byokPreviewUrl('deepl', spec, '', '', 'abc')).toBe('https://api.deepl.com/v2/translate')
  })

  it('spec 还没拿到时也不炸', () => {
    expect(byokPreviewUrl('google_api', undefined, '', '', '')).toBe('')
  })
})
