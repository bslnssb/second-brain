/* 第 379 项：点「预览版面」后弹出来的那一层 —— docx 按页铺、xlsx 出真表格。
 * 版式和 PDF 灯箱一套（黑底、Esc 关、点空白关），只是里面装的是渲染出来的文档。 */
import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { t } from '../lib/i18n'
import { readSheets, renderDocx, type SheetTable } from './docview'

export function DocViewModal({
  path,
  name,
  ext,
  onClose,
}: {
  path: string
  name: string
  ext: string
  onClose: () => void
}) {
  const e = String(ext || '').replace(/^\./, '').toLowerCase()
  const host = useRef<HTMLDivElement | null>(null)
  const [mode, setMode] = useState<'' | 'docx' | 'xlsx' | 'pptx'>('')
  const [err, setErr] = useState('')
  const [loading, setLoading] = useState(true)
  const [pages, setPages] = useState(0)
  const [sheets, setSheets] = useState<SheetTable[]>([])
  const [si, setSi] = useState(0)
  const [zv, setZv] = useState(1)
  /* ppss/pptry：ppt 的版面不走前端解析，交给后端用本机 Office/WPS 转 PDF 出页图。
     pgs = 总页数，shown = 已铺出来的页数（一次铺 6 页，别把引擎打满），pgTry 只用于重试换地址。 */
  const [pgs, setPgs] = useState(0)
  const [shown, setShown] = useState(6)
  const [pgTry, setPgTry] = useState(0)
  const isPpt = e === 'pptx' || e === 'ppt' || e === 'dps'

  useEffect(() => {
    const onKey = (ev: KeyboardEvent) => {
      if (ev.key !== 'Escape') return
      // 全局的 Esc 是「清空搜索」，关预览时不能顺手把用户的查询也擦了。
      ev.stopPropagation()
      ev.preventDefault()
      onClose()
    }
    window.addEventListener('keydown', onKey, { capture: true })
    return () => window.removeEventListener('keydown', onKey, { capture: true } as EventListenerOptions)
  }, [onClose])

  useEffect(() => {
    let alive = true
    setLoading(true)
    setErr('')
    setSheets([])
    setPages(0)
    setZv(1)
    setPgs(0)
    setShown(6)
    setPgTry(0)
    void (async () => {
      try {
        if (e === 'docx') {
          const el = host.current
          if (!el) throw new Error(t('doc_render_not_ready'))
          el.innerHTML = ''
          const n = await renderDocx(path, el)
          if (!alive) return
          setPages(n)
          setMode('docx')
        } else if (isPpt) {
          /* 第 385 项遗留的坑：pptx 以前掉进下面的 else，被当成工作簿交给 SheetJS，
             于是「预览版面」直接弹 Could not find workbook。前端没有成熟的 PPT 版式
             渲染器，但后端本来就会用本机 Office/WPS 把 PPT 转成 PDF 再出页图
             （详情栏的页图就是这条路），这里直接复用：轮询页数，转好了就铺页图。 */
          let state = ''
          for (let i = 0; i < 45; i++) {
            if (!alive) return
            let n = 0
            try {
              const r = await fetch(`/api/pdfmeta?p=${encodeURIComponent(path)}`)
              const j = (await r.json()) as { pages?: number; state?: string }
              n = Number(j?.pages || 0)
              state = String(j?.state || '')
            } catch {
              /* 单次请求抖一下不算失败，继续等 */
            }
            if (n > 0) {
              setPgs(n)
              setMode('pptx')
              return
            }
            if (state === 'failed') {
              throw new Error(t('doc_ppt_convert_fail'))
            }
            await new Promise((res) => setTimeout(res, 900))
          }
          throw new Error(t('doc_ppt_timeout'))
        } else {
          const ss = await readSheets(path)
          if (!alive) return
          setSheets(ss)
          setSi(0)
          setMode('xlsx')
        }
      } catch (x) {
        if (alive) setErr(x instanceof Error ? x.message : String(x))
      } finally {
        if (alive) setLoading(false)
      }
    })()
    return () => {
      alive = false
    }
  }, [path, e])

  const sheet = sheets[si]

  return createPortal(
    <div
      className="fixed inset-0 z-[70] overflow-auto bg-black/80 p-6"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label={name}
    >
      <div className="mx-auto w-fit min-w-[320px]">
        {loading && (
          <div className="rounded-md bg-white px-6 py-10 text-center text-[13px] text-[#444]">
            {t('doc_rendering')}
          </div>
        )}
        {!!err && (
          <div className="rounded-md bg-white px-6 py-8 text-center text-[13px] text-[#b32]">
            {err}
            <div className="mt-2 text-[11px] text-[#666]">{t('doc_open_in_office')}</div>
          </div>
        )}
        {/* docx：docx-preview 会往这个容器里塞一串 <section>，一页一个 */}
        {e === 'docx' && !err && (
          <div
            ref={host}
            onClick={(ev) => ev.stopPropagation()}
            style={{ zoom: zv }}
            className="docview-docx rounded-md bg-white shadow-2xl"
          />
        )}
        {mode === 'pptx' && (
          <div
            onClick={(ev) => ev.stopPropagation()}
            style={{ zoom: zv }}
            className="flex flex-col items-center gap-4"
          >
            {Array.from({ length: Math.min(pgs, shown) }).map((_, i) => (
              <img
                key={i}
                alt={t('doc_page_alt').replace('{n}', String(i + 1))}
                draggable={false}
                src={
                  `/api/thumb?p=${encodeURIComponent(path)}&xl=1&pg=${i + 1}` +
                  (pgTry ? `&force=1&t=${pgTry}` : '')
                }
                className="block w-[min(92vw,1500px)] rounded-sm bg-white shadow-2xl"
              />
            ))}
            {shown < pgs && (
              <button
                onClick={(ev) => {
                  ev.stopPropagation()
                  setShown((s) => s + 8)
                }}
                className="rounded-full bg-white px-4 py-1.5 text-[12px] text-[#333] shadow hover:bg-[#f2f2f2]"
              >
                {t('doc_show_more').replace('{n}', String(pgs))}
              </button>
            )}
          </div>
        )}
        {mode === 'xlsx' && sheet && (
          <div onClick={(ev) => ev.stopPropagation()} className="rounded-md bg-white shadow-2xl">
            {sheets.length > 1 && (
              <div className="flex flex-wrap gap-1 border-b border-[#ddd] px-3 py-2">
                {sheets.map((s, i) => (
                  <button
                    key={s.name}
                    onClick={() => setSi(i)}
                    className={`rounded px-2 py-0.5 text-[11px] ${
                      i === si ? 'bg-[#1a73e8] text-white' : 'bg-[#eee] text-[#333]'
                    }`}
                  >
                    {s.name}
                  </button>
                ))}
              </div>
            )}
            <div className="max-h-[82vh] overflow-auto">
              <table className="border-collapse text-[12px]">
                <tbody>
                  {sheet.rows.map((r, ri) => (
                    <tr key={ri} className={ri === 0 ? 'bg-[#f3f6fb] font-medium' : ''}>
                      {r.map((c, ci) => (
                        <td
                          key={ci}
                          className="max-w-[260px] overflow-hidden text-ellipsis whitespace-nowrap border border-[#e2e2e2] px-1.5 py-1 align-top"
                        >
                          {c}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {sheet.cut && (
              <div className="px-3 py-1 text-[10px] text-[#888]">{t('doc_sheet_cut')}</div>
            )}
          </div>
        )}
        {mode === 'xlsx' && !sheet && !loading && !err && (
          <div className="rounded-md bg-white px-6 py-8 text-center text-[13px] text-[#444]">
            {t('doc_sheet_empty')}
          </div>
        )}
      </div>
      <div className="pointer-events-none fixed bottom-3 left-0 right-0 text-center text-[11px] text-white/80">
        {name}
        {mode === 'docx' && pages > 0 ? t('doc_pages_suffix').replace('{n}', String(pages)) : ''}
        {mode === 'pptx' && pgs > 0 ? t('doc_pages_suffix').replace('{n}', String(pgs)) : ''}
        {mode === 'docx' || mode === 'pptx' ? ` · ${Math.round(zv * 100)}%` : ''}
        {` · ${t('doc_close_hint')}`}
      </div>
      {(mode === 'docx' || mode === 'pptx') && (
        /* 缩放按钮原来居中吊在底部，正好压在版面上的正文（ppt 第 2 页那几行就被盖住了），
           挪到右下角贴边，别挡内容。 */
        <div className="fixed bottom-4 right-4 flex gap-2">
          {[
            ['－', -0.1],
            ['＋', 0.1],
          ].map(([lab, d]) => (
            <button
              key={lab as string}
              onClick={(ev) => {
                ev.stopPropagation()
                setZv((z) => Math.min(2, Math.max(0.4, Math.round((z + (d as number)) * 10) / 10)))
              }}
              className="rounded-full bg-black/50 px-3 py-1 text-[13px] text-white hover:bg-black/70"
            >
              {lab as string}
            </button>
          ))}
        </div>
      )}
    </div>,
    document.body,
  )
}
