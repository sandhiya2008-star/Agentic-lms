import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import axios from 'axios'

type SourceFile = { id: number; title: string }
type Option = { id: string; text: string }
type Question = { id: number; prompt: string; options: Option[] }
type QuizResult = {
  question_id: number
  prompt: string
  selected_option_id: string | null
  correct_option_id: string
  correct_answer: string
  explanation: string
  is_correct: boolean
}
type Quiz = { id: number; title: string; topic: string; difficulty: string; questions: Question[] }
type QuizSubmission = { id: number; score: number; correct_count: number; total: number; results: QuizResult[] }
type AttemptSummary = {
  id: number
  title: string
  topic: string
  score: number | null
  correct_count: number | null
  total: number
  submitted: boolean
}
type Flashcard = { id: number; front: string; back: string }
type FlashcardDeck = { id: number; title: string; source_file_id: number; cards: Flashcard[] }

function authConfig() {
  const stored = localStorage.getItem('lms-session')
  const current = stored ? JSON.parse(stored) as { token: string } : null
  return { headers: current ? { Authorization: `Bearer ${current.token}` } : {} }
}

function detailFromError(error: unknown, fallback: string) {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === 'string') return detail
  }
  return fallback
}

async function fetchLearningData() {
  const [fileResponse, attemptResponse, deckResponse] = await Promise.all([
    axios.get<SourceFile[]>('/api/files/', authConfig()),
    axios.get<AttemptSummary[]>('/api/learning/quizzes/attempts', authConfig()),
    axios.get<FlashcardDeck[]>('/api/learning/flashcards', authConfig()),
  ])
  return {
    files: fileResponse.data,
    attempts: attemptResponse.data,
    decks: deckResponse.data,
  }
}

