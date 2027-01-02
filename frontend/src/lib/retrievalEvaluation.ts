import { knowledge } from '../services/api'

export interface Sample {
  question: string
  answer?: string
  relevant_chunk_ids?: string[]
}

export interface Candidate {
  chunk_id: string | null
  filename: string
  content: string
  score: number
  rank: number
  rerank_score?: number
  rerank_rank?: number
}

interface Metrics {
  recall?: number
  answerHit?: number
}

export interface Result {
  sample: Sample
  candidates: Candidate[]
  before?: Metrics
  after?: Metrics
  error?: string
  warning?: string
}

export function parseSamples(text: string): Sample[] {
  const data = JSON.parse(text.replace(/^\uFEFF/, ''))
  if (!Array.isArray(data) || !data.length || data.length > 50) {
    throw new Error('请上传包含 1 至 50 个问题的 JSON 数组')
  }
  return data.map((row, i) => {
    const ids = row?.relevant_chunk_ids
    const answer = row?.answer
    if (typeof row?.question !== 'string' || !row.question.trim()
      || (answer !== undefined && (typeof answer !== 'string' || !answer.trim()))
      || (ids !== undefined && (!Array.isArray(ids) || !ids.length ||
        ids.some((id: unknown) => typeof id !== 'string' || !id.trim())))
      || (!answer && !ids)) {
      throw new Error(`第 ${i + 1} 题需要非空 question，以及 answer 或 relevant_chunk_ids 字符串数组`)
    }
    return {
      question: row.question.trim(),
      answer: answer?.trim(),
      relevant_chunk_ids: ids && [...new Set<string>(ids.map((id: string) => id.trim()))],
    }
  })
}

function normalize(text: string) {
  return text.toLowerCase().trim().replace(/\s+/g, ' ')
}

export function measure(sample: Sample, top: Candidate[]): Metrics {
  const scores: Metrics = {}
  const labels = sample.relevant_chunk_ids
  if (labels?.length && top.every(c => c.chunk_id)) {
    const found = new Set(top.map(c => c.chunk_id))
    scores.recall = labels.filter(id => found.has(id)).length / labels.length
  }
  if (sample.answer) {
    const expected = normalize(sample.answer)
    scores.answerHit = Number(top.some(c => normalize(c.content).includes(expected)))
  }
  return scores
}

export async function evaluate(kbId: string, sample: Sample, k: number, compare: boolean): Promise<Result> {
  const result: Result = { sample, candidates: [] }
  try {
    // 多召回一批候选，给重排将第 K 名以后的片段移入前 K 的机会。
    const data = await knowledge.search(sample.question, [kbId], compare ? 2 * k : k)
    const candidates: Candidate[] = data.results.map((r: Candidate, index: number) => ({
      rank: index + 1, chunk_id: r.chunk_id, filename: r.filename, content: r.content, score: r.score,
    }))
    result.candidates = candidates
    result.before = measure(sample, candidates.slice(0, k))
    if (!compare) return result
    if (!candidates.length) {
      result.after = result.before
      return result
    }

    const ranked = await knowledge.rerank(sample.question, candidates, candidates.length)
    if (ranked.fallback) {
      result.warning = '重排不可用，保留原始检索结果' + (ranked.trace_id ? `（${ranked.trace_id}）` : '')
      return result
    }
    const sorted: Candidate[] = ranked.results
    // 同一文档可能包含重复文本，按此次请求的候选序号关联，不能按正文或文件名关联。
    if (sorted.length !== candidates.length || new Set(sorted.map(c => c.rank)).size !== candidates.length
      || sorted.some(c => !candidates[c.rank - 1] || !Number.isFinite(c.rerank_score))) {
      throw new Error('重排结果与原始候选不匹配')
    }
    sorted.forEach((c, index) => {
      const item = candidates[c.rank - 1]
      item.rerank_rank = index + 1
      item.rerank_score = c.rerank_score
    })
    result.after = measure(sample, sorted.slice(0, k))
  } catch (error) {
    const message = error instanceof Error ? error.message : '请求失败'
    if (result.before) result.warning = '重排失败，' + message
    else result.error = message
  }
  return result
}

export function summarize(rows: Result[]) {
  function metric(key: keyof Metrics) {
    const all = rows.filter(r => r.before?.[key] !== undefined)
    const paired = all.filter(r => r.after?.[key] !== undefined)
    function mean(items: Result[], side: 'before' | 'after') {
      return items.length ? items.reduce((sum, row) => sum + row[side]![key]!, 0) / items.length : null
    }
    // 降级样本仍计入原始指标，前后对比只使用两侧都可计算的同一批题。
    return {
      count: all.length, original: mean(all, 'before'),
      pairedCount: paired.length, before: mean(paired, 'before'), after: mean(paired, 'after'),
    }
  }
  return {
    total: rows.length, failed: rows.filter(r => r.error).length,
    recall: metric('recall'), answerHit: metric('answerHit'),
  }
}
