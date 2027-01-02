import { useEffect, useRef, useState } from 'react'
import { Download, Search } from 'lucide-react'
import { downloadBlob } from '../../lib/download'
import { evaluate, parseSamples, summarize, type Result, type Sample } from '../../lib/retrievalEvaluation'
import { Button } from '../ui/Button'
import { Card } from '../ui/Card'

const example = [
  { question: '基地几点开放？', answer: '上午九点' },
  { question: '如何预约会议室？', relevant_chunk_ids: ['7:0', '7:2'] },
]
const percent = (n?: number | null) => n == null ? '—' : (100 * n).toFixed(1) + '%'

function Details({ row, k }: { row: Result; k: number }) {
  const [reranked, setReranked] = useState(true)
  const showAfter = !!row.after && reranked
  const list = showAfter
    ? [...row.candidates].sort((a, b) => a.rerank_rank! - b.rerank_rank!)
    : row.candidates

  return (
    <div className="mt-3 space-y-2">
      {row.error && <p role="alert" className="text-red-500">{row.error}</p>}
      {row.warning && <p className="text-amber-600 dark:text-amber-400">{row.warning}</p>}
      {!row.error && !list.length && <p>没有找到相关内容</p>}
      {row.sample.relevant_chunk_ids && (
        <p className="break-words">标注片段 · {row.sample.relevant_chunk_ids.join('、')}</p>
      )}
      {row.sample.answer && <p className="break-words">参考答案 · {row.sample.answer}</p>}
      {list.some(c => !c.chunk_id) && (
        <p className="text-amber-600">旧索引缺少片段 ID，涉及这些片段的 Recall 暂不计算。请重建索引。</p>
      )}
      {row.after && list.length > 0 && (
        <div className="flex gap-2 items-center flex-wrap">
          {[false, true].map(after => (
            <Button key={String(after)} size="xs" variant={after === showAfter ? 'primary' : 'outline'}
              aria-pressed={after === showAfter} onClick={() => setReranked(after)}>
              {after ? '重排后' : '重排前'}
            </Button>
          ))}
          <span className="text-xs">从 {list.length} 个候选中展示前 {k} 个</span>
        </div>
      )}
      {list.slice(0, k).map(c => (
        <div key={c.rank} className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
            <strong className="text-brand-600 dark:text-brand-400">
              #{c.rank}{c.rerank_rank && ` → #${c.rerank_rank}`}
            </strong>
            <span className="break-all">{c.filename}</span>
            {c.chunk_id && <code>ID {c.chunk_id}</code>}
            <span>相关度 {c.score.toFixed(3)}</span>
            {c.rerank_score != null && <span>重排分 {c.rerank_score.toFixed(3)}</span>}
          </div>
          <p className="mt-2 whitespace-pre-wrap break-words text-slate-800 dark:text-slate-200">{c.content}</p>
        </div>
      ))}
    </div>
  )
}

function Summary({ rows, k }: { rows: Result[]; k: number }) {
  const { recall, answerHit, failed } = summarize(rows)
  return (
    <div className="mt-3">
      <p className="text-xs">共 {rows.length} 题，检索失败 {failed} 题。失败项不计入均值，前后对比只统计可配对的题目。</p>
      <div className="grid gap-2 sm:grid-cols-2 my-3">
        {[recall, answerHit].map((metric, i) => (
          <div key={i} className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800">
            <p>{i === 0 ? 'Recall' : '答案文本命中率'}@{k} · {metric.count} 题</p>
            <strong className="block text-lg text-slate-900 dark:text-white">
              {percent(metric.original)}
              {metric.pairedCount > 0 && metric.pairedCount === metric.count && (
                <span className="text-brand-600 dark:text-brand-400"> → {percent(metric.after)}</span>
              )}
            </strong>
            {metric.pairedCount > 0 && metric.pairedCount < metric.count ? (
              <p className="text-xs">可配对的 {metric.pairedCount} 题 · {percent(metric.before)} → {percent(metric.after)}</p>
            ) : (
              <p className="text-xs">{metric.pairedCount ? '重排前 → 重排后' : '原始检索'}</p>
            )}
          </div>
        ))}
      </div>
      {rows.map((row, i) => (
        <details key={i} className="border-t border-slate-200 py-3 dark:border-slate-700">
          <summary className="cursor-pointer break-words">
            {i + 1}. {row.sample.question}
            <span className="block mt-1 text-xs">
              {row.error ? '检索失败 · ' : row.warning ? '重排不可用 · ' : ''}
              {row.sample.relevant_chunk_ids && `Recall@${k} ${percent(row.before?.recall)} `}
              {row.after && row.sample.relevant_chunk_ids && `→ ${percent(row.after.recall)} `}
              {row.sample.answer && `文本命中 ${percent(row.before?.answerHit)}`}
              {row.after && row.sample.answer && ` → ${percent(row.after.answerHit)}`}
            </span>
          </summary>
          <Details row={row} k={k} />
        </details>
      ))}
    </div>
  )
}