export default function LearningHub() {
  const [files, setFiles] = useState<SourceFile[]>([])
  const [attempts, setAttempts] = useState<AttemptSummary[]>([])
  const [decks, setDecks] = useState<FlashcardDeck[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [quizForm, setQuizForm] = useState({ fileId: '', topic: '', difficulty: 'medium', questionCount: 5 })
  const [flashcardForm, setFlashcardForm] = useState({ fileId: '', topic: '', cardCount: 8 })
  const [quiz, setQuiz] = useState<Quiz | null>(null)
  const [answers, setAnswers] = useState<Record<number, string>>({})
  const [submission, setSubmission] = useState<QuizSubmission | null>(null)
  const [busy, setBusy] = useState(false)
  const [explanations, setExplanations] = useState<Record<number, string>>({})
  const [flippedCards, setFlippedCards] = useState<Record<number, boolean>>({})

  async function loadData() {
    setError('')
    try {
      const data = await fetchLearningData()
      setFiles(data.files)
      setAttempts(data.attempts)
      setDecks(data.decks)
    } catch (err) {
      setError(detailFromError(err, 'Could not load your learning activity'))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let active = true
    fetchLearningData()
      .then(data => {
        if (!active) return
        setFiles(data.files)
        setAttempts(data.attempts)
        setDecks(data.decks)
      })
      .catch(err => {
        if (active) setError(detailFromError(err, 'Could not load your learning activity'))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => { active = false }
  }, [])

  async function generateQuiz(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setNotice('')
    setQuiz(null)
    setAnswers({})
    setSubmission(null)
    setExplanations({})
    try {
      const { data } = await axios.post<Quiz>('/api/learning/quizzes', {
        file_id: Number(quizForm.fileId),
        topic: quizForm.topic.trim(),
        difficulty: quizForm.difficulty,
        question_count: quizForm.questionCount,
      }, authConfig())
      setQuiz(data)
      setAnswers({})
    } catch (err) {
      setError(detailFromError(err, 'Could not generate the quiz'))
    } finally {
      setBusy(false)
    }
  }

  async function submitQuiz() {
    if (!quiz) return
    setBusy(true)
    setError('')
    try {
      const { data } = await axios.post<QuizSubmission>(
        `/api/learning/quizzes/${quiz.id}/submit`,
        { answers: Object.fromEntries(Object.entries(answers).map(([id, option]) => [String(id), option])) },
        authConfig(),
      )
      setSubmission(data)
      setNotice('Quiz submitted and saved.')
      await loadData()
    } catch (err) {
      setError(detailFromError(err, 'Could not submit the quiz'))
    } finally {
      setBusy(false)
    }
  }

  async function explainMistake(questionId: number) {
    if (!submission) return
    setBusy(true)
    setError('')
    try {
      const { data } = await axios.post<{ explanation: string }>(
        `/api/learning/quizzes/attempts/${submission.id}/questions/${questionId}/explain`,
        {},
        authConfig(),
      )
      setExplanations(current => ({ ...current, [questionId]: data.explanation }))
    } catch (err) {
      setError(detailFromError(err, 'Could not explain this answer'))
    } finally {
      setBusy(false)
    }
  }

  async function generateFlashcards(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const { data } = await axios.post<FlashcardDeck>('/api/learning/flashcards', {
        file_id: Number(flashcardForm.fileId),
        topic: flashcardForm.topic.trim() || null,
        card_count: flashcardForm.cardCount,
      }, authConfig())
      setDecks(current => [data, ...current])
      setFlippedCards({})
      setNotice('Flashcards created from your study material.')
    } catch (err) {
      setError(detailFromError(err, 'Could not generate flashcards'))
    } finally {
      setBusy(false)
    }
  }

  async function deleteDeck(deck: FlashcardDeck) {
    if (!window.confirm(`Delete the "${deck.title}" flashcard deck?`)) return
    setBusy(true)
    setError('')
    try {
      await axios.delete(`/api/learning/flashcards/${deck.id}`, authConfig())
      setDecks(current => current.filter(item => item.id !== deck.id))
      setNotice('Flashcard deck deleted.')
    } catch (err) {
      setError(detailFromError(err, 'Could not delete the flashcard deck'))
    } finally {
      setBusy(false)
    }
  }

  const canGenerate = files.length > 0 && Boolean(quizForm.fileId) && Boolean(quizForm.topic.trim())

  return (
    <div>
      <div className="page-heading"><div><span className="eyebrow">ACTIVE RECALL</span><h1>Quizzes &amp; flashcards</h1></div></div>
      {error && <div className="alert error" role="alert">{error}</div>}
      {notice && <div className="alert success" role="status">{notice}</div>}
      {loading ? <div className="empty" role="status">Loading your learning activity...</div> : (
        <>
          <section className="card learning-form-card">
            <h2>Create a quiz</h2>
            <p>Generate questions from a study file you uploaded.</p>
            {!files.length ? <div className="empty">Upload a PDF or TXT study file before creating a quiz.</div> : (
              <form className="learning-form" onSubmit={generateQuiz}>
                <label>Study file<select required value={quizForm.fileId} onChange={event => setQuizForm({ ...quizForm, fileId: event.target.value })}><option value="">Choose a file</option>{files.map(file => <option key={file.id} value={file.id}>{file.title}</option>)}</select></label>
                <label>Topic<input required value={quizForm.topic} onChange={event => setQuizForm({ ...quizForm, topic: event.target.value })} placeholder="e.g. Cell structure" /></label>
                <div className="learning-form-row">
                  <label>Difficulty<select value={quizForm.difficulty} onChange={event => setQuizForm({ ...quizForm, difficulty: event.target.value })}><option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option></select></label>
                  <label>Questions<input type="number" min={1} max={10} value={quizForm.questionCount} onChange={event => setQuizForm({ ...quizForm, questionCount: Number(event.target.value) })} /></label>
                </div>
                <button className="primary" disabled={busy || !canGenerate}>{busy ? 'Working...' : 'Generate quiz'}</button>
              </form>
            )}
          </section>

          {quiz && (
            <section className="card quiz-card">
              <h2>{quiz.title}</h2>
              <p>{quiz.topic} · {quiz.difficulty}</p>
              {quiz.questions.map((question, index) => {
                const result = submission?.results.find(item => item.question_id === question.id)
                return (
                  <fieldset className="quiz-question" key={question.id}>
                    <legend>{index + 1}. {question.prompt}</legend>
                    {question.options.map(option => (
                      <label key={option.id} className={result && option.id === result.correct_option_id ? 'quiz-option correct' : ''}>
                        <input
                          type="radio"
                          name={`question-${question.id}`}
                          value={option.id}
                          checked={answers[question.id] === option.id}
                          disabled={Boolean(submission) || busy}
                          onChange={() => setAnswers(current => ({ ...current, [question.id]: option.id }))}
                        />
                        {option.text}
                      </label>
                    ))}
                    {result && <div className={result.is_correct ? 'quiz-feedback correct' : 'quiz-feedback incorrect'}>
                      <strong>{result.is_correct ? 'Correct' : `Correct answer: ${result.correct_answer}`}</strong>
                      <p>{result.explanation}</p>
                      {!result.is_correct && <><button type="button" className="secondary" disabled={busy} onClick={() => void explainMistake(question.id)}>Explain my mistake</button>{explanations[question.id] && <p>{explanations[question.id]}</p>}</>}
                    </div>}
                  </fieldset>
                )
              })}
              {!submission ? <button className="primary" disabled={busy || Object.keys(answers).length !== quiz.questions.length} onClick={() => void submitQuiz()}>{busy ? 'Submitting...' : 'Submit quiz'}</button> : <p className="quiz-score">Score: {submission.score}% ({submission.correct_count}/{submission.total})</p>}
            </section>
          )}

          <section className="card learning-form-card">
            <h2>Create flashcards</h2>
            <p>Build a review deck from your uploaded notes.</p>
            {!files.length ? <div className="empty">Upload a PDF or TXT study file before creating flashcards.</div> : (
              <form className="learning-form" onSubmit={generateFlashcards}>
                <label>Study file<select required value={flashcardForm.fileId} onChange={event => setFlashcardForm({ ...flashcardForm, fileId: event.target.value })}><option value="">Choose a file</option>{files.map(file => <option key={file.id} value={file.id}>{file.title}</option>)}</select></label>
                <label>Topic (optional)<input value={flashcardForm.topic} onChange={event => setFlashcardForm({ ...flashcardForm, topic: event.target.value })} placeholder="Leave blank for all notes" /></label>
                <label>Cards<input type="number" min={1} max={30} value={flashcardForm.cardCount} onChange={event => setFlashcardForm({ ...flashcardForm, cardCount: Number(event.target.value) })} /></label>
                <button className="primary" disabled={busy || !flashcardForm.fileId}>{busy ? 'Working...' : 'Generate flashcards'}</button>
              </form>
            )}
          </section>

          <section className="card learning-history">
            <h2>Saved flashcard decks</h2>
            {!decks.length ? <p className="empty">No flashcard decks yet.</p> : decks.map(deck => (
              <div className="flashcard-deck" key={deck.id}>
                <div className="card-heading"><div><h3>{deck.title}</h3><p>{deck.cards.length} cards</p></div><button type="button" className="danger" disabled={busy} onClick={() => void deleteDeck(deck)}>Delete deck</button></div>
                <div className="flashcard-grid">{deck.cards.map(card => {
                  const flipped = Boolean(flippedCards[card.id])
                  return <button type="button" className="flashcard" key={card.id} aria-pressed={flipped} onClick={() => setFlippedCards(current => ({ ...current, [card.id]: !current[card.id] }))}>
                    <span>{flipped ? 'Answer' : 'Question'}</span><strong>{flipped ? card.back : card.front}</strong><small>Click to {flipped ? 'show question' : 'reveal answer'}</small>
                  </button>
                })}</div>
              </div>
            ))}
          </section>

          <section className="card learning-history">
            <h2>Past quizzes</h2>
            {!attempts.length ? <p className="empty">No completed quizzes yet.</p> : <div className="attempt-list">{attempts.map(attempt => <div className="attempt-row" key={attempt.id}><div><strong>{attempt.title}</strong><span>{attempt.topic} · {attempt.submitted ? `${attempt.correct_count}/${attempt.total} correct` : 'In progress'}</span></div><strong>{attempt.submitted ? `${attempt.score ?? 0}%` : 'In progress'}</strong></div>)}</div>}
          </section>
        </>
      )}
    </div>
  )
}
