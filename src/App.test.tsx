import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import axios from 'axios'
import App from './App'
import AISetupNotice from './components/AISetupNotice'

describe('Agentic LMS public pages', () => {
  it('renders the landing page and navigates to login', async () => {
    window.history.pushState({}, '', '/')
    render(<App />)
    expect(screen.getByRole('heading', { name: /turn study effort/i })).toBeInTheDocument()
    await userEvent.click(screen.getAllByRole('button', { name: 'Log in' }).at(-1)!)
    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
  })

  it('opens the forgot password page', async () => {
    window.history.pushState({}, '', '/login')
    render(<App />)
    await userEvent.click(screen.getByRole('button', { name: 'Forgot password?' }))
    expect(await screen.findByRole('heading', { name: 'Forgot password' })).toBeInTheDocument()
  })

  it('renders course list and joins the selected course', async () => {
    window.localStorage.setItem('lms-session', JSON.stringify({
      token: 'test-token',
      user: { id: 8, name: 'Test Student', email: 'test@example.com', role: 'student' },
    }))
    vi.spyOn(axios, 'get')
      .mockResolvedValueOnce({ data: [{
        id: 42, name: 'Test Biology', code: 'BIO-TEST', description: 'Cells', is_active: true, enrolled: false, has_syllabus: false,
      }] } as never)
      .mockResolvedValueOnce({ data: [{
        id: 42, name: 'Test Biology', code: 'BIO-TEST', description: 'Cells', is_active: true, enrolled: true, has_syllabus: false,
      }] } as never)
    const post = vi.spyOn(axios, 'post').mockResolvedValue({ data: { message: 'Joined course' } } as never)
    window.history.pushState({}, '', '/courses')
    render(<App />)
    expect(await screen.findByRole('heading', { name: 'Test Biology' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Join course' }))
    expect(await screen.findByRole('button', { name: 'Leave course' })).toBeInTheDocument()
    expect(post).toHaveBeenCalledWith('/api/courses/42/enroll', {}, expect.objectContaining({
      headers: { Authorization: 'Bearer test-token' },
    }))
  })

  it('explains how to enable AI when no Gemini key is configured', async () => {
    vi.spyOn(axios, 'get').mockResolvedValue({ data: { ai: 'not-configured' } } as never)
    render(<AISetupNotice />)
    expect(await screen.findByText(/GEMINI_API_KEY/)).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('backend/.env')
  })

  it('keeps dark mode in sync between settings and the top bar across routes', async () => {
    window.localStorage.setItem('lms-session', JSON.stringify({
      token: 'test-token',
      user: { id: 8, name: 'Test Student', email: 'test@example.com', role: 'student' },
    }))
    vi.spyOn(axios, 'get').mockResolvedValue({ data: [] } as never)
    window.history.pushState({}, '', '/settings')
    render(<App />)
    const user = userEvent.setup()
    await user.click(screen.getAllByRole('button', { name: 'Toggle dark mode' }).at(-1)!)
    expect(document.querySelector('.app-shell')).toHaveClass('dark')
    expect(window.localStorage.getItem('agentic-lms-dark-mode')).toBe('true')
    await user.click(screen.getByRole('link', { name: 'Dashboard' }))
    expect(document.querySelector('.app-shell')).toHaveClass('dark')
    await user.click(screen.getByRole('button', { name: 'Toggle dark mode' }))
    expect(document.querySelector('.app-shell')).not.toHaveClass('dark')
    expect(window.localStorage.getItem('agentic-lms-dark-mode')).toBe('false')
  })
})
