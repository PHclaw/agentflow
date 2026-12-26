/**
 * PiAgent 流式正文累积与最终文本解析的单元测试。
 *
 * 对应 #151：群聊长任务期间，text 事件应实时累积到 pending 气泡，
 * 且 agent_done.content 到达时以最终完整文本为准、不重复拼接。
 */
import { describe, expect, it } from 'vitest'
import { appendPiStreamText, MAX_PI_STREAM_TEXT, resolvePiFinalText } from '../utils'

describe('appendPiStreamText', () => {
  it('逐段累积 text 事件内容', () => {
    let s = ''
    s = appendPiStreamText(s, '第一段，')
    s = appendPiStreamText(s, '第二段，')
    s = appendPiStreamText(s, '第三段。')
    expect(s).toBe('第一段，第二段，第三段。')
  })

  it('超过上限时截断，避免 DOM 性能问题', () => {
    const chunk = '字'.repeat(10000)
    const s = appendPiStreamText(appendPiStreamText('', chunk), chunk)
    expect(s.length).toBe(MAX_PI_STREAM_TEXT)
  })

  it('空片段不改变已有正文', () => {
    expect(appendPiStreamText('已有内容', '')).toBe('已有内容')
  })
})

describe('resolvePiFinalText', () => {
  it('以 agent_done.content 为权威最终文本，不与流式正文重复拼接', () => {
    expect(resolvePiFinalText('完整最终文本', '流式前半段', '生成回复…')).toBe('完整最终文本')
  })

  it('agent_done.content 为空时回退到流式正文', () => {
    expect(resolvePiFinalText('', '流式正文', '调用工具：read')).toBe('流式正文')
  })

  it('两者都为空时回退到进度日志', () => {
    expect(resolvePiFinalText(undefined, undefined, '思考中…')).toBe('思考中…')
  })

  it('全部为空时返回空串', () => {
    expect(resolvePiFinalText(undefined, undefined, undefined)).toBe('')
  })
})
