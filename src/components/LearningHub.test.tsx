import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import axios from 'axios'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import LearningHub from './LearningHub'

const generatedQuiz = {
  id: 12,
  title: 'Cell structure quiz',
  topic: 'Cell structure',
  difficulty: 'medium',
  questions: [{
    id: 6,
    prompt: 'Which part controls what enters the cell?',
    options: [
      { id: 'a', text: 'Cell membrane' },
      { id: 'b', text: 'Ribosome' },
    ],
  }],
}

const generatedDeck = {
  id: 31,
  title: 'Cell notes',
  source_file_id: 7,
  cards: [{ id: 55, front: 'What is diffusion?', back: 'Movement from high to low concentration.' }],
}

function mockInitialData() {
  vi.spyOn(axios, 'get')
    .mockResolvedValueOnce({ data: [{ id: 7, title: 'Biology notes' }] } as never)
    .mockResolvedValueOnce({ data: [] } as never)
    .mockResolvedValueOnce({ data: [] } as never)
}

describe('LearningHub', () => {
  beforeEach(() => {
    window.localStorage.setItem('lms-session', JSON.stringify({ token: 'student-token' }))
  })

  it('creates, submits, and explains a quiz from an uploaded file', async () => {
    const post = vi.spyOn(axios, 'post')
      .mockResolvedValueOnce({ data: generatedQuiz } as never)
      .mockResolvedValueOnce({ data: {
        id: 12,
        score: 0,
        correct_count: 0,
        total: 1,
        results: [{
          question_id: 6,
          prompt: generatedQuiz.questions[0].prompt,
          selected_option_id: 'b',
          correct_option_id: 'a',
          correct_answer: 'Cell membrane',
          explanation: 'The membrane regulates movement into and out of the cell.',
          is_correct: false,
        }],
      } } as never)
      .mockResolvedValueOnce({ data: { explanation: 'Compare the membrane to a selective boundary.' } } as never)
    vi.spyOn(axios, 'get')
      .mockResolvedValueOnce({ data: [{ id: 7, title: 'Biology notes' }] } as never)
      .mockResolvedValueOnce({ data: [] } as never)
      .mockResolvedValueOnce({ data: [] } as never)

    render(<LearningHub />)
    const user = userEvent.setup()
    const fileSelectors = await screen.findAllByLabelText('Study file')
    await user.selectOptions(fileSelectors[0], '7')
    await user.type(screen.getByLabelText('Topic'), 'Cell structure')
    await user.click(screen.getByRole('button', { name: 'Generate quiz' }))
    expect(await screen.findByText(/Which part controls what enters the cell/)).toBeInTheDocument()

    await user.click(screen.getByLabelText('Ribosome'))
    await user.click(screen.getByRole('button', { name: 'Submit quiz' }))
    expect(await screen.findByText('Score: 0% (0/1)')).toBeInTheDocument()
    expect(screen.getByText(/Correct answer: Cell membrane/)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Explain my mistake' }))
    expect(await screen.findByText('Compare the membrane to a selective boundary.')).toBeInTheDocument()
    expect(post).toHaveBeenCalledWith('/api/learning/quizzes/12/submit', { answers: { '6': 'b' } }, expect.any(Object))
  })

  it('creates, flips, and deletes saved flashcards', async () => {
    mockInitialData()
    vi.spyOn(axios, 'post').mockResolvedValue({ data: generatedDeck } as never)
    const remove = vi.spyOn(axios, 'delete').mockResolvedValue({ data: { message: 'Flashcard deck deleted' } } as never)
    vi.spyOn(window, 'confirm').mockReturnValue(true)

    render(<LearningHub />)
    const user = userEvent.setup()
    const fileSelectors = await screen.findAllByLabelText('Study file')
    await user.selectOptions(fileSelectors[1], '7')
    await user.click(screen.getByRole('button', { name: 'Generate flashcards' }))

    const card = await screen.findByRole('button', { name: /What is diffusion/ })
    await user.click(card)
    expect(await screen.findByText('Movement from high to low concentration.')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Delete deck' }))
    await waitFor(() => expect(remove).toHaveBeenCalledWith('/api/learning/flashcards/31', expect.any(Object)))
    expect(screen.getByText('No flashcard decks yet.')).toBeInTheDocument()
  })
})
