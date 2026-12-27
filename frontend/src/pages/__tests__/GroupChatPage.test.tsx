// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import GroupChatPage from '../GroupChatPage'

const mocks = vi.hoisted(() => ({
  stream: vi.fn(),
  cancel: vi.fn(),
  messages: vi.fn(),
  getBlob: vi.fn(),
}))

vi.mock('../../services/api', () => {
  const group = {
    id: 'g1', name: '制作组', route_mode: 'auto', member_count: 1,
    members: [{ id: 'a1', name: '剪辑师' }],
  }
  return {
    groups: {
      list: async () => ({ groups: [group] }),
      get: async () => group,
      markAllRead: async () => {},
      messages: mocks.messages,
      stream: mocks.stream,
      cancel: mocks.cancel,
    },
    api: { getBlob: mocks.getBlob },
    agents: {},
    pi: {},
  }
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.unstubAllGlobals()
  vi.resetAllMocks()
})

it('根据流事件更新阶段、计时和最近工具，取消时中断正在执行的消息', async () => {
  mocks.messages.mockResolvedValue({ messages: [] })
  let startTool!: () => void
  const toolReady = new Promise<void>((resolve) => { startTool = resolve })
  mocks.stream.mockImplementation(async function* (
    _group, _text, _agent, signal: AbortSignal,
  ) {
    yield { type: 'routing', user_message_id: 42 }
    yield { type: 'agent_start', agent: '剪辑师' }
    yield { type: 'thinking', content: '准备素材' }
    await toolReady
    yield { type: 'tool_call', content: '读取素材' }
    yield { type: 'tool_call', content: '合成视频' }
    await new Promise<void>((_, reject) => {
      signal.addEventListener('abort', () => reject(signal.reason), { once: true })
    })
  })

  render(<GroupChatPage />)
  fireEvent.click(await screen.findByRole('button', { name: '工作模式' }))
  fireEvent.change(screen.getByPlaceholderText(/发一个任务/), { target: { value: '制作视频' } })
  vi.useFakeTimers()
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: '发送' })) })
  expect(screen.getByText('思考中')).toBeTruthy()
  expect(screen.getByText('00:00')).toBeTruthy()
  await act(async () => {
    startTool()
    await vi.advanceTimersByTimeAsync(65_000)
  })
  expect(screen.getByText('01:05')).toBeTruthy()
  expect(screen.getByText('调用工具 · 合成视频')).toBeTruthy()

  const signal: AbortSignal = mocks.stream.mock.calls[0][3]
  expect(signal.aborted).toBe(false)
  await act(async () => {
    fireEvent.click(screen.getByRole('button', { name: '取消当前执行' }))
  })
  expect(mocks.cancel).toHaveBeenCalledWith('g1', 42)
  expect(signal.aborted).toBe(true)
  expect(screen.getByText('已取消执行')).toBeTruthy()
  expect(screen.queryByText('01:05')).toBeNull()
  expect(screen.getByRole('button', { name: '发送' })).toBeTruthy()
  await act(async () => { await vi.advanceTimersByTimeAsync(300) })
})

it('群聊产物中 MP4 使用播放器，图片保留预览，卸载时释放两个 URL', async () => {
  const files = [
    { name: '成片.mp4', path: 'clip.mp4', url: '/clip.mp4' },
    { name: '封面.png', path: 'cover.png', url: '/cover.png' },
  ]
  mocks.messages.mockResolvedValue({
    messages: [{ id: 7, sender_type: 'agent', sender_id: 'a1', content: '已完成', meta: { files } }],
  })
  mocks.getBlob.mockImplementation(async (url: string) =>
    new Blob([], { type: url === '/clip.mp4' ? 'video/mp4' : 'image/png' }),
  )
  const revoke = vi.fn()
  vi.stubGlobal('URL', class extends URL {
    static createObjectURL(blob: Blob) { return 'blob:' + blob.type }
    static revokeObjectURL = revoke
  })

  const { container, unmount } = render(<GroupChatPage />)
  const image = await screen.findByRole('img', { name: '封面.png' })
  expect(image.getAttribute('src')).toBe('blob:image/png')
  const video = container.querySelector('video')
  expect(video?.controls).toBe(true)
  expect(video?.getAttribute('src')).toBe('blob:video/mp4')
  unmount()
  expect(revoke).toHaveBeenCalledWith('blob:video/mp4')
  expect(revoke).toHaveBeenCalledWith('blob:image/png')
})
