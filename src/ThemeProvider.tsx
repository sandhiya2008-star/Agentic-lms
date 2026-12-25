import { useEffect, useState } from 'react'
import type { PropsWithChildren } from 'react'
import { ThemeContext } from './ThemeContext'

const STORAGE_KEY = 'agentic-lms-dark-mode'

export default function ThemeProvider({ children }: PropsWithChildren) {
  const [dark, setDark] = useState(() => localStorage.getItem(STORAGE_KEY) === 'true')

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, String(dark))
  }, [dark])

  return <ThemeContext.Provider value={{ dark, toggleDark: () => setDark(value => !value) }}>{children}</ThemeContext.Provider>
}
