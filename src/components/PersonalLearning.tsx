import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import axios from 'axios'

type TopicAnalysis = {
  topic: string
  attempts: number
  question_count: number
  correct_count: number
  accuracy: number
  classification: 'strength' | 'developing' | 'weak'
}
type Analysis = { total_attempts: number; overall_accuracy: number | null; topics: TopicAnalysis[] }
type Recommendation = { topic: string; title: string; url: string; provider: string }
type RoadmapItem = { id: string; topic: string; priority: 'high' | 'medium'; accuracy: number; suggestion: string; source_attempt_ids: number[] }
type TimetableEntry = { id: number; day_of_week: number; start_time: string; duration_minutes: number; topic: string }
type Exam = { id: number; title: string; exam_date: string }
type Reminder = { id: number; attempt_id: number; topic: string; interval_days: number; due_at: string; completed_at: string | null; is_due: boolean }

const days = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']

function authConfig() {
  const stored = localStorage.getItem('lms-session')
  const current = stored ? JSON.parse(stored) as { token: string } : null
  return { headers: current ? { Authorization: `Bearer ${current.token}` } : {} }
}

function errorDetail(error: unknown, fallback: string) {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === 'string') return detail
  }
  return fallback
}

async function fetchPersonalData() {
  const [analysis, recommendations, roadmap, timetable, exams, reminders] = await Promise.all([
    axios.get<Analysis>('/api/personal/analysis', authConfig()),
    axios.get<Recommendation[]>('/api/personal/recommendations', authConfig()),
    axios.get<RoadmapItem[]>('/api/personal/roadmap', authConfig()),
    axios.get<TimetableEntry[]>('/api/personal/timetable', authConfig()),
    axios.get<Exam[]>('/api/personal/exams', authConfig()),
    axios.get<Reminder[]>('/api/personal/reminders', authConfig()),
  ])
  return {
    analysis: analysis.data,
    recommendations: recommendations.data,
    roadmap: roadmap.data,
    timetable: timetable.data,
    exams: exams.data,
    reminders: reminders.data,
  }
}

