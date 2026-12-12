import React, { useId } from 'react'
import { cn } from '../../lib/utils'

/**
 * Ids that tie a form control to its label, error and hint.
 *
 * A caller-supplied `id` wins over the generated one, so a page that renders
 * its own `<label htmlFor>` can still point at the control. `describedBy`
 * lists the message that is shown (the error replaces the hint), followed by
 * any `aria-describedby` ids the caller passed in.
 */
function useFieldIds({
  id,
  error,
  hint,
  describedBy,
}: {
  id?: string
  error?: string
  hint?: string
  describedBy?: string
}) {
  const generatedId = useId()
  const errorId = `${generatedId}-error`
  const hintId = `${generatedId}-hint`
  const messageId = error ? errorId : hint ? hintId : undefined
  return {
    controlId: id || generatedId,
    errorId,
    hintId,
    describedBy: [messageId, describedBy].filter(Boolean).join(' ') || undefined,
  }
}

interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string
  error?: string
  hint?: string
  leftIcon?: React.ReactNode
  rightIcon?: React.ReactNode
}

export const Input = React.forwardRef<HTMLInputElement, InputProps>(
  (
    { className, label, error, hint, leftIcon, rightIcon, id, 'aria-describedby': describedBy, ...props },
    ref
  ) => {
    const field = useFieldIds({ id, error, hint, describedBy })
    return (
      <div className="space-y-1.5">
        {label && (
          <label htmlFor={field.controlId} className="block text-sm font-medium text-slate-700">
            {label}
            {props.required && <span className="text-red-500 ml-1" aria-hidden="true">*</span>}
          </label>
        )}
        <div className="relative">
          {leftIcon && (
            <div className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400">
              {leftIcon}
            </div>
          )}
          <input
            ref={ref}
            id={field.controlId}
            aria-invalid={error ? true : undefined}
            aria-describedby={field.describedBy}
            className={cn(
              'w-full px-4 py-2.5 bg-white border border-slate-200 rounded-lg',
              'text-slate-900 placeholder:text-slate-400',
              'transition-all duration-200',
              'focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-brand-500',
              'disabled:bg-slate-50 disabled:text-slate-500 disabled:cursor-not-allowed',
              leftIcon && 'pl-10',
              rightIcon && 'pr-10',
              error && 'border-red-500 focus:ring-red-500 focus:border-red-500',
              className
            )}
            {...props}
          />
          {rightIcon && (
            <div className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400">
              {rightIcon}
            </div>
          )}
        </div>
        {error && <p id={field.errorId} className="text-sm text-red-500">{error}</p>}
        {hint && !error && <p id={field.hintId} className="text-sm text-slate-500">{hint}</p>}
      </div>
    )
  }
)

Input.displayName = 'Input'

interface TextareaProps extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: string
  error?: string
  hint?: string
}

export const Textarea = React.forwardRef<HTMLTextAreaElement, TextareaProps>(
  ({ className, label, error, hint, id, 'aria-describedby': describedBy, ...props }, ref) => {
    const field = useFieldIds({ id, error, hint, describedBy })
    return (
      <div className="space-y-1.5">
        {label && (
          <label htmlFor={field.controlId} className="block text-sm font-medium text-slate-700">
            {label}
            {props.required && <span className="text-red-500 ml-1" aria-hidden="true">*</span>}
          </label>
        )}
        <textarea
          ref={ref}
          id={field.controlId}
          aria-invalid={error ? true : undefined}
          aria-describedby={field.describedBy}
          className={cn(
            'w-full px-4 py-2.5 bg-white border border-slate-200 rounded-lg',
            'text-slate-900 placeholder:text-slate-400',
            'transition-all duration-200 resize-none',
            'focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-brand-500',
            'disabled:bg-slate-50 disabled:text-slate-500 disabled:cursor-not-allowed',
            error && 'border-red-500 focus:ring-red-500 focus:border-red-500',
            className
          )}
          {...props}
        />
        {error && <p id={field.errorId} className="text-sm text-red-500">{error}</p>}
        {hint && !error && <p id={field.hintId} className="text-sm text-slate-500">{hint}</p>}
      </div>
    )
  }
)

Textarea.displayName = 'Textarea'

interface SelectOption {
  value: string
  label: string
}

interface SelectProps extends Omit<React.SelectHTMLAttributes<HTMLSelectElement>, 'children'> {
  label?: string
  error?: string
  hint?: string
  options: SelectOption[]
  placeholder?: string
}

export const Select = React.forwardRef<HTMLSelectElement, SelectProps>(
  (
    { className, label, error, hint, options, placeholder, id, 'aria-describedby': describedBy, ...props },
    ref
  ) => {
    const field = useFieldIds({ id, error, hint, describedBy })
    return (
      <div className="space-y-1.5">
        {label && (
          <label htmlFor={field.controlId} className="block text-sm font-medium text-slate-700">
            {label}
            {props.required && <span className="text-red-500 ml-1" aria-hidden="true">*</span>}
          </label>
        )}
        <select
          ref={ref}
          id={field.controlId}
          aria-invalid={error ? true : undefined}
          aria-describedby={field.describedBy}
          className={cn(
            'w-full px-4 py-2.5 bg-white border border-slate-200 rounded-lg',
            'text-slate-900',
            'transition-all duration-200',
            'focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-brand-500',
            'disabled:bg-slate-50 disabled:text-slate-500 disabled:cursor-not-allowed',
            error && 'border-red-500 focus:ring-red-500 focus:border-red-500',
            !props.value && 'text-slate-400',
            className
          )}
          {...props}
        >
          {placeholder && (
            <option value="" disabled>
              {placeholder}
            </option>
          )}
          {options.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>
        {error && <p id={field.errorId} className="text-sm text-red-500">{error}</p>}
        {hint && !error && <p id={field.hintId} className="text-sm text-slate-500">{hint}</p>}
      </div>
    )
  }
)

Select.displayName = 'Select'
