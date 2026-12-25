import { createContext, useContext } from 'react'

export type ThemeContextValue = { dark: boolean; toggleDark: () => void }

export const ThemeContext = createContext<ThemeContextValue | null>(null)

export function useTheme() {
  const theme = useContext(ThemeContext)
  if (!theme) throw new Error('useTheme must be used inside ThemeProvider')
  return theme
}
