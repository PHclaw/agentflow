import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, BookOpen, Check, Play, Sparkles, Users, Workflow } from 'lucide-react'

const CAPABILITIES = [
  {
    id: 'group',
    label: '群聊协作',
    title: '多智能体群聊',
    shortTitle: '智能体群聊',
    tag: '最受欢迎',
    icon: Users,
    color: 'from-brand-500 to-violet-600',
    desc: '一句话发起任务，系统自动判断谁来接。成员之间可以协作接力，没人能做时按需补位。',
    bullets: ['自动派活与 @ 指定成员', '协作接力 / 工作模式', '共享文件与引用回复'],
    href: '/register',
    cta: '立即体验',
  },
  {
    id: 'workflow',
    label: '工作流',
    title: '可视化工作流',
    shortTitle: '工作流编排',
    tag: '拖拽搭建',
    icon: Workflow,
    color: 'from-cyan-500 to-blue-600',
    desc: '把消息触发、知识检索、模型生成和输出节点串成可复用流程，从模板开始最快。',
    bullets: ['6 类节点自由编排', '一键套用行业模板', '支持导入与导出'],
    href: '/templates',
    cta: '浏览模板',
  },
  {
    id: 'knowledge',
    label: '知识库',
    title: '知识库 RAG',
    shortTitle: '知识库 RAG',
    tag: '有据可依',
    icon: BookOpen,
    color: 'from-emerald-500 to-teal-600',
    desc: '上传文档自动切分入库，回答时检索相关片段并引用来源，让结果不再凭空编造。',
    bullets: ['PDF / Word / Markdown', '语义检索与引用', '独立嵌入模型配置'],
    href: '/register',
    cta: '免费开始',
  },
]

const HIGHLIGHTS = ['无需写代码', '多模型接入', '私有化部署', 'OpenAI 兼容']

