import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import axios from 'axios'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AdminAnalytics, ProgressDashboard } from './ProgressPages'

describe('Progress pages', () => {
  beforeEach(() => {
    window.localStorage.setItem('lms-session', JSON.stringify({ token: 'student-token' }))
  })

  it('renders derived progress and downloads the real PDF report endpoint', async () => {
    const get = vi.spyOn(axios, 'get').mockImplementation(url => {
      if (url === '/api/progress') {
        return Promise.resolve({ data: {
          total_attempts: 2,
          overall_accuracy: 75,
          current_streak: 3,
          quiz_scores: [{ attempt_id: 18, topic: 'Biology', score: 75, submitted_at: '2026-12-25T12:00:00Z' }],
          daily_activity: [{ date: '2026-12-25', count: 2 }],
          badges: [{ id: 'first-quiz', title: 'First quiz', description: 'Completed your first quiz.' }],
        } } as never)
      }
      if (url === '/api/progress/report.pdf') return Promise.resolve({ data: new Blob(['report'], { type: 'application/pdf' }) } as never)
      return Promise.resolve({ data: [{ id: 3, event_type: 'quiz_submitted', detail: 'Submitted Biology quiz', created_at: '2026-12-25T12:00:00Z' }] } as never)
    })
    Object.defineProperty(URL, 'createObjectURL', { configurable: true, value: vi.fn(() => 'blob:progress-report') })
    Object.defineProperty(URL, 'revokeObjectURL', { configurable: true, value: vi.fn() })
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined)

    render(<ProgressDashboard />)
    const user = userEvent.setup()
    expect(await screen.findByText('3 days')).toBeInTheDocument()
    expect(screen.getByText('First quiz')).toBeInTheDocument()
    expect(screen.getByText('Submitted Biology quiz')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Download PDF report' }))
    expect(await screen.findByRole('button', { name: 'Download PDF report' })).toBeEnabled()
    expect(get).toHaveBeenCalledWith('/api/progress/report.pdf', expect.objectContaining({
      responseType: 'blob',
      headers: { Authorization: 'Bearer student-token' },
    }))
    expect(click).toHaveBeenCalled()
  })

  it('shows aggregate-only admin analytics', async () => {
    vi.spyOn(axios, 'get').mockResolvedValue({ data: {
      total_students: 12,
      active_students: 10,
      total_courses: 4,
      enrollments: 23,
      total_files: 31,
      submitted_quizzes: 16,
      average_score: 78.5,
    } } as never)
    render(<AdminAnalytics />)
    expect(await screen.findByRole('heading', { name: 'System analytics' })).toBeInTheDocument()
    expect(screen.getByText('78.5%')).toBeInTheDocument()
    expect(screen.getByText(/No student-specific activity/)).toBeInTheDocument()
  })
})