export default function RetrievalTest({ kbId }: { kbId: string }) {
  const [batch, setBatch] = useState(false)
  const [question, setQuestion] = useState('')
  const [samples, setSamples] = useState<Sample[]>([])
  const [k, setK] = useState(5)
  const [compare, setCompare] = useState(false)
  const [rows, setRows] = useState<Result[]>([])
  const [progress, setProgress] = useState('')
  const [error, setError] = useState('')
  const generation = useRef(0)
  useEffect(() => () => { generation.current++ }, [])

  function reset() {
    setRows([])
    setError('')
  }

  async function upload(file?: File) {
    reset()
    setSamples([])
    if (!file) return
    try {
      if (file.size > 1024 * 1024) throw new Error('文件过大，请上传 1 MB 以内的 JSON')
      setProgress('读取问答集…')
      setSamples(parseSamples(await file.text()))
    } catch (e) {
      setError(e instanceof SyntaxError ? 'JSON 格式有误，请参考示例' : (e as Error).message)
    } finally {
      setProgress('')
    }
  }

  async function run() {
    reset()
    const id = ++generation.current
    const items = batch ? samples : [{ question: question.trim() }]
    const results: Result[] = []
    for (const sample of items) {
      setProgress(batch ? `评估中 ${results.length + 1} / ${items.length}` : '检索中…')
      results.push(await evaluate(kbId, sample, k, compare))
      if (generation.current !== id) return
    }
    setRows(results)
    setProgress('')
  }

  async function save(name: string, data: unknown) {
    try {
      await downloadBlob(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }), name)
    } catch {
      setError('文件下载失败，请重试')
    }
  }

  return (
    <Card className="mb-6 p-4 text-sm text-slate-600 dark:text-slate-300">
      <fieldset disabled={!!progress} className="min-w-0 space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="font-semibold text-slate-900 dark:text-white mr-auto">检索测试</h3>
          {[false, true].map(mode => (
            <Button key={String(mode)} size="sm" aria-pressed={mode === batch}
              variant={mode === batch ? 'secondary' : 'ghost'} onClick={() => { if (mode !== batch) { reset(); setSamples([]); setBatch(mode) } }}>
              {mode ? '批量评估' : '单条检索'}
            </Button>
          ))}
        </div>
        {batch ? (
          <div className="space-y-2">
            <p className="text-xs leading-5">
              上传 JSON 数组，最多 50 题。按标注片段 ID 计算 Recall，参考答案按片段内的连续文本匹配。
              <button className="text-brand-600 underline" onClick={() => save('questions.json', example)}>下载示例</button>
            </p>
            <input className="w-full text-xs file:mr-2 file:cursor-pointer file:rounded-lg file:border-0 file:bg-slate-100 file:px-3 file:py-2 file:text-slate-700 dark:file:bg-slate-800 dark:file:text-slate-200"
              type="file" aria-label="上传问答集" accept=".json,application/json"
              onChange={e => upload(e.target.files?.[0])} />
            {!!samples.length && <p>已读取 {samples.length} 题</p>}
          </div>
        ) : (
          <input aria-label="检索问题" placeholder="输入问题，查看知识库命中的片段" value={question}
            onChange={e => { reset(); setQuestion(e.target.value) }}
            onKeyDown={e => { if (e.key === 'Enter' && !e.nativeEvent.isComposing && question.trim()) run() }}
            className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 dark:bg-slate-800" />
        )}
        <div className="flex flex-wrap items-center gap-3">
          <label>前
            <select className="mx-1 rounded border border-slate-200 px-2 py-1 dark:border-slate-700 dark:bg-slate-800"
              value={k} aria-label="Top K" onChange={e => { reset(); setK(Number(e.target.value)) }}>
              {[1, 3, 5, 10].map(n => <option key={n}>{n}</option>)}
            </select>条
          </label>
          <label className="flex items-center gap-1.5 mr-auto">
            <input type="checkbox" checked={compare} onChange={e => { reset(); setCompare(e.target.checked) }} />
            对比重排
          </label>
          {batch && rows.length > 0 && (
            <Button size="sm" variant="outline" leftIcon={<Download className="h-4 w-4" />}
              onClick={() => save('retrieval-results.json', { kbId, k, compare, summary: summarize(rows), rows })}>
              导出 JSON
            </Button>
          )}
          <Button size="sm" disabled={batch ? !samples.length : !question.trim()} onClick={run}
            loading={!!progress} leftIcon={<Search className="h-4 w-4" />}>
            {progress || (batch ? '开始评估' : '检索')}
          </Button>
        </div>
      </fieldset>
      {error && <p className="mt-2 text-red-500" role="alert">{error}</p>}
      {rows.length > 0 && (batch ? <Summary rows={rows} k={k} /> : <Details row={rows[0]} k={k} />)}
    </Card>
  )
}
