/**
 * 模型配置错误分类的单元测试。
 *
 * 这些函数决定用户在「保存 / 测试模型配置」失败时看到什么提示：
 * 401/403 要说清是 Key 的问题，404 要提醒检查 /v1 或模型名，
 * 连不上要给出端点，本站登录态过期则不能误报成「上游 Key 无效」。
 * 分支多且都靠字符串判断，改一个正则就可能悄悄改坏，所以逐个锁住。
 */
import { beforeAll, describe, expect, it, vi } from 'vitest'

type ApiModule = typeof import('../api')
let ApiError: ApiModule['ApiError']
let describeModelConfigError: ApiModule['describeModelConfigError']
let withModelConfigContext: ApiModule['withModelConfigContext']
let groupsApi: ApiModule['groups']

const CONTEXT = { base_url: 'https://api.example.com/v1', model: 'demo-model' }

beforeAll(async () => {
  // api.ts 在模块加载时会 new ApiClient()，构造函数读 localStorage；
  // Node 环境没有它，先放一个最小实现再动态导入。
  const store = new Map<string, string>()
  ;(globalThis as any).localStorage = {
    getItem: (k: string) => store.get(k) ?? null,
    setItem: (k: string, v: string) => void store.set(k, v),
    removeItem: (k: string) => void store.delete(k),
    clear: () => store.clear(),
  }
  const api = await import('../api')
  ApiError = api.ApiError
  describeModelConfigError = api.describeModelConfigError
  withModelConfigContext = api.withModelConfigContext
  groupsApi = api.groups
})

describe('describeModelConfigError', () => {
  it('401 提示 API Key 无效', () => {
    const msg = describeModelConfigError(new ApiError('Unauthorized', 401), CONTEXT)
    expect(msg).toContain('API Key 无效或已过期')
    expect(msg).toContain('https://api.example.com/v1')
    expect(msg).toContain('demo-model')
  })

  it('403 同样提示 API Key 问题', () => {
    const msg = describeModelConfigError(new ApiError('Forbidden', 403), CONTEXT)
    expect(msg).toContain('API Key 无效或已过期')
  })

  it('404 提示检查 /v1 结尾或模型名', () => {
    const msg = describeModelConfigError(new ApiError('Not Found', 404), CONTEXT)
    expect(msg).toContain('404')
    expect(msg).toContain('/v1')
    expect(msg).toContain('模型名')
  })

  it('Failed to fetch 提示无法连接并带上端点', () => {
    const msg = describeModelConfigError(new TypeError('Failed to fetch'), CONTEXT)
    expect(msg).toContain('无法连接')
    expect(msg).toContain('https://api.example.com/v1')
  })

  it('本站登录态过期时原样返回，不误报成上游 Key 无效', () => {
    const raw = '未登录或登录已过期，请重新登录'
    const msg = describeModelConfigError(new ApiError(raw, 401), CONTEXT)
    expect(msg).toBe(raw)
    expect(msg).not.toContain('API Key 无效')
  })

  it('data.detail 为数组时逐条渲染 422 校验明细', () => {
    const error = new ApiError('Unprocessable Entity', 422, undefined, {
      detail: [
        { loc: ['body', 'base_url'], msg: 'field required' },
        { loc: ['body', 'model'], msg: 'string too short' },
      ],
    })
    const msg = describeModelConfigError(error, CONTEXT)
    expect(msg).toContain('base_url: field required')
    expect(msg).toContain('model: string too short')
    expect(msg).not.toContain('[object Object]')
  })

  it('data.detail 为字符串时拼进提示', () => {
    const error = new ApiError('Bad Request', 400, undefined, { detail: 'base_url 必须以 /v1 结尾' })
    const msg = describeModelConfigError(error, CONTEXT)
    expect(msg).toContain('base_url 必须以 /v1 结尾')
  })

  it('空上下文给出占位提示而不是 undefined', () => {
    const msg = describeModelConfigError(new ApiError('boom', 500), {})
    expect(msg).toContain('（未填写端点）')
    expect(msg).toContain('（未填写模型）')
    expect(msg).not.toContain('undefined')
  })
})

describe('withModelConfigContext', () => {
  it('消息里没有端点信息时追加端点与模型', () => {
    const msg = withModelConfigContext('连接失败', CONTEXT)
    expect(msg).toBe(
      '连接失败（端点：https://api.example.com/v1；模型：demo-model）',
    )
  })

  it('消息里已有「端点：」时不重复拼接', () => {
    const original = '连接失败（端点：https://api.example.com/v1；模型：demo-model）'
    expect(withModelConfigContext(original, CONTEXT)).toBe(original)
  })

  it('空上下文用占位符补齐', () => {
    const msg = withModelConfigContext('连接失败', {})
    expect(msg).toContain('（未填写端点）')
    expect(msg).toContain('（未填写模型）')
  })
})

describe('groups.messages', () => {
  it('支持 before_id 分页参数', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ messages: [] }),
    })
    vi.stubGlobal('fetch', fetchMock)
    try {
      await groupsApi.messages('g1', 100, undefined, 42)
      const url = String(fetchMock.mock.calls[0][0])
      expect(url).toContain('/groups/g1/messages?limit=100')
      expect(url).toContain('before_id=42')
    } finally {
      vi.unstubAllGlobals()
    }
  })
})