export default function PersonalLearning() {
  const [analysis, setAnalysis] = useState<Analysis | null>(null)
  const [recommendations, setRecommendations] = useState<Recommendation[]>([])
  const [roadmap, setRoadmap] = useState<RoadmapItem[]>([])
  const [timetable, setTimetable] = useState<TimetableEntry[]>([])
  const [exams, setExams] = useState<Exam[]>([])
  const [reminders, setReminders] = useState<Reminder[]>([])
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [editingId, setEditingId] = useState<number | null>(null)
  const [scheduleForm, setScheduleForm] = useState({ day_of_week: '1', start_time: '09:00', duration_minutes: 30, topic: '' })
  const [examForm, setExamForm] = useState({ title: '', exam_date: '' })

  async function reloadData() {
    setError('')
    try {
      const data = await fetchPersonalData()
      setAnalysis(data.analysis)
      setRecommendations(data.recommendations)
      setRoadmap(data.roadmap)
      setTimetable(data.timetable)
      setExams(data.exams)
      setReminders(data.reminders)
    } catch (err) {
      setError(errorDetail(err, 'Could not load your learning plan'))
    }
  }

  useEffect(() => {
    let active = true
    fetchPersonalData()
      .then(data => {
        if (!active) return
        setAnalysis(data.analysis)
        setRecommendations(data.recommendations)
        setRoadmap(data.roadmap)
        setTimetable(data.timetable)
        setExams(data.exams)
        setReminders(data.reminders)
      })
      .catch(err => {
        if (active) setError(errorDetail(err, 'Could not load your learning plan'))
      })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])

  async function saveSchedule(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setMessage('')
    const payload = {
      day_of_week: Number(scheduleForm.day_of_week),
      start_time: scheduleForm.start_time,
      duration_minutes: scheduleForm.duration_minutes,
      topic: scheduleForm.topic.trim(),
    }
    try {
      if (editingId === null) {
        await axios.post('/api/personal/timetable', payload, authConfig())
        setMessage('Study session added.')
      } else {
        await axios.patch(`/api/personal/timetable/${editingId}`, payload, authConfig())
        setMessage('Study session updated.')
      }
      setEditingId(null)
      setScheduleForm({ day_of_week: '1', start_time: '09:00', duration_minutes: 30, topic: '' })
      await reloadData()
    } catch (err) {
      setError(errorDetail(err, 'Could not save the study session'))
    } finally {
      setBusy(false)
    }
  }

  function editSchedule(entry: TimetableEntry) {
    setEditingId(entry.id)
    setScheduleForm({
      day_of_week: String(entry.day_of_week),
      start_time: entry.start_time,
      duration_minutes: entry.duration_minutes,
      topic: entry.topic,
    })
    setError('')
    setMessage('')
  }

  async function deleteSchedule(entry: TimetableEntry) {
    if (!window.confirm(`Delete the ${days[entry.day_of_week]} study session for "${entry.topic}"?`)) return
    setBusy(true)
    setError('')
    try {
      await axios.delete(`/api/personal/timetable/${entry.id}`, authConfig())
      setMessage('Study session deleted.')
      if (editingId === entry.id) {
        setEditingId(null)
        setScheduleForm({ day_of_week: '1', start_time: '09:00', duration_minutes: 30, topic: '' })
      }
      await reloadData()
    } catch (err) {
      setError(errorDetail(err, 'Could not delete the study session'))
    } finally {
      setBusy(false)
    }
  }

  async function addExam(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setMessage('')
    try {
      await axios.post('/api/personal/exams', { title: examForm.title.trim(), exam_date: examForm.exam_date }, authConfig())
      setExamForm({ title: '', exam_date: '' })
      setMessage('Exam added to your countdown.')
      await reloadData()
    } catch (err) {
      setError(errorDetail(err, 'Could not add the exam'))
    } finally {
      setBusy(false)
    }
  }

  async function deleteExam(exam: Exam) {
    if (!window.confirm(`Remove "${exam.title}" from your exam countdown?`)) return
    setBusy(true)
    setError('')
    try {
      await axios.delete(`/api/personal/exams/${exam.id}`, authConfig())
      setMessage('Exam removed.')
      await reloadData()
    } catch (err) {
      setError(errorDetail(err, 'Could not remove the exam'))
    } finally {
      setBusy(false)
    }
  }

  async function completeReminder(reminder: Reminder) {
    setBusy(true)
    setError('')
    try {
      await axios.post(`/api/personal/reminders/${reminder.id}/complete`, {}, authConfig())
      setMessage('Revision reminder completed.')
      await reloadData()
    } catch (err) {
      setError(errorDetail(err, 'Could not complete the reminder'))
    } finally {
      setBusy(false)
    }
  }

  const sortedTimetable = [...timetable].sort((a, b) => a.day_of_week - b.day_of_week || a.start_time.localeCompare(b.start_time))
  const sortedExams = [...exams].sort((a, b) => a.exam_date.localeCompare(b.exam_date))

  return (
    <div>
      <div className="page-heading"><div><span className="eyebrow">YOUR STUDY PLAN</span><h1>Analysis &amp; planning</h1></div></div>
      {error && <div className="alert error" role="alert">{error}</div>}
      {message && <div className="alert success" role="status">{message}</div>}
      {loading ? <div className="empty" role="status">Loading your quiz-based learning plan...</div> : (
        <>
          <section className="personal-stats">
            <div className="personal-stat"><span>Completed quizzes</span><strong>{analysis?.total_attempts ?? 0}</strong></div>
            <div className="personal-stat"><span>Overall accuracy</span><strong>{analysis?.overall_accuracy == null ? '—' : `${analysis.overall_accuracy}%`}</strong></div>
          </section>

          <section className="card personal-section">
            <h2>Topic analysis</h2>
            <p>Calculated from your submitted quiz answers only.</p>
            {!analysis?.topics.length ? <div className="empty">Complete a quiz to build your topic analysis.</div> : <div className="table-wrap"><table><thead><tr><th>Topic</th><th>Attempts</th><th>Correct</th><th>Accuracy</th><th>Focus</th></tr></thead><tbody>{analysis.topics.map(topic => <tr key={topic.topic}><td>{topic.topic}</td><td>{topic.attempts}</td><td>{topic.correct_count}/{topic.question_count}</td><td>{topic.accuracy}%</td><td><span className={`topic-badge ${topic.classification}`}>{topic.classification}</span></td></tr>)}</tbody></table></div>}
          </section>

          <section className="card personal-section">
            <h2>Roadmap</h2>
            <p>Priorities come from topics where your actual quiz accuracy needs work.</p>
            {!roadmap.length ? <div className="empty">{analysis?.topics.length ? 'No weak topics found in your completed quizzes.' : 'Your roadmap will appear after you complete a quiz.'}</div> : <ol className="roadmap-list">{roadmap.map(item => <li key={item.id}><div><strong>{item.topic}</strong><span>Priority {item.priority} · {item.accuracy}% accuracy · based on {item.source_attempt_ids.length} quiz attempt(s)</span><p>{item.suggestion}</p></div></li>)}</ol>}
          </section>

          <section className="card personal-section">
            <h2>Recommended resources</h2>
            <p>Only reviewed resources from the configured allowlist are shown.</p>
            {!recommendations.length ? <div className="empty">Recommendations will appear when your quiz results identify a weak topic.</div> : <div className="resource-list">{recommendations.map((item, index) => <article key={`${item.topic}-${item.url}-${index}`}><span>{item.topic} · {item.provider}</span><a href={item.url} target="_blank" rel="noopener noreferrer">{item.title}</a></article>)}</div>}
          </section>

          <div className="personal-grid">
            <section className="card personal-section">
              <h2>Study timetable</h2>
              <form className="personal-form" onSubmit={saveSchedule}>
                <label>Topic<input required maxLength={160} value={scheduleForm.topic} onChange={event => setScheduleForm({ ...scheduleForm, topic: event.target.value })} /></label>
                <div className="personal-form-row">
                  <label>Day<select value={scheduleForm.day_of_week} onChange={event => setScheduleForm({ ...scheduleForm, day_of_week: event.target.value })}>{days.map((day, index) => <option key={day} value={index}>{day}</option>)}</select></label>
                  <label>Start time<input required type="time" value={scheduleForm.start_time} onChange={event => setScheduleForm({ ...scheduleForm, start_time: event.target.value })} /></label>
                </div>
                <label>Duration (minutes)<input required type="number" min={15} max={360} step={15} value={scheduleForm.duration_minutes} onChange={event => setScheduleForm({ ...scheduleForm, duration_minutes: Number(event.target.value) })} /></label>
                <div className="personal-form-actions"><button className="primary" disabled={busy}>{busy ? 'Saving...' : editingId === null ? 'Add study session' : 'Save changes'}</button>{editingId !== null && <button type="button" className="secondary" onClick={() => { setEditingId(null); setScheduleForm({ day_of_week: '1', start_time: '09:00', duration_minutes: 30, topic: '' }) }}>Cancel edit</button>}</div>
              </form>
              {!sortedTimetable.length ? <p className="empty">No study sessions scheduled.</p> : <div className="personal-list">{sortedTimetable.map(entry => <div className="personal-list-row" key={entry.id}><div><strong>{days[entry.day_of_week]} · {entry.start_time}</strong><span>{entry.topic} · {entry.duration_minutes} minutes</span></div><div className="row-actions"><button type="button" disabled={busy} onClick={() => editSchedule(entry)}>Edit</button><button type="button" className="danger" disabled={busy} onClick={() => void deleteSchedule(entry)}>Delete</button></div></div>)}</div>}
            </section>

            <section className="card personal-section">
              <h2>Exam countdown</h2>
              <form className="personal-form" onSubmit={addExam}>
                <label>Exam name<input required maxLength={160} value={examForm.title} onChange={event => setExamForm({ ...examForm, title: event.target.value })} /></label>
                <label>Exam date<input required type="date" value={examForm.exam_date} onChange={event => setExamForm({ ...examForm, exam_date: event.target.value })} /></label>
                <button className="primary" disabled={busy}>{busy ? 'Saving...' : 'Add exam'}</button>
              </form>
              {!sortedExams.length ? <p className="empty">No exams added yet.</p> : <div className="personal-list">{sortedExams.map(exam => {
                const daysRemaining = Math.ceil((new Date(`${exam.exam_date}T00:00:00`).getTime() - new Date().setHours(0, 0, 0, 0)) / 86400000)
                return <div className="personal-list-row" key={exam.id}><div><strong>{exam.title}</strong><span>{new Date(`${exam.exam_date}T00:00:00`).toLocaleDateString()}</span></div><strong>{daysRemaining < 0 ? 'Past date' : daysRemaining === 0 ? 'Today' : `${daysRemaining} days`}</strong><button type="button" className="danger" disabled={busy} onClick={() => void deleteExam(exam)}>Delete</button></div>
              })}</div>}
            </section>
          </div>

          <section className="card personal-section">
            <h2>Revision reminders</h2>
            <p>Scheduled 1, 3, and 7 days after each quiz attempt.</p>
            {!reminders.length ? <div className="empty">Revision reminders will be scheduled after your next quiz.</div> : <div className="personal-list">{reminders.map(reminder => <div className="personal-list-row" key={reminder.id}><div><strong>{reminder.topic} · {reminder.interval_days}-day review</strong><span>Due {new Date(reminder.due_at).toLocaleString()} {reminder.is_due ? '· Due now' : ''}</span></div>{reminder.completed_at ? <span className="topic-badge strength">Completed</span> : <button type="button" className="secondary" disabled={busy} onClick={() => void completeReminder(reminder)}>Mark reviewed</button>}</div>)}</div>}
          </section>
        </>
      )}
    </div>
  )
}
