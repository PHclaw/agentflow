import { beforeEach, describe, expect, it, vi } from 'vitest'
import { knowledge } from '../../services/api'
import { evaluate, measure, parseSamples, summarize } from '../retrievalEvaluation'

vi.mock('../../services/api', () => ({ knowledge: { search: vi.fn(), rerank: vi.fn() } }))
const chunks = [
  { chunk_id: '7:0', rank: 1, filename: 'A', score: 0.9, content: '背景' },
  { chunk_id: '7:1', rank: 2, filename: 'A', score: 0.7, content: 'Open  Monday' },
]
const sample = { question: '何时开放？', answer: 'open monday', relevant_chunk_ids: ['7:1', '7:2'] }

describe('retrieval evaluation', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.mocked(knowledge.search).mockResolvedValue({ results: chunks })
  })

  it('validates each question and deduplicates chunk labels', () => {
    for (const data of [[], [{}], [{ question: 'a' }], [{ question: 'a', relevant_chunk_ids: [1] }], Array(51).fill(sample)]) {
      expect(() => parseSamples(JSON.stringify(data))).toThrow()
    }
    const [item] = parseSamples('[{"question":" Q ","relevant_chunk_ids":["7:1","7:1"]}]')
    expect(item.relevant_chunk_ids).toEqual(['7:1'])
    expect(item.question).toBe('Q')
  })

  it('keeps text matches separate from recall and omits recall for unidentifiable chunks', () => {
    expect(measure({ question: 'Q', answer: sample.answer }, chunks)).toEqual({ answerHit: 1 })
    expect(measure(sample, [{ ...chunks[1], chunk_id: null }])).toEqual({ answerHit: 1 })
    expect(measure(sample, [])).toEqual({ recall: 0, answerHit: 0 })
    expect(measure(sample, [chunks[1], chunks[1]])).toEqual({ recall: 0.5, answerHit: 1 })
  })

  it('compares top K from one candidate pool, including a promoted chunk', async () => {
    vi.mocked(knowledge.rerank).mockResolvedValue({
      results: [{ ...chunks[1], rerank_score: 4 }, { ...chunks[0], rerank_score: -1 }],
    })
    const row = await evaluate('kb', sample, 1, true)
    expect(knowledge.search).toHaveBeenCalledTimes(1)
    expect(knowledge.search).toHaveBeenCalledWith(sample.question, ['kb'], 2)
    expect(row.before).toEqual({ recall: 0, answerHit: 0 })
    expect(row.after).toEqual({ recall: 0.5, answerHit: 1 })
    expect(row.candidates[1]).toMatchObject({ rank: 2, rerank_rank: 1, score: 0.7, rerank_score: 4 })
  })

  it('excludes errors from averages and never scores a fallback as reranked', async () => {
    vi.mocked(knowledge.rerank).mockResolvedValue({ fallback: true, results: chunks })
    const fallback = await evaluate('kb', sample, 2, true)
    expect(fallback.warning).toBeTruthy()
    expect(fallback.after).toBeUndefined()
    vi.mocked(knowledge.search).mockRejectedValueOnce(new Error('offline'))
    const failed = await evaluate('kb', sample, 2, false)
    const paired = { sample, candidates: chunks, before: { recall: 0 }, after: { recall: 1 } }
    const summary = summarize([fallback, failed, paired])
    expect(summary.failed).toBe(1)
    expect(summary.recall).toEqual({ count: 2, original: 0.25, pairedCount: 1, before: 0, after: 1 })
    expect(summary.answerHit.pairedCount).toBe(0)
  })
})
