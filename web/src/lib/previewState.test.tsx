import SRC from '../App.tsx?raw'
import { previewOpenOnStart } from './previewState'

describe('previewOpenOnStart', () => {
  it('首次使用没有记录时默认打开详情栏', () => {
    expect(previewOpenOnStart(() => null)).toBe(true)
  })

  it('用户上次关掉后，下次启动保持关闭', () => {
    expect(previewOpenOnStart(() => '0')).toBe(false)
  })

  it('用户上次打开后，下次启动保持打开', () => {
    expect(previewOpenOnStart(() => '1')).toBe(true)
  })

  it('localStorage 不可用时按首次使用处理，不误关详情栏', () => {
    expect(previewOpenOnStart(() => {
      throw new Error('denied')
    })).toBe(true)
  })

  it('详情栏的打开/关闭都统一落盘，按 X 关掉也能记住', () => {
    expect(SRC).toContain('useState(previewOpenOnStart)')
    expect(SRC).toContain("localStorage.setItem('sb_pv', open ? '1' : '0')")
    expect(SRC).toContain('onClose={() => setPv(false)}')
    expect(SRC).toContain('onClick={() => setPv(!pv)}')
  })
})
