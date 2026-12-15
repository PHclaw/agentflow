import React, { useState, useRef, useEffect, useId } from 'react'
import { cn } from '../../lib/utils'
import { ChevronDown } from 'lucide-react'

interface DropdownItem {
  label: string
  value: string
  icon?: React.ReactNode
  disabled?: boolean
  danger?: boolean
}

interface DropdownProps {
  trigger: React.ReactNode
  items: DropdownItem[]
  onSelect: (value: string) => void
  align?: 'left' | 'right'
  className?: string
}

export function Dropdown({
  trigger,
  items,
  onSelect,
  align = 'left',
  className,
}: DropdownProps) {
  const [isOpen, setIsOpen] = useState(false)
  const dropdownRef = useRef<HTMLDivElement>(null)
  const triggerRef = useRef<HTMLButtonElement>(null)
  const menuRef = useRef<HTMLDivElement>(null)
  const pendingFocusRef = useRef<'first' | 'last' | null>(null)

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setIsOpen(false)
      }
    }

    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  useEffect(() => {
    if (!isOpen) return

    const handleEscape = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return
      e.preventDefault()
      e.stopPropagation()
      setIsOpen(false)
      triggerRef.current?.focus()
    }

    document.addEventListener('keydown', handleEscape)
    return () => document.removeEventListener('keydown', handleEscape)
  }, [isOpen])

  const getMenuItems = (): HTMLElement[] => {
    if (!menuRef.current) return []
    return Array.from(
      menuRef.current.querySelectorAll<HTMLElement>('[role="menuitem"]:not([disabled])')
    )
  }

  useEffect(() => {
    if (!isOpen || !pendingFocusRef.current) return
    const pending = pendingFocusRef.current
    pendingFocusRef.current = null
    const menuItems = getMenuItems()
    if (menuItems.length === 0) return
    const target = pending === 'last' ? menuItems[menuItems.length - 1] : menuItems[0]
    target.focus()
  }, [isOpen])

  const handleTriggerKeyDown = (e: React.KeyboardEvent) => {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return
    e.preventDefault()
    const first = e.key === 'ArrowDown'
    if (isOpen) {
      const menuItems = getMenuItems()
      if (menuItems.length === 0) return
      const target = first ? menuItems[0] : menuItems[menuItems.length - 1]
      target.focus()
    } else {
      pendingFocusRef.current = first ? 'first' : 'last'
      setIsOpen(true)
    }
  }

  const handleMenuKeyDown = (e: React.KeyboardEvent) => {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return
    e.preventDefault()
    const menuItems = getMenuItems()
    if (menuItems.length === 0) return

    const target = e.target as HTMLElement
    const currentItem =
      target && typeof target.closest === 'function'
        ? (target.closest('[role="menuitem"]') as HTMLElement | null)
        : null
    const currentIndex = currentItem ? menuItems.indexOf(currentItem) : -1

    let nextIndex: number
    if (e.key === 'ArrowDown') {
      nextIndex = currentIndex === -1 ? 0 : (currentIndex + 1) % menuItems.length
    } else {
      nextIndex =
        currentIndex === -1
          ? menuItems.length - 1
          : (currentIndex - 1 + menuItems.length) % menuItems.length
    }
    menuItems[nextIndex].focus()
  }

  return (
    <div ref={dropdownRef} className={cn('relative', className)}>
      <button
        ref={triggerRef}
        type="button"
        aria-haspopup="menu"
        aria-expanded={isOpen}
        onClick={() => setIsOpen(!isOpen)}
        onKeyDown={handleTriggerKeyDown}
      >
        {trigger}
      </button>

      {isOpen && (
        <div
          ref={menuRef}
          role="menu"
          onKeyDown={handleMenuKeyDown}
          className={cn(
            'absolute z-50 mt-2 w-56 bg-white rounded-xl border border-slate-200 shadow-xl',
            'py-1 animate-fade-in',
            align === 'right' ? 'right-0' : 'left-0'
          )}
        >
          {items.map((item, index) => (
            <button
              key={item.value}
              role="menuitem"
              onClick={() => {
                if (!item.disabled) {
                  onSelect(item.value)
                  setIsOpen(false)
                }
              }}
              disabled={item.disabled}
              className={cn(
                'w-full flex items-center gap-3 px-4 py-2.5 text-sm text-left',
                'transition-colors',
                item.disabled
                  ? 'text-slate-400 cursor-not-allowed'
                  : item.danger
                  ? 'text-red-600 hover:bg-red-50'
                  : 'text-slate-700 hover:bg-slate-50'
              )}
            >
              {item.icon && <span className="w-4 h-4">{item.icon}</span>}
              <span>{item.label}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

interface SelectDropdownProps {
  value: string
  options: DropdownItem[]
  onChange: (value: string) => void
  placeholder?: string
  className?: string
}

export function SelectDropdown({
  value,
  options,
  onChange,
  placeholder = '选择...',
  className,
}: SelectDropdownProps) {
  const [isOpen, setIsOpen] = useState(false)
  const dropdownRef = useRef<HTMLDivElement>(null)
  const triggerRef = useRef<HTMLButtonElement>(null)
  const listboxRef = useRef<HTMLDivElement>(null)
  const pendingFocusRef = useRef<'selected' | 'first' | 'last' | null>(null)
  const triggerId = useId()
  const listboxId = useId()

  const selectedOption = options.find((opt) => opt.value === value)

  const getEnabledOptions = () => {
    if (!listboxRef.current) return []
    return Array.from(
      listboxRef.current.querySelectorAll<HTMLElement>('[role="option"]:not(:disabled)')
    )
  }

  const focusOption = (position: 'selected' | 'first' | 'last') => {
    const enabled = getEnabledOptions()
    if (enabled.length === 0) return
    const selected = enabled.find(
      (option) => option.getAttribute('aria-selected') === 'true'
    )
    const target =
      position === 'selected'
        ? (selected ?? enabled[0])
        : position === 'last'
          ? enabled[enabled.length - 1]
          : enabled[0]
    target.focus()
  }

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setIsOpen(false)
      }
    }

    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  useEffect(() => {
    if (!isOpen) return

    const handleEscape = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return
      e.preventDefault()
      e.stopPropagation()
      setIsOpen(false)
      triggerRef.current?.focus()
    }

    document.addEventListener('keydown', handleEscape)
    return () => document.removeEventListener('keydown', handleEscape)
  }, [isOpen])

  useEffect(() => {
    if (!isOpen || !pendingFocusRef.current) return
    const pending = pendingFocusRef.current
    pendingFocusRef.current = null
    focusOption(pending)
  }, [isOpen])

  const openWithFocus = (position: 'selected' | 'first' | 'last') => {
    pendingFocusRef.current = position
    setIsOpen(true)
  }

  const handleTriggerKeyDown = (e: React.KeyboardEvent<HTMLButtonElement>) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault()
      const position =
        e.key === 'ArrowDown'
          ? selectedOption
            ? 'selected'
            : 'first'
          : 'last'
      if (isOpen) {
        focusOption(position)
      } else {
        openWithFocus(position)
      }
      return
    }

    if (e.key === 'Home' || e.key === 'End') {
      e.preventDefault()
      const position = e.key === 'Home' ? 'first' : 'last'
      if (isOpen) {
        focusOption(position)
      } else {
        openWithFocus(position)
      }
    }
  }

  const handleListboxKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    if (e.key === 'Tab') {
      setIsOpen(false)
      return
    }

    if (
      e.key !== 'ArrowDown' &&
      e.key !== 'ArrowUp' &&
      e.key !== 'Home' &&
      e.key !== 'End'
    ) {
      return
    }

    e.preventDefault()
    const enabled = getEnabledOptions()
    if (enabled.length === 0) return

    if (e.key === 'Home') {
      enabled[0].focus()
      return
    }
    if (e.key === 'End') {
      enabled[enabled.length - 1].focus()
      return
    }

    const target = e.target as HTMLElement
    const current =
      target && typeof target.closest === 'function'
        ? (target.closest('[role="option"]') as HTMLElement | null)
        : null
    const currentIndex = current ? enabled.indexOf(current) : -1
    let nextIndex: number

    if (e.key === 'ArrowDown') {
      nextIndex = currentIndex === -1 ? 0 : (currentIndex + 1) % enabled.length
    } else {
      nextIndex =
        currentIndex === -1
          ? enabled.length - 1
          : (currentIndex - 1 + enabled.length) % enabled.length
    }
    enabled[nextIndex].focus()
  }

  const selectOption = (option: DropdownItem) => {
    if (option.disabled) return
    onChange(option.value)
    setIsOpen(false)
    triggerRef.current?.focus()
  }

  return (
    <div ref={dropdownRef} className={cn('relative', className)}>
      <button
        ref={triggerRef}
        id={triggerId}
        type="button"
        aria-haspopup="listbox"
        aria-expanded={isOpen}
        aria-controls={isOpen ? listboxId : undefined}
        onClick={() => setIsOpen((open) => !open)}
        onKeyDown={handleTriggerKeyDown}
        className={cn(
          'w-full flex items-center justify-between px-4 py-2.5',
          'bg-white border border-slate-200 rounded-lg',
          'text-left text-sm',
          'transition-all duration-200',
          'focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-brand-500'
        )}
      >
        <span className={selectedOption ? 'text-slate-900' : 'text-slate-400'}>
          {selectedOption?.label || placeholder}
        </span>
        <ChevronDown
          className={cn('w-4 h-4 text-slate-400 transition-transform', isOpen && 'rotate-180')}
        />
      </button>

      {isOpen && (
        <div
          ref={listboxRef}
          id={listboxId}
          role="listbox"
          aria-labelledby={triggerId}
          onKeyDown={handleListboxKeyDown}
          className="absolute z-50 mt-1 w-full bg-white rounded-lg border border-slate-200 shadow-xl py-1 animate-fade-in"
        >
          {options.map((option) => (
            <button
              key={option.value}
              type="button"
              role="option"
              aria-selected={option.value === value}
              aria-disabled={option.disabled || undefined}
              disabled={option.disabled}
              tabIndex={-1}
              onClick={() => selectOption(option)}
              className={cn(
                'w-full flex items-center gap-3 px-4 py-2.5 text-sm text-left',
                'transition-colors',
                option.disabled
                  ? 'text-slate-400 cursor-not-allowed'
                  : option.value === value
                    ? 'bg-brand-50 text-brand-600'
                    : 'text-slate-700 hover:bg-slate-50'
              )}
            >
              {option.icon && <span className="w-4 h-4">{option.icon}</span>}
              <span>{option.label}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
