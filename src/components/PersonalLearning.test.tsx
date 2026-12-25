import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import axios from 'axios'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import PersonalLearning from './PersonalLearning'

describe('PersonalLearning', () => {
  beforeEach(() => {
    window.localStorage.setItem('lms-session', JSON.stringify({ token: 'student-token' }))
  })

  it('shows real quiz analysis and operates the timetable, exam, and reminder controls', async () => {
    let sessions: Array<{ id: number; day_of_week: number; start_time: string; duration_minutes: number; topic: string }> = []
    let exams: Array<{ id: number; title: string; exam_date: string }> = []
    let reminders: Array<{
      id: number
      attempt_id: number
      topic: string
      interval_days: number
      due_at: string
      completed_at: string | null
      is_due: boolean
    }> = [{
      id: 33, attempt_id: 12, topic: 'Cell biology', interval_days: 1,
      due_at: '2026-12-26T09:00:00Z', completed_at: null, is_due: false,
    }]
    vi.spyOn(axios, 'get').mockImplementation((url) => {
      const response = url === '/api/personal/analysis'
        ? { total_attempts: 2, overall_accuracy: 55, topics: [{ topic: 'Cell biology', attempts: 2, question_count: 10, correct_count: 5, accuracy: 50, classification: 'weak' }] }
        : url === '/api/personal/recommendations'
          ? [{ topic: 'Cell biology', title: 'Cell biology lessons', url: 'https://www.khanacademy.org/science/biology', provider: 'Khan Academy' }]
          : url === '/api/personal/roadmap'
            ? [{ id: 'cells', topic: 'Cell biology', priority: 'medium', accuracy: 50, suggestion: 'Review cell structures and retry the missed questions.', source_attempt_ids: [12] }]
            : url === '/api/personal/timetable'
              ? sessions
              : url === '/api/personal/exams'
                ? exams
                : reminders
      return Promise.resolve({ data: response } as never)
    })
    const post = vi.spyOn(axios, 'post').mockImplementation((url, payload) => {
      if (url === '/api/personal/timetable') {
        const entry = { id: 20, ...(payload as object) } as { id: number; day_of_week: number; start_time: string; duration_minutes: number; topic: string }
        sessions = [...sessions, entry]
        return Promise.resolve({ data: entry } as never)
      }
      if (url === '/api/personal/exams') {
        const exam = { id: 21, ...(payload as object) } as { id: number; title: string; exam_date: string }
        exams = [...exams, exam]
        return Promise.resolve({ data: exam } as never)
      }
      reminders = reminders.map(item => item.id === 33 ? { ...item, completed_at: '2026-12-25T10:00:00Z' } : item)
      return Promise.resolve({ data: { message: 'Reminder completed' } } as never)
    })
    const patch = vi.spyOn(axios, 'patch').mockImplementation((_url, payload) => {
      sessions = sessions.map(item => item.id === 20 ? { ...item, ...(payload as object) } as typeof item : item)
      return Promise.resolve({ data: sessions[0] } as never)
    })
    const remove = vi.spyOn(axios, 'delete').mockImplementation(url => {
      if (url === '/api/personal/timetable/20') sessions = sessions.filter(item => item.id !== 20)
      if (url === '/api/personal/exams/21') exams = exams.filter(item => item.id !== 21)
      return Promise.resolve({ data: { message: 'Deleted' } } as never)
    })
    vi.spyOn(window, 'confirm').mockReturnValue(true)

    render(<PersonalLearning />)
    const user = userEvent.setup()
    expect((await screen.findAllByText('Cell biology')).length).toBeGreaterThan(0)
    expect(screen.getByText('50%')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Cell biology lessons' })).toHaveAttribute('href', 'https://www.khanacademy.org/science/biology')
    expect(screen.getByText('Review cell structures and retry the missed questions.')).toBeInTheDocument()

    await user.type(screen.getByLabelText('Topic'), 'Cell biology')
    await user.selectOptions(screen.getByLabelText('Day'), '4')
    await user.click(screen.getByRole('button', { name: 'Add study session' }))
    expect(await screen.findByText(/Thursday · 09:00/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Edit' }))
    await user.clear(screen.getByLabelText('Topic'))
    await user.type(screen.getByLabelText('Topic'), 'Cell review')
    await user.click(screen.getByRole('button', { name: 'Save changes' }))
    await waitFor(() => expect(patch).toHaveBeenCalledWith('/api/personal/timetable/20', {
      day_of_week: 4, start_time: '09:00', duration_minutes: 30, topic: 'Cell review',
    }, expect.any(Object)))
    await user.click(screen.getByRole('button', { name: 'Edit' }))
    await user.click(screen.getByRole('button', { name: 'Cancel edit' }))
    await user.click(screen.getByRole('button', { name: 'Delete' }))
    await waitFor(() => expect(remove).toHaveBeenCalledWith('/api/personal/timetable/20', expect.any(Object)))
    expect(screen.getByText('No study sessions scheduled.')).toBeInTheDocument()

    await user.type(screen.getByLabelText('Exam name'), 'Biology final')
    await user.type(screen.getByLabelText('Exam date'), '2099-01-01')
    await user.click(screen.getByRole('button', { name: 'Add exam' }))
    expect(await screen.findByText('Biology final')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Delete' }))
    await waitFor(() => expect(remove).toHaveBeenCalledWith('/api/personal/exams/21', expect.any(Object)))
    expect(screen.getByText('No exams added yet.')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Mark reviewed' }))
    expect(await screen.findByText('Completed')).toBeInTheDocument()
    expect(post).toHaveBeenCalledWith('/api/personal/reminders/33/complete', {}, expect.any(Object))
  })
})
