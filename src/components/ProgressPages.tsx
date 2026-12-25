import { useEffect, useState } from 'react'
import axios from 'axios'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

type ProgressData = {
  total_attempts: number
  overall_accuracy: number | null
  current_streak: number
  quiz_scores: Array<{ attempt_id: number; topic: string; score: number; submitted_at: string }>
  daily_activity: Array<{ date: string; count: number }>
  badges: Array<{ id: string; title: string; description: string }>
}
type Activity = { id: number; event_type: string; detail: string; created_at: string }
type AdminAnalyticsData = {
  total_students: number
  active_students: number
  total_courses: number
  enrollments: number
  total_files: number
  submitted_quizzes: number
  average_score: number | null
}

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

function Metric({ label, value }: { label: string; value: string | number }) {
  return <div className="personal-stat"><span>{label}</span><strong>{value}</strong></div>
}

export function ProgressDashboard() {
  const [progress, setProgress] = useState<ProgressData | null>(null)
  const [activity, setActivity] = useState<Activity[]>([])
  const [loading, setLoading] = useState(true)
  const [downloading, setDownloading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    Promise.all([
      axios.get<ProgressData>('/api/progress', authConfig()),
      axios.get<Activity[]>('/api/progress/activity', authConfig()),
    ])
      .then(([progressResponse, activityResponse]) => {
        if (!active) return
        setProgress(progressResponse.data)
        setActivity(activityResponse.data)
      })
      .catch(err => { if (active) setError(errorDetail(err, 'Could not load your progress')) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])

  async function downloadReport() {
    setDownloading(true)
    setError('')
    try {
      const { data } = await axios.get<Blob>('/api/progress/report.pdf', {
        ...authConfig(),
        responseType: 'blob',
      })
      const url = URL.createObjectURL(data)
      const link = document.createElement('a')
      link.href = url
      link.download = 'agentic-lms-progress.pdf'
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(url)
    } catch (err) {
      setError(errorDetail(err, 'Could not download your progress report'))
    } finally {
      setDownloading(false)
    }
  }

  return (
    <div>
      <div className="page-heading"><div><span className="eyebrow">YOUR LEARNING DATA</span><h1>Progress &amp; badges</h1></div><button type="button" className="primary" disabled={downloading || loading} onClick={() => void downloadReport()}>{downloading ? 'Preparing report...' : 'Download PDF report'}</button></div>
      {error && <div role="alert" className="alert error">{error}</div>}
      {loading ? <div className="empty" role="status">Loading progress from your activity...</div> : progress && <>
        <div className="personal-stats">
          <Metric label="Completed quizzes" value={progress.total_attempts} />
          <Metric label="Overall accuracy" value={progress.overall_accuracy === null ? '—' : `${progress.overall_accuracy}%`} />
          <Metric label="Current study streak" value={`${progress.current_streak} days`} />
        </div>
        <div className="progress-chart-grid">
          <section className="card chart-card">
            <h2>Study activity</h2>
            {progress.daily_activity.length ? <ResponsiveContainer width="100%" height={260}>
              <BarChart data={progress.daily_activity}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="date" />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="count" name="Activities" fill="#6457e8" radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer> : <p className="empty">Activity will appear after you study.</p>}
          </section>
          <section className="card chart-card">
            <h2>Quiz scores</h2>
            {progress.quiz_scores.length ? <ResponsiveContainer width="100%" height={260}>
              <LineChart data={progress.quiz_scores}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="submitted_at" tickFormatter={value => new Date(value).toLocaleDateString()} />
                <YAxis domain={[0, 100]} />
                <Tooltip labelFormatter={value => new Date(String(value)).toLocaleString()} />
                <Line type="monotone" dataKey="score" name="Score %" stroke="#6457e8" strokeWidth={3} />
              </LineChart>
            </ResponsiveContainer> : <p className="empty">Quiz scores will appear after you submit a quiz.</p>}
          </section>
        </div>
        <section className="card personal-section">
          <h2>Earned badges</h2>
          {!progress.badges.length ? <p className="empty">Complete learning activities to earn badges.</p> : <div className="badge-grid">{progress.badges.map(badge => <article className="badge-card" key={badge.id}><strong>{badge.title}</strong><p>{badge.description}</p></article>)}</div>}
        </section>
        <section className="card personal-section">
          <h2>Agent activity</h2>
          <p>Recent successful AI learning actions. Prompts and study content are not shown.</p>
          {!activity.length ? <p className="empty">No agent activity yet.</p> : <div className="activity-list">{activity.map(item => <article className="activity-row" key={item.id}><div><strong>{item.detail}</strong><span>{item.event_type.replaceAll('_', ' ')}</span></div><time dateTime={item.created_at}>{new Date(item.created_at).toLocaleString()}</time></article>)}</div>}
        </section>
      </>}
    </div>
  )
}

export function AdminAnalytics() {
  const [data, setData] = useState<AdminAnalyticsData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    axios.get<AdminAnalyticsData>('/api/admin/analytics', authConfig())
      .then(({ data: result }) => { if (active) setData(result) })
      .catch(err => { if (active) setError(errorDetail(err, 'Could not load aggregate analytics')) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])

  return (
    <div>
      <div className="page-heading"><div><span className="eyebrow">ADMIN OVERVIEW</span><h1>System analytics</h1></div></div>
      {error && <div role="alert" className="alert error">{error}</div>}
      {loading ? <div className="empty" role="status">Loading aggregate analytics...</div> : data && <div className="admin-analytics-grid">
        <Metric label="Students" value={data.total_students} />
        <Metric label="Active students" value={data.active_students} />
        <Metric label="Courses" value={data.total_courses} />
        <Metric label="Enrollments" value={data.enrollments} />
        <Metric label="Uploaded files" value={data.total_files} />
        <Metric label="Submitted quizzes" value={data.submitted_quizzes} />
        <Metric label="Average quiz score" value={data.average_score === null ? '—' : `${data.average_score}%`} />
      </div>}
      <p className="analytics-note">Counts are aggregated across accounts. No student-specific activity or file contents are shown.</p>
    </div>
  )
}