export function HeroSection() {
  const [activeId, setActiveId] = useState(CAPABILITIES[0].id)
  const active = CAPABILITIES.find((item) => item.id === activeId) ?? CAPABILITIES[0]
  const ActiveIcon = active.icon

  return (
    <section className="relative overflow-hidden bg-[#070912] pb-16 pt-28 text-white lg:pb-24 lg:pt-36">
      {/* 深色电影感背景 */}
      <div className="pointer-events-none absolute inset-0" aria-hidden="true">
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top_left,_rgba(79,70,229,0.38),_transparent_52%),radial-gradient(ellipse_at_bottom_right,_rgba(6,182,212,0.2),_transparent_48%)]" />
        <div className="absolute left-[8%] top-[-18%] h-[560px] w-[560px] rounded-full bg-brand-500/25 blur-[120px]" />
        <div className="absolute bottom-[-28%] right-[2%] h-[520px] w-[520px] rounded-full bg-cyan-400/10 blur-[120px]" />
        <div className="absolute inset-0 bg-[linear-gradient(to_right,rgba(255,255,255,0.045)_1px,transparent_1px),linear-gradient(to_bottom,rgba(255,255,255,0.045)_1px,transparent_1px)] bg-[size:42px_42px] [mask-image:radial-gradient(ellipse_at_center,black,transparent_78%)]" />
        <div className="absolute inset-x-0 bottom-0 h-40 bg-gradient-to-t from-[#070912] to-transparent" />
      </div>

      <div className="relative mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 items-center gap-12 lg:grid-cols-[1.05fr_0.95fr] lg:gap-16">
          {/* 左侧：主标题与 CTA */}
          <div className="min-w-0">
            <div className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.06] px-3 py-1.5 text-xs font-medium text-slate-300 backdrop-blur">
              <span className="relative flex h-1.5 w-1.5">
                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75" />
                <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-emerald-400" />
              </span>
              AgentFlow v2.0 已发布 · 多智能体协作
            </div>

            <h1 className="mt-6 text-4xl font-black leading-[1.08] tracking-tight sm:text-5xl xl:text-6xl">
              把任务交给
              <span className="mt-1 block bg-gradient-to-r from-white via-indigo-100 to-cyan-200 bg-clip-text text-transparent">
                你的 AI 团队
              </span>
            </h1>

            <p className="mt-6 max-w-xl text-base leading-relaxed text-slate-300 sm:text-lg">
              从一句话触发，到路由派活、知识检索、工具调用和结果交付。
              AgentFlow 把 AI 从聊天框，变成一支真正能接活的团队。
            </p>

            <div className="mt-8 flex flex-col gap-3 sm:flex-row">
              <Link
                to="/register"
                viewTransition
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-white px-5 py-3 text-sm font-semibold text-slate-950 shadow-xl shadow-black/30 transition-all hover:-translate-y-0.5 hover:bg-slate-100"
              >
                免费开始
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                to="/templates"
                viewTransition
                className="inline-flex items-center justify-center gap-2 rounded-xl border border-white/15 bg-white/[0.05] px-5 py-3 text-sm font-semibold text-white backdrop-blur transition-colors hover:bg-white/10"
              >
                <Play className="h-4 w-4" />
                浏览模板
              </Link>
            </div>

            <div className="mt-8 flex flex-wrap gap-x-5 gap-y-2 text-xs text-slate-400">
              {HIGHLIGHTS.map((item) => (
                <span key={item} className="inline-flex items-center gap-1.5">
                  <Check className="h-3.5 w-3.5 text-emerald-400" />
                  {item}
                </span>
              ))}
            </div>
          </div>

          {/* 右侧：能力中心面板 */}
          <div className="relative min-w-0">
            <div
              className="absolute -inset-5 rounded-[36px] bg-gradient-to-br from-brand-500/30 via-cyan-400/10 to-transparent blur-3xl"
              aria-hidden="true"
            />
            <div className="relative rounded-[28px] border border-white/15 bg-white p-3 text-slate-900 shadow-2xl shadow-black/50">
              <div className="flex items-center justify-between px-2 py-2">
                <div className="flex items-center gap-2 text-sm font-bold">
                  <span className="grid h-7 w-7 place-items-center rounded-xl bg-slate-950 text-white">
                    <Sparkles className="h-4 w-4" />
                  </span>
                  AgentFlow 能力中心
                </div>
                <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-emerald-600">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                  全部可用
                </span>
              </div>

              {/* 能力切换 */}
              <div className="mt-1 grid grid-cols-3 gap-1 rounded-2xl bg-slate-100 p-1">
                {CAPABILITIES.map((item) => {
                  const Icon = item.icon
                  const selected = item.id === active.id
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => setActiveId(item.id)}
                      aria-pressed={selected}
                      className={`inline-flex items-center justify-center gap-1.5 rounded-xl px-2 py-2 text-xs font-medium transition-all ${
                        selected
                          ? 'bg-white text-slate-900 shadow-sm'
                          : 'text-slate-500 hover:text-slate-800'
                      }`}
                    >
                      <Icon className="h-3.5 w-3.5" />
                      {item.label}
                    </button>
                  )
                })}
              </div>

              {/* 当前能力 */}
              <div className="mt-3 rounded-2xl border border-slate-200 bg-white p-5">
                <div className="flex items-start gap-4">
                  <div
                    className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br ${active.color} text-white shadow-lg`}
                  >
                    <ActiveIcon className="h-5 w-5" />
                  </div>
                  <div className="min-w-0">
                    <span className="inline-flex rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-500">
                      {active.tag}
                    </span>
                    <h2 className="mt-1 text-xl font-bold text-slate-900">{active.title}</h2>
                  </div>
                </div>

                <p className="mt-4 text-sm leading-relaxed text-slate-600">{active.desc}</p>

                <ul className="mt-4 grid gap-2 sm:grid-cols-2">
                  {active.bullets.map((bullet) => (
                    <li key={bullet} className="flex items-start gap-2 text-xs text-slate-600">
                      <span className="mt-0.5 grid h-4 w-4 shrink-0 place-items-center rounded-full bg-brand-50 text-brand-600">
                        <Check className="h-2.5 w-2.5" strokeWidth={3} />
                      </span>
                      {bullet}
                    </li>
                  ))}
                </ul>

                <div className="mt-5 flex items-center justify-between border-t border-slate-100 pt-4">
                  <span className="text-[11px] text-slate-400">开箱即用 · 可自由组合</span>
                  <Link
                    to={active.href}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-slate-950 px-3.5 py-2 text-xs font-semibold text-white transition-colors hover:bg-brand-600"
                  >
                    {active.cta}
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </div>

              {/* 其余能力列表 */}
              <div className="mt-2 space-y-1">
                {CAPABILITIES.filter((item) => item.id !== active.id).map((item) => {
                  const Icon = item.icon
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => setActiveId(item.id)}
                      className="flex w-full items-center gap-3 rounded-xl border border-transparent p-2.5 text-left transition-colors hover:border-slate-200 hover:bg-slate-50"
                    >
                      <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-slate-100 text-slate-700">
                        <Icon className="h-4 w-4" />
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="block text-xs font-semibold text-slate-800">
                          {item.shortTitle}
                        </span>
                        <span className="block truncate text-[11px] text-slate-500">
                          {item.desc}
                        </span>
                      </span>
                      <span className="shrink-0 text-[11px] font-medium text-brand-600">
                        查看
                      </span>
                    </button>
                  )
                })}
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}
