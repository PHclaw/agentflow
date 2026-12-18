import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, BookOpen, Check, PlayCircle, Sparkles, Users, Workflow } from 'lucide-react'

import { Logo } from '../layout/Logo'

const PROMO_URL =
  'https://github.com/PHclaw/agentflow/releases/download/assets-2026-12-16/agentflow-promo-720p.mp4'

const FEATURES = [
  {
    icon: Users,
    title: '多智能体群聊',
    desc: '自动派活、协作接力，让多个 Agent 一起完成任务',
  },
  {
    icon: Workflow,
    title: '可视化工作流',
    desc: '拖拽节点串起模型、知识检索与输出流程',
  },
  {
    icon: BookOpen,
    title: '知识库 RAG',
    desc: '上传文档即可检索问答，让回答有据可依',
  },
]

/** 登录 / 注册共用的两栏外壳：左侧品牌介绍，右侧表单。 */
export function AuthShell({ children }: { children: ReactNode }) {
  return (
    <div className="grid min-h-screen bg-slate-50 dark:bg-slate-950 lg:grid-cols-[1.05fr_0.95fr]">
      <section className="relative hidden overflow-y-auto border-r border-slate-200/70 bg-gradient-to-br from-indigo-50 via-white to-cyan-50 dark:border-slate-800 dark:from-slate-900 dark:via-slate-950 dark:to-slate-900 lg:sticky lg:top-0 lg:flex lg:h-screen">
        <div className="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden="true">
          <div className="absolute -left-24 -top-24 h-80 w-80 rounded-full bg-brand-300/30 blur-3xl dark:bg-brand-700/20" />
          <div className="absolute -bottom-28 -right-20 h-96 w-96 rounded-full bg-cyan-300/25 blur-3xl dark:bg-cyan-800/15" />
          <div className="absolute inset-0 bg-[linear-gradient(to_right,rgba(99,102,241,0.05)_1px,transparent_1px),linear-gradient(to_bottom,rgba(99,102,241,0.05)_1px,transparent_1px)] bg-[size:36px_36px] [mask-image:linear-gradient(to_bottom,black,transparent_85%)]" />
        </div>

        <div className="relative z-10 mx-auto flex w-full max-w-2xl flex-col justify-between px-10 py-8 xl:px-16 xl:py-10">
          <Link to="/" className="inline-flex items-center self-start">
            <Logo size="lg" tone="light" />
          </Link>

          <div className="my-5 space-y-4">
            <div className="space-y-3">
              <span className="inline-flex items-center gap-2 rounded-full border border-brand-200/80 bg-white/70 px-3 py-1 text-xs font-medium text-brand-700 shadow-sm backdrop-blur dark:border-brand-800 dark:bg-slate-900/70 dark:text-brand-300">
                <Sparkles className="h-3.5 w-3.5" />
                零代码 AI Agent 工作台
              </span>
              <h2 className="max-w-xl text-3xl font-bold leading-tight text-slate-900 dark:text-white">
                把 AI 从聊天框，
                <br />
                变成能接活的团队
              </h2>
              <p className="max-w-lg text-sm leading-relaxed text-slate-600 dark:text-slate-400">
                用自然语言创建 Agent，用群聊协作、工作流编排和知识库 RAG，
                把重复工作交给一支真正能执行的 AI 团队。
              </p>
            </div>

            <div className="grid gap-2">
              {FEATURES.map(({ icon: Icon, title, desc }) => (
                <div
                  key={title}
                  className="flex items-start gap-3 rounded-xl border border-white/80 bg-white/65 p-2.5 shadow-sm backdrop-blur dark:border-slate-800 dark:bg-slate-900/60"
                >
                  <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600 dark:bg-brand-950/60 dark:text-brand-300">
                    <Icon className="h-4 w-4" />
                  </div>
                  <div className="min-w-0">
                    <p className="text-xs font-semibold text-slate-900 dark:text-slate-100">{title}</p>
                    <p className="mt-0.5 text-[11px] leading-relaxed text-slate-500 dark:text-slate-400">{desc}</p>
                  </div>
                </div>
              ))}
            </div>

            <div className="hidden rounded-2xl border border-white/80 bg-white/80 p-3 shadow-[0_24px_60px_-30px_rgba(79,70,229,0.45)] backdrop-blur dark:border-slate-800 dark:bg-slate-900/75 [@media(min-height:860px)]:block">
              <div className="flex items-center justify-between border-b border-slate-100 pb-2 dark:border-slate-800">
                <div className="flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-rose-400" />
                  <span className="h-2 w-2 rounded-full bg-amber-400" />
                  <span className="h-2 w-2 rounded-full bg-emerald-400" />
                </div>
                <span className="text-[10px] tracking-wide text-slate-400">agentflow / workspace</span>
              </div>
              <div className="mt-3 grid gap-3 sm:grid-cols-[1.15fr_0.85fr]">
                <div className="rounded-xl bg-slate-50/90 p-3 dark:bg-slate-950/50">
                  <div className="flex items-center justify-between">
                    <p className="text-[11px] font-semibold text-slate-700 dark:text-slate-200">AI 客服上线小组</p>
                    <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[9px] font-medium text-emerald-600 dark:bg-emerald-950/60 dark:text-emerald-300">协作中</span>
                  </div>
                  <div className="mt-3 space-y-2">
                    <div className="ml-auto max-w-[88%] rounded-lg rounded-br-sm bg-brand-600 px-2.5 py-1 text-[10px] text-white">
                      做一份上线方案，包含画像、竞品和文案
                    </div>
                    <div className="max-w-[92%] rounded-lg rounded-bl-sm bg-white px-2.5 py-1 text-[10px] text-slate-600 shadow-sm dark:bg-slate-800 dark:text-slate-300">
                      <span className="font-medium text-brand-600 dark:text-brand-300">产品策划</span> 接下了任务
                    </div>
                    <div className="max-w-[92%] rounded-lg rounded-bl-sm bg-white px-2.5 py-1 text-[10px] text-slate-600 shadow-sm dark:bg-slate-800 dark:text-slate-300">
                      <span className="font-medium text-brand-600 dark:text-brand-300">技术顾问</span> 补充了接口方案
                    </div>
                  </div>
                </div>
                <div className="flex flex-col rounded-xl bg-slate-50/90 p-3 dark:bg-slate-950/50">
                  <p className="text-[11px] font-semibold text-slate-700 dark:text-slate-200">工作流</p>
                  <div className="mt-3 flex flex-1 flex-col justify-center gap-2">
                    {['消息触发', '知识检索', 'LLM 生成', '发送结果'].map((node, index) => (
                      <div key={node} className="relative flex items-center gap-2">
                        {index > 0 && (
                          <span className="absolute left-[9px] -top-2 h-2 w-px bg-brand-200 dark:bg-brand-800" aria-hidden="true" />
                        )}
                        <span className="h-[18px] w-[18px] shrink-0 rounded-full border-2 border-brand-500 bg-white dark:bg-slate-900" />
                        <span className="truncate text-[10px] text-slate-600 dark:text-slate-300">{node}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-slate-500 dark:text-slate-400">
            <a
              href={PROMO_URL}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white/75 px-3.5 py-2 font-medium text-slate-700 shadow-sm transition-colors hover:border-brand-300 hover:text-brand-700 dark:border-slate-800 dark:bg-slate-900/70 dark:text-slate-200 dark:hover:border-brand-700 dark:hover:text-brand-300"
            >
              <PlayCircle className="h-4 w-4 text-brand-600 dark:text-brand-300" />
              观看 1 分钟宣传片
            </a>
            <span>开源 · 可私有化部署 · 支持 OpenAI 兼容模型</span>
          </div>
        </div>
      </section>

      <main className="flex min-h-screen items-center justify-center p-4 sm:p-8">
        <div className="w-full max-w-md">
          <div className="mb-8 text-center lg:hidden">
            <Link to="/" className="inline-block">
              <Logo size="lg" />
            </Link>
          </div>
          {children}
        </div>
      </main>
    </div>
  )
}
