import { Monitor, Moon, Sun } from 'lucide-react'
import type { Theme } from '../hooks/useTheme'

interface ThemeSelectorProps {
  theme: Theme
  onChange: (theme: Theme) => void
}

const options = [
  { value: 'light', label: 'Light mode', icon: Sun },
  { value: 'dark', label: 'Dark mode', icon: Moon },
  { value: 'system', label: 'System theme', icon: Monitor },
] as const

export function ThemeSelector({
  theme,
  onChange,
}: ThemeSelectorProps) {
  return (
    <div
      className="theme-selector"
      role="group"
      aria-label="Appearance"
    >
      {options.map(({ value, label, icon: Icon }) => (
        <button
          key={value}
          type="button"
          title={label}
          aria-label={label}
          aria-pressed={theme === value}
          className={theme === value ? 'selected' : ''}
          onClick={() => onChange(value)}
        >
          <Icon size={15} />
        </button>
      ))}
    </div>
  )
}