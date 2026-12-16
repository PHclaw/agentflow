import React from 'react'
import { cn } from '../../lib/utils'

interface TabsProps {
  tabs: { id: string; label: string; icon?: React.ReactNode }[]
  activeTab: string
  onChange: (tabId: string) => void
  className?: string
}

export function Tabs({ tabs, activeTab, onChange, className }: TabsProps) {
  const handleKeyDown = (e: React.KeyboardEvent<HTMLButtonElement>, index: number) => {
    const last = tabs.length - 1
    let next: number | null = null
    if (e.key === 'ArrowRight') next = index === last ? 0 : index + 1
    else if (e.key === 'ArrowLeft') next = index === 0 ? last : index - 1
    else if (e.key === 'Home') next = 0
    else if (e.key === 'End') next = last
    if (next === null) return
    e.preventDefault()
    onChange(tabs[next].id)
    // 焦点跟随选中项（roving tabindex）
    const buttons = e.currentTarget.parentElement?.querySelectorAll<HTMLButtonElement>('[role="tab"]')
    buttons?.[next]?.focus()
  }

  return (
    <div role="tablist" className={cn('flex gap-1 p-1 bg-slate-100 rounded-xl', className)}>
      {tabs.map((tab, index) => {
        const selected = activeTab === tab.id
        return (
          <button
            key={tab.id}
            role="tab"
            id={`tab-${tab.id}`}
            aria-selected={selected}
            aria-controls={`tabpanel-${tab.id}`}
            tabIndex={selected ? 0 : -1}
            onClick={() => onChange(tab.id)}
            onKeyDown={(e) => handleKeyDown(e, index)}
            className={cn(
              'flex items-center gap-2 px-4 py-2 text-sm font-medium rounded-lg transition-all duration-200',
              selected
                ? 'bg-white text-slate-900 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            )}
          >
            {tab.icon && <span className="w-4 h-4">{tab.icon}</span>}
            {tab.label}
          </button>
        )
      })}
    </div>
  )
}

interface TabPanelProps {
  children: React.ReactNode
  className?: string
  value?: string
  id?: string
}

export function TabPanel({ children, className, value, id }: TabPanelProps) {
  // 同时给定 value 与 id 时，仅在对应 tab 选中时渲染
  if (value !== undefined && id !== undefined && value !== id) return null
  return (
    <div
      role="tabpanel"
      id={id ? `tabpanel-${id}` : undefined}
      aria-labelledby={id ? `tab-${id}` : undefined}
      className={className}
    >
      {children}
    </div>
  )
}
