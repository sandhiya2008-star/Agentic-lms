import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import axios from 'axios'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import StudyChat from './StudyChat'

const conversation = { id: 4, title: 'Biology Q&A', updated_at: '2026-12-25T12:00:00Z' }
const newConversation = { id: 5, title: 'New conversation', updated_at: '2026-12-25T12:01:00Z' }

describe('StudyChat', () => {
  beforeEach(() => {
    window.localStorage.setItem('lms-session', JSON.stringify({ token: 'student-token' }))
  })

  it('creates chats, sends messages with page citations, renames and deletes conversations', async () => {
    vi.spyOn(axios, 'get')
      .mockResolvedValueOnce({ data: [conversation] } as never)
      .mockResolvedValueOnce({ data: [] } as never)
      .mockResolvedValueOnce({ data: [] } as never)
    const post = vi.spyOn(axios, 'post').mockResolvedValueOnce({ data: newConversation } as never)
    post.mockResolvedValueOnce({ data: {
      user_message: { id: 10, role: 'user', content: 'Explain DNA', sources: [], created_at: '2026-12-25T12:02:00Z' },
      assistant_message: {
        id: 11,
        role: 'assistant',
        content: 'DNA stores hereditary information.',
        sources: [{ source_type: 'file', source_id: 'file:7', title: 'Biology notes.pdf', page_number: 2 }],
        created_at: '2026-12-25T12:02:01Z',
      },
    } } as never)
    const patch = vi.spyOn(axios, 'patch').mockResolvedValue({ data: { ...newConversation, title: 'DNA discussion' } } as never)
    const remove = vi.spyOn(axios, 'delete').mockResolvedValue({ data: { message: 'Conversation deleted' } } as never)
    vi.spyOn(window, 'prompt').mockReturnValue('DNA discussion')
    vi.spyOn(window, 'confirm').mockReturnValue(true)

    render(<StudyChat />)
    const user = userEvent.setup()
    expect(await screen.findByRole('heading', { name: 'Biology Q&A' })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'New chat' }))
    expect(await screen.findByRole('heading', { name: 'New conversation' })).toBeInTheDocument()

    await user.type(screen.getByLabelText('Your question'), 'Explain DNA')
    await user.click(screen.getByRole('button', { name: 'Send message' }))
    expect(await screen.findByText('DNA stores hereditary information.')).toBeInTheDocument()
    expect(screen.getByText(/Biology notes\.pdf · page 2/)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Rename New conversation' }))
    expect(await screen.findByRole('heading', { name: 'DNA discussion' })).toBeInTheDocument()
    expect(patch).toHaveBeenCalledWith('/api/chat/conversations/5', { title: 'DNA discussion' }, expect.any(Object))

    await user.click(screen.getByRole('button', { name: 'Delete DNA discussion' }))
    await waitFor(() => expect(remove).toHaveBeenCalledWith('/api/chat/conversations/5', expect.any(Object)))
    expect(screen.getByRole('heading', { name: 'No conversation selected' })).toBeInTheDocument()
  })
})
