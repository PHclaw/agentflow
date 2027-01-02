// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { MemoryRouter } from 'react-router-dom'
import { chat } from '../../services/api'
import ConversationListPage from '../ConversationListPage'

vi.mock('../../services/api', () => ({ chat: { allSessions: vi.fn(), deleteSession: vi.fn() } }))
afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

it('starts a new search on page one and ignores late results from the previous page', async () => {
  let resolveOld!: (result: { sessions: []; total: number }) => void
  const load = vi.mocked(chat.allSessions)
  load.mockResolvedValueOnce({ sessions: [], total: 22 })
    .mockImplementationOnce(() => new Promise(resolve => { resolveOld = resolve }))
    .mockResolvedValueOnce({ sessions: [], total: 0 })
    .mockResolvedValueOnce({ sessions: [], total: 22 })
  render(<MemoryRouter><ConversationListPage /></MemoryRouter>)
  fireEvent.click(await screen.findByText('下一页'))
  await waitFor(() => expect(load).toHaveBeenLastCalledWith({ keyword: '', offset: 20, limit: 20 }))
  const input = screen.getByRole('searchbox')
  fireEvent.change(input, { target: { value: ' 正文 ' } })
  await screen.findByText('没有匹配的对话')
  expect(load).toHaveBeenLastCalledWith({ keyword: '正文', offset: 0, limit: 20 })
  resolveOld({ sessions: [], total: 22 })
  await new Promise(resolve => setTimeout(resolve, 0))
  expect(screen.queryByText('下一页')).toBeNull()
  fireEvent.change(input, { target: { value: '' } })
  await screen.findByText('下一页')
  expect(load).toHaveBeenLastCalledWith({ keyword: '', offset: 0, limit: 20 })
})

it('deletes a conversation after confirmation and reloads the list', async () => {
  const load = vi.mocked(chat.allSessions)
  const del = vi.mocked(chat.deleteSession)
  const session = {
    id: 's-1', agent_id: 'a-1', agent_name: '助手', title: '旧对话',
    message_count: 2, created_at: null, updated_at: null,
  }
  load.mockResolvedValueOnce({ sessions: [session], total: 1 })
    .mockResolvedValueOnce({ sessions: [], total: 0 })
  del.mockResolvedValueOnce({ ok: true, session_id: 's-1' })
  render(<MemoryRouter><ConversationListPage /></MemoryRouter>)

  fireEvent.click(await screen.findByRole('button', { name: '删除对话 旧对话' }))
  expect(del).not.toHaveBeenCalled()
  fireEvent.click(await screen.findByRole('button', { name: '删除' }))

  await waitFor(() => expect(del).toHaveBeenCalledWith('s-1'))
  await screen.findByText('还没有对话记录，去和某个 Agent 聊几句吧')
  await waitFor(() => expect(load).toHaveBeenCalledTimes(2))
})
