/**
 * 第 491 项：性能监控并入「体检与报错」。
 *
 * PerfPanel 自身负责轮询 `/api/perf`，这个测试锁两件事：
 * 1. 数据回来后 CPU / 内存 / 线程等指标真的渲染出来；
 * 2. 组件带 `data-perf-panel`，方便验收脚本确认它出现在体检弹窗里。
 */
import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { t } from '../lib/i18n'
import { PerfPanel } from './perf'

function reply(body: unknown): Response {
  return { ok: true, status: 200, json: async () => body } as unknown as Response
}

describe('PerfPanel（性能监控）', () => {
  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
  })

  it('拉到 /api/perf 后显示 CPU、内存与线程/句柄/运行时长', async () => {
    const fetchMock = vi.fn(async () =>
      reply({
        ok: true,
        cores: 12,
        cpu: { proc: 12.5, sys: 37 },
        mem: {
          proc_mb: 512,
          private_mb: 400,
          peak_mb: 600,
          proc_pct: 3.2,
          sys_used_mb: 8192,
          sys_total_mb: 16384,
          sys_pct: 50,
        },
        proc: { threads: 88, handles: 1234, uptime_s: 3600, pids: 4 },
      }),
    )
    vi.stubGlobal('fetch', fetchMock)

    const { container } = render(<PerfPanel />)

    expect(await screen.findByText('12.5%')).toBeTruthy()
    expect(screen.getByText(/512 MB/)).toBeTruthy()
    expect(screen.getByText('88')).toBeTruthy()
    expect(screen.getByText('1234')).toBeTruthy()
    expect(screen.getByText('1h 0m')).toBeTruthy()
    expect(screen.getByText(t('perf_title'))).toBeTruthy()
    expect(container.querySelector('[data-perf-panel="1"]')).toBeTruthy()
  })
})
