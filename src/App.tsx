import { lazy, Suspense, useEffect, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import axios from 'axios'
import {
  BarChart3, BookOpen, Brain, CalendarDays, FileText, LayoutDashboard, LogOut, MessageCircle, Moon, Settings,
  UploadCloud, UserRound, Users, Menu, X, Bell, GraduationCap
} from 'lucide-react'
import { BrowserRouter, Navigate, NavLink, Route, Routes, useNavigate, useSearchParams } from 'react-router-dom'
import './App.css'
import AISetupNotice from './components/AISetupNotice'
import LearningHub from './components/LearningHub'
import StudyChat from './components/StudyChat'
import PersonalLearning from './components/PersonalLearning'
import ThemeProvider from './ThemeProvider'
import { useTheme } from './ThemeContext'

axios.defaults.baseURL = ''

const ProgressDashboard = lazy(() => import('./components/ProgressPages').then(module => ({ default: module.ProgressDashboard })))
const AdminAnalytics = lazy(() => import('./components/ProgressPages').then(module => ({ default: module.AdminAnalytics })))

type User = {
  id: number
  name: string
  email: string
  role: 'student' | 'admin'
  course?: string
  year_level?: string
  is_active?: boolean
}

type Material = {
  id: number
  title: string
  original_name: string
  mime_type: string
  size_bytes: number
  created_at: string
  group_id: number | null
}

type Course = {
  id: number
  name: string
  code: string
  description: string
  is_active: boolean
  enrolled: boolean
  has_syllabus: boolean
}

type LearningGroup = {
  id: number
  name: string
  created_at: string
}

type Syllabus = {
  original_name: string
  extracted_text: string
}

type ProgressSummary = {
  total_attempts: number
  overall_accuracy: number | null
  current_streak: number
}

type RevisionReminder = {
  id: number
  topic: string
  interval_days: number
  due_at: string
  completed_at: string | null
  is_due: boolean
}

const session = {
  get: (): { token: string; user: User } | null => {
    const value = localStorage.getItem('lms-session')
    return value ? JSON.parse(value) : null
  },
  set: (token: string, user: User) => localStorage.setItem('lms-session', JSON.stringify({ token, user })),
  clear: () => localStorage.removeItem('lms-session'),
}

function authHeader() {
  const current = session.get()
  return current ? { Authorization: `Bearer ${current.token}` } : {}
}

function Logo() {
  return <div className="brand"><div className="brand-mark"><GraduationCap size={22} /></div><span>Agentic LMS</span></div>
}

function AuthPage({ mode }: { mode: 'login' | 'register' }) {
  const navigate = useNavigate()
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [form, setForm] = useState({ name: '', email: '', password: '', role: 'student', course: '', yearLevel: '' })

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setLoading(true)
    setError('')
    try {
      const payload = mode === 'register'
        ? { name: form.name, email: form.email, password: form.password, role: form.role, course: form.course || null, year_level: form.yearLevel || null }
        : { email: form.email, password: form.password }
      const { data } = await axios.post(`/api/auth/${mode}`, payload)
      session.set(data.access_token, data.user)
      navigate(data.user.role === 'admin' ? '/admin' : '/dashboard')
    } catch (err) {
      const response = axios.isAxiosError(err) ? err.response?.data?.detail : null
      setError(typeof response === 'string' ? response : 'Unable to complete the request')
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="auth-page">
      <div className="auth-visual">
        <Logo />
        <div className="auth-message">
          <span className="eyebrow">SMARTER LEARNING STARTS HERE</span>
          <h1>Learn with clarity.<br />Grow with purpose.</h1>
          <p>Your personal AI study companion turns notes into insight, plans and progress.</p>
        </div>
      </div>
      <div className="auth-form-wrap">
        <form className="auth-form" onSubmit={handleSubmit}>
          <div className="mobile-logo"><Logo /></div>
          <h2>{mode === 'login' ? 'Welcome back' : 'Create your account'}</h2>
          <p>{mode === 'login' ? 'Sign in to continue learning' : 'Start your personalized learning journey'}</p>
          {error && <div className="alert error">{error}</div>}
          {mode === 'register' && (
            <>
              <label>Full name<input required minLength={2} value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} placeholder="Alex Morgan" /></label>
              <div className="form-grid">
                <label>Course<input value={form.course} onChange={e => setForm({ ...form, course: e.target.value })} placeholder="Computer Science" /></label>
                <label>Year level<input value={form.yearLevel} onChange={e => setForm({ ...form, yearLevel: e.target.value })} placeholder="Year 1" /></label>
              </div>
              
            </>
          )}
          <label>Email address<input required type="email" value={form.email} onChange={e => setForm({ ...form, email: e.target.value })} placeholder="you@example.com" /></label>
          <label>Password<input required type="password" minLength={mode === 'register' ? 8 : 1} value={form.password} onChange={e => setForm({ ...form, password: e.target.value })} placeholder="Enter your password" /></label>
          {mode === 'login' && <button type="button" className="text-button" onClick={async () => {
            navigate('/forgot-password', { state: { email: form.email } })
          }}>Forgot password?</button>}
          <button className="primary full" disabled={loading}>{loading ? 'Please wait...' : mode === 'login' ? 'Sign in' : 'Create account'}</button>
          <p className="switch">{mode === 'login' ? 'New to Agentic LMS?' : 'Already have an account?'} <button type="button" onClick={() => navigate(mode === 'login' ? '/register' : '/login')}>{mode === 'login' ? 'Create account' : 'Sign in'}</button></p>
        </form>
      </div>
    </main>
  )
}

function ForgotPassword() {
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function submit(event: FormEvent) {
    event.preventDefault()
    setLoading(true)
    setError('')
    setMessage('')
    try {
      await axios.post('/api/auth/forgot-password', { email })
      setMessage('If the account exists, a reset link has been printed in the backend console.')
    } catch {
      setError('Could not request a password reset')
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="auth-page">
      <div className="auth-visual">
        <Logo />
        <div className="auth-message"><span className="eyebrow">ACCOUNT RECOVERY</span><h1>Reset your password.</h1><p>We will create a secure reset link for the account associated with this email.</p></div>
      </div>
      <div className="auth-form-wrap">
        <form className="auth-form" onSubmit={submit}>
          <h2>Forgot password</h2>
          <p>Enter your account email</p>
          {message && <div className="alert success">{message}</div>}
          {error && <div className="alert error">{error}</div>}
          <label>Email address<input required type="email" value={email} onChange={event => setEmail(event.target.value)} placeholder="you@example.com" /></label>
          <button className="primary full" disabled={loading}>{loading ? 'Please wait...' : 'Request reset link'}</button>
          <p className="switch"><button type="button" onClick={() => navigate('/login')}>Back to sign in</button></p>
        </form>
      </div>
    </main>
  )
}

function ResetPassword() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(false)
  const token = searchParams.get('token') || ''

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (password !== confirm) {
      setError('Passwords do not match')
      return
    }
    setLoading(true)
    setError('')
    try {
      await axios.post('/api/auth/reset-password', { token, password })
      setMessage('Password updated successfully')
    } catch (err) {
      const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null
      setError(typeof detail === 'string' ? detail : 'Could not reset password')
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="auth-page">
      <div className="auth-visual"><Logo /><div className="auth-message"><span className="eyebrow">SECURE RESET</span><h1>Choose a new password.</h1><p>Use at least 8 characters.</p></div></div>
      <div className="auth-form-wrap">
        <form className="auth-form" onSubmit={submit}>
          <h2>Reset password</h2>
          {message && <div className="alert success">{message}</div>}
          {error && <div className="alert error">{error}</div>}
          {!token && <div className="alert error">This reset link is missing a token</div>}
          <label>New password<input required type="password" minLength={8} value={password} onChange={event => setPassword(event.target.value)} /></label>
          <label>Confirm password<input required type="password" minLength={8} value={confirm} onChange={event => setConfirm(event.target.value)} /></label>
          <button className="primary full" disabled={loading || !token}>{loading ? 'Please wait...' : 'Update password'}</button>
          {message && <button type="button" className="secondary" onClick={() => navigate('/login')}>Continue to sign in</button>}
        </form>
      </div>
    </main>
  )
}

function Protected({ children, admin = false, student = false }: { children: ReactNode; admin?: boolean; student?: boolean }) {
  const current = session.get()
  if (!current) return <Navigate to="/login" replace />
  if (admin && current.user.role !== 'admin') return <Navigate to="/dashboard" replace />
  if (student && current.user.role !== 'student') return <Navigate to="/admin" replace />
  return <>{children}</>
}

function Layout({ children }: { children: ReactNode }) {
  const navigate = useNavigate()
  const current = session.get()
  const [menuOpen, setMenuOpen] = useState(false)
  const [notificationsOpen, setNotificationsOpen] = useState(false)
  const [reminders, setReminders] = useState<RevisionReminder[]>([])
  const [remindersLoading, setRemindersLoading] = useState(false)
  const [remindersError, setRemindersError] = useState('')
  const { dark, toggleDark } = useTheme()
  const user = current?.user

  function logout() {
    session.clear()
    navigate('/login')
  }

  async function toggleReminders() {
    const shouldOpen = !notificationsOpen
    setNotificationsOpen(shouldOpen)
    if (!shouldOpen) return
    setRemindersError('')
    setRemindersLoading(true)
    try {
      const { data } = await axios.get<RevisionReminder[]>('/api/personal/reminders', { headers: authHeader() })
      setReminders(data.filter(reminder => reminder.completed_at === null))
    } catch (err) {
      const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null
      setRemindersError(typeof detail === 'string' ? detail : 'Could not load revision reminders')
    } finally {
      setRemindersLoading(false)
    }
  }

  return (
    <div className={dark ? 'app-shell dark' : 'app-shell'}>
      {menuOpen && <button className="sidebar-backdrop" aria-label="Close navigation" onClick={() => setMenuOpen(false)} />}
      <aside className={menuOpen ? 'sidebar open' : 'sidebar'}>
        <Logo />
        <button className="sidebar-close" onClick={() => setMenuOpen(false)} aria-label="Close menu"><X size={20} /></button>
        <nav>
          {user?.role === 'admin' ? (
            <>
              <NavLink to="/admin"><LayoutDashboard size={19} /> Overview</NavLink>
              <NavLink to="/admin/students"><Users size={19} /> Students</NavLink>
              <NavLink to="/admin/courses"><BookOpen size={19} /> Courses</NavLink>
              <NavLink to="/admin/analytics"><BarChart3 size={19} /> Analytics</NavLink>
            </>
          ) : (
            <>
              <NavLink to="/dashboard"><LayoutDashboard size={19} /> Dashboard</NavLink>
              <NavLink to="/materials"><FileText size={19} /> Study materials</NavLink>
              <NavLink to="/courses"><BookOpen size={19} /> Courses</NavLink>
              <NavLink to="/groups"><Users size={19} /> Learning groups</NavLink>
              <NavLink to="/learning"><Brain size={19} /> Quizzes &amp; flashcards</NavLink>
              <NavLink to="/chat"><MessageCircle size={19} /> Study chat</NavLink>
              <NavLink to="/personal"><CalendarDays size={19} /> Analysis &amp; planning</NavLink>
              <NavLink to="/progress"><BarChart3 size={19} /> Progress &amp; badges</NavLink>
              <NavLink to="/profile"><UserRound size={19} /> Profile</NavLink>
              <NavLink to="/settings"><Settings size={19} /> Settings</NavLink>
            </>
          )}
        </nav>
        <button className="logout" onClick={logout}><LogOut size={19} /> Sign out</button>
      </aside>
      <section className="main-area">
        <header className="topbar">
          <button className="icon-button menu-button" onClick={() => setMenuOpen(true)} aria-label="Open menu"><Menu size={22} /></button>
          <div className="topbar-actions">
            <button className="icon-button" onClick={toggleDark} aria-label="Toggle dark mode"><Moon size={19} /></button>
            {user?.role === 'student' && <button className="icon-button" aria-label="Revision reminders" aria-expanded={notificationsOpen} onClick={() => void toggleReminders()}><Bell size={19} /></button>}
            <div className="avatar">{user?.name?.charAt(0).toUpperCase()}</div>
          </div>
          {notificationsOpen && user?.role === 'student' && <div className="notification-popover" role="region" aria-label="Revision reminders">
            <strong>Revision reminders</strong>
            {remindersLoading ? <p role="status">Loading reminders...</p> : remindersError ? <p role="alert">{remindersError}</p> : reminders.length ? reminders.slice(0, 5).map(reminder => (
              <p key={reminder.id}>{reminder.topic} · {reminder.interval_days}-day review · {reminder.is_due ? 'Due now' : `Due ${new Date(reminder.due_at).toLocaleDateString()}`}</p>
            )) : <p>No revision reminders scheduled.</p>}
            <NavLink to="/personal" onClick={() => setNotificationsOpen(false)}>Manage reminders</NavLink>
          </div>}
        </header>
        <main className="content">{children}</main>
      </section>
    </div>
  )
}

function Dashboard() {
  const [materials, setMaterials] = useState<Material[]>([])
  const [materialsLoading, setMaterialsLoading] = useState(true)
  const [materialsError, setMaterialsError] = useState('')
  const [progress, setProgress] = useState<ProgressSummary | null>(null)
  const [progressLoading, setProgressLoading] = useState(true)
  const [progressError, setProgressError] = useState('')
  const current = session.get()?.user

  useEffect(() => {
    axios.get<Material[]>('/api/files/', { headers: authHeader() })
      .then(({ data }) => setMaterials(data))
      .catch(err => {
        const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null
        setMaterialsError(typeof detail === 'string' ? detail : 'Could not load your study materials')
      })
      .finally(() => setMaterialsLoading(false))
    axios.get<ProgressSummary>('/api/progress', { headers: authHeader() })
      .then(({ data }) => setProgress(data))
      .catch(err => {
        const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null
        setProgressError(typeof detail === 'string' ? detail : 'Could not load your progress summary')
      })
      .finally(() => setProgressLoading(false))
  }, [])

  return (
    <div>
      <div className="page-heading"><div><span className="eyebrow">STUDENT OVERVIEW</span><h1>Good to see you, {current?.name?.split(' ')[0]}</h1></div></div>
      {materialsError && <div role="alert" className="alert error">{materialsError}</div>}
      {progressError && <div role="alert" className="alert error">{progressError}</div>}
      <div className="stats-grid">
        <StatCard icon={<FileText />} label="Study materials" value={materialsLoading ? '...' : materialsError ? '—' : String(materials.length)} tone="purple" />
        <StatCard icon={<BookOpen />} label="Completed quizzes" value={progressLoading ? '...' : progress ? String(progress.total_attempts) : '—'} tone="blue" />
        <StatCard icon={<BarChart3 />} label="Average score" value={progressLoading ? '...' : progress?.overall_accuracy === null ? '—' : progress ? `${progress.overall_accuracy}%` : '—'} tone="green" />
        <StatCard icon={<GraduationCap />} label="Current streak" value={progressLoading ? '...' : progress ? `${progress.current_streak} days` : '—'} tone="orange" />
      </div>
      <div className="dashboard-grid">
        <section className="card">
          <div className="card-heading"><div><h2>Recent materials</h2><p>Your latest uploaded resources</p></div><NavLink className="secondary" to="/materials">View all</NavLink></div>
          {materialsLoading ? <div className="empty" role="status">Loading materials...</div> : materialsError ? <div className="empty">Materials could not be displayed.</div> : materials.length ? (
            <div className="material-list">{materials.slice(0, 5).map(file => <div className="material-row" key={file.id}><div className="file-icon"><FileText size={20} /></div><div><strong>{file.title}</strong><span>{file.original_name} · {Math.ceil(file.size_bytes / 1024)} KB</span></div></div>)}</div>
          ) : <div className="empty"><UploadCloud size={30} /><h3>No materials yet</h3><p>Upload a PDF or TXT to begin.</p><NavLink className="primary" to="/materials">Upload material</NavLink></div>}
        </section>
        <section className="card ai-card">
          <span className="eyebrow">AI INSIGHT</span><h2>Your next step</h2>
          <p>{materialsError ? 'Your next step is unavailable until materials load.' : materials.length ? 'Review your uploaded notes and organize them by topic.' : 'Upload study material so the system has real data to analyze.'}</p>
          <AISetupNotice />
        </section>
      </div>
    </div>
  )
}

function StatCard({ icon, label, value, tone }: { icon: ReactNode; label: string; value: string; tone: string }) {
  return <div className="stat-card"><div className={`stat-icon ${tone}`}>{icon}</div><div><span>{label}</span><strong>{value}</strong></div></div>
}

function Materials() {
  const [materials, setMaterials] = useState<Material[]>([])
  const [groups, setGroups] = useState<LearningGroup[]>([])
  const [filterGroup, setFilterGroup] = useState('')
  const [moveTargets, setMoveTargets] = useState<Record<number, string>>({})
  const [loading, setLoading] = useState(true)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  async function load(group = filterGroup) {
    const params: Record<string, string | number | boolean> = {}
    if (group === 'ungrouped') params.ungrouped = true
    else if (group) params.group_id = Number(group)
    try { const { data } = await axios.get('/api/files/', { headers: authHeader(), params }); setMaterials(data) }
    catch { setError('Could not load your materials') }
    finally { setLoading(false) }
  }
  useEffect(() => {
    axios.get('/api/files/', { headers: authHeader() })
      .then(({ data }) => setMaterials(data))
      .catch(() => setError('Could not load your materials'))
      .finally(() => setLoading(false))
    axios.get('/api/groups/', { headers: authHeader() })
      .then(({ data }) => setGroups(data))
      .catch(() => setError('Could not load your learning groups'))
  }, [])

  async function moveFile(file: Material) {
    const selected = moveTargets[file.id] ?? (file.group_id === null ? '' : String(file.group_id))
    try {
      await axios.patch(`/api/files/${file.id}/group`, { group_id: selected ? Number(selected) : null }, { headers: authHeader() })
      setMessage('File group updated')
      await load()
    } catch (err) {
      const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null
      setError(typeof detail === 'string' ? detail : 'Could not move the file')
    }
  }

  async function upload(fileList: FileList | null) {
    if (!fileList?.length) return
    setError(''); setMessage('')
    const form = new FormData()
    form.append('file', fileList[0])
    try {
      await axios.post('/api/files/', form, { headers: { ...authHeader(), 'Content-Type': 'multipart/form-data' } })
      setMessage('Material uploaded successfully')
      await load()
    } catch (err) {
      const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null
      setError(typeof detail === 'string' ? detail : 'Upload failed')
    }
  }

  async function rename(file: Material) {
    const title = window.prompt('Rename material', file.title)
    if (!title?.trim()) return
    try { await axios.patch(`/api/files/${file.id}`, { title: title.trim() }, { headers: authHeader() }); setMessage('Material renamed'); await load() }
    catch { setError('Could not rename the material') }
  }

  async function remove(file: Material) {
    if (!window.confirm(`Delete "${file.title}"?`)) return
    try { await axios.delete(`/api/files/${file.id}`, { headers: authHeader() }); setMessage('Material deleted'); await load() }
    catch { setError('Could not delete the material') }
  }

  return (
    <div>
      <div className="page-heading"><div><span className="eyebrow">YOUR LIBRARY</span><h1>Study materials</h1></div></div>
      {message && <div className="alert success">{message}</div>}
      {error && <div className="alert error">{error}</div>}
      <label className="upload-zone">
        <UploadCloud size={34} />
        <strong>Upload PDF or TXT</strong>
        <span>Maximum file size: 10 MB</span>
        <input type="file" accept=".pdf,.txt,application/pdf,text/plain" onChange={e => upload(e.target.files)} />
      </label>
      <section className="card">
        <div className="card-heading"><div><h2>My files</h2><p>{materials.length} file(s)</p></div><label className="filter-label">Filter by group<select aria-label="Filter files by group" value={filterGroup} onChange={event => { setFilterGroup(event.target.value); void load(event.target.value) }}><option value="">All files</option><option value="ungrouped">Ungrouped</option>{groups.map(group => <option key={group.id} value={group.id}>{group.name}</option>)}</select></label></div>
        {loading ? <div className="empty">Loading...</div> : materials.length ? <div className="table-wrap"><table><thead><tr><th>Name</th><th>Type</th><th>Size</th><th>Group</th><th>Uploaded</th><th>Actions</th></tr></thead><tbody>{materials.map(file => <tr key={file.id}><td><strong>{file.title}</strong></td><td>{file.mime_type === 'application/pdf' ? 'PDF' : 'TXT'}</td><td>{Math.ceil(file.size_bytes / 1024)} KB</td><td><div className="move-control"><select aria-label={`Group for ${file.title}`} value={moveTargets[file.id] ?? (file.group_id === null ? '' : String(file.group_id))} onChange={event => setMoveTargets({ ...moveTargets, [file.id]: event.target.value })}><option value="">Ungrouped</option>{groups.map(group => <option key={group.id} value={group.id}>{group.name}</option>)}</select><button onClick={() => moveFile(file)}>Move</button></div></td><td>{new Date(file.created_at).toLocaleDateString()}</td><td><div className="row-actions"><button onClick={() => rename(file)}>Rename</button><button className="danger" onClick={() => remove(file)}>Delete</button></div></td></tr>)}</tbody></table></div> : <div className="empty"><FileText size={30} /><h3>No study materials</h3></div>}
      </section>
    </div>
  )
}

function Profile() {
  const current = session.get()?.user
  const [form, setForm] = useState({ name: current?.name || '', email: current?.email || '', course: current?.course || '', yearLevel: current?.year_level || '' })
  const [passwordForm, setPasswordForm] = useState({ currentPassword: '', newPassword: '', confirmPassword: '' })
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [passwordMessage, setPasswordMessage] = useState('')
  const [passwordError, setPasswordError] = useState('')
  useEffect(() => {
    axios.get('/api/auth/me', { headers: authHeader() })
      .then(({ data }) => setForm({ name: data.name, email: data.email, course: data.course || '', yearLevel: data.year_level || '' }))
      .catch(() => setError('Could not load your profile'))
  }, [])
  async function save(event: FormEvent) {
    event.preventDefault()
    setMessage('')
    setError('')
    try {
      const { data } = await axios.put('/api/users/me', { name: form.name, course: form.course || null, year_level: form.yearLevel || null }, { headers: authHeader() })
      if (session.get()) session.set(session.get()!.token, data)
      setMessage('Profile saved')
    } catch (err) {
      const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null
      setError(typeof detail === 'string' ? detail : 'Could not save your profile')
    }
  }
  async function changePassword(event: FormEvent) {
    event.preventDefault()
    setPasswordMessage('')
    setPasswordError('')
    if (passwordForm.newPassword !== passwordForm.confirmPassword) {
      setPasswordError('New passwords do not match')
      return
    }
    try {
      const { data } = await axios.put('/api/users/me/password', {
        current_password: passwordForm.currentPassword,
        new_password: passwordForm.newPassword,
      }, { headers: authHeader() })
      setPasswordMessage(data.message)
      setPasswordForm({ currentPassword: '', newPassword: '', confirmPassword: '' })
    } catch (err) {
      const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null
      setPasswordError(typeof detail === 'string' ? detail : 'Could not change password')
    }
  }
  return <div><div className="page-heading"><div><span className="eyebrow">ACCOUNT</span><h1>Profile</h1></div></div><div className="profile-grid"><section className="card profile-card"><form onSubmit={save}>{message && <div className="alert success">{message}</div>}{error && <div className="alert error">{error}</div>}<label>Full name<input required minLength={2} value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} /></label><label>Email address<input type="email" value={form.email} readOnly /></label><label>Course<input value={form.course} onChange={e => setForm({ ...form, course: e.target.value })} /></label><label>Year level<input value={form.yearLevel} onChange={e => setForm({ ...form, yearLevel: e.target.value })} /></label><button className="primary" type="submit">Save changes</button></form></section><section className="card profile-card"><form onSubmit={changePassword}><h2>Change password</h2>{passwordMessage && <div className="alert success">{passwordMessage}</div>}{passwordError && <div className="alert error">{passwordError}</div>}<label>Current password<input required type="password" value={passwordForm.currentPassword} onChange={e => setPasswordForm({ ...passwordForm, currentPassword: e.target.value })} /></label><label>New password<input required type="password" minLength={8} value={passwordForm.newPassword} onChange={e => setPasswordForm({ ...passwordForm, newPassword: e.target.value })} /></label><label>Confirm new password<input required type="password" minLength={8} value={passwordForm.confirmPassword} onChange={e => setPasswordForm({ ...passwordForm, confirmPassword: e.target.value })} /></label><button className="primary" type="submit">Change password</button></form></section></div></div>
}

function SettingsPage() {
  const { dark, toggleDark } = useTheme()
  return <div><div className="page-heading"><h1>Settings</h1></div><section className="card settings-card"><div><strong>Dark mode</strong><p>Switch between light and dark appearance.</p></div><button type="button" aria-label="Toggle dark mode" aria-pressed={dark} className={dark ? 'toggle on' : 'toggle'} onClick={toggleDark}><span /></button></section></div>
}

function AdminDashboard() {
  const [students, setStudents] = useState<User[]>([])
  const [courseCount, setCourseCount] = useState<number | null>(null)
  const [loading, setLoading] = useState(true)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [studentsError, setStudentsError] = useState('')
  useEffect(() => {
    axios.get<User[]>('/api/admin/students', { headers: authHeader() })
      .then(({ data }) => setStudents(data))
      .catch(err => {
        const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null
        setStudentsError(typeof detail === 'string' ? detail : 'Could not load students')
      })
      .finally(() => setLoading(false))
    axios.get('/api/courses/', { headers: authHeader() }).then(({ data }) => setCourseCount(data.length)).catch(() => setError('Could not load course count'))
  }, [])
  async function setStatus(student: User) {
    setMessage('')
    setError('')
    try {
      const { data } = await axios.patch(`/api/admin/students/${student.id}/status?active=${student.is_active === false}`, null, { headers: authHeader() })
      setStudents(items => items.map(item => item.id === data.id ? data : item))
      setMessage(`${data.name} is now ${data.is_active ? 'active' : 'inactive'}`)
    } catch (err) {
      const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null
      setError(typeof detail === 'string' ? detail : 'Could not update student status')
    }
  }
  return <div><div className="page-heading"><div><span className="eyebrow">ADMIN OVERVIEW</span><h1>System dashboard</h1></div></div>{message && <div className="alert success">{message}</div>}{error && <div role="alert" className="alert error">{error}</div>}{studentsError && <div role="alert" className="alert error">{studentsError}</div>}<div className="stats-grid"><StatCard icon={<Users />} label="Registered students" value={loading ? '...' : studentsError ? '—' : String(students.length)} tone="purple" /><StatCard icon={<BookOpen />} label="Courses" value={courseCount === null ? '...' : String(courseCount)} tone="blue" /></div><section className="card"><div className="card-heading"><h2>Students</h2></div>{loading ? <div className="empty" role="status">Loading...</div> : studentsError ? <div className="empty">Student records could not be displayed.</div> : <div className="table-wrap"><table><thead><tr><th>Name</th><th>Email</th><th>Course</th><th>Year</th><th>Status</th><th>Action</th></tr></thead><tbody>{students.map(student => <tr key={student.id}><td><strong>{student.name}</strong></td><td>{student.email}</td><td>{student.course || '—'}</td><td>{student.year_level || '—'}</td><td>{student.is_active === false ? 'Inactive' : 'Active'}</td><td><button className={student.is_active === false ? 'primary' : 'secondary'} onClick={() => setStatus(student)}>{student.is_active === false ? 'Activate' : 'Deactivate'}</button></td></tr>)}</tbody></table></div>}</section></div>
}

function AdminCourses() {
  const emptyForm = { name: '', code: '', description: '', is_active: true }
  const [courses, setCourses] = useState<Course[]>([])
  const [form, setForm] = useState(emptyForm)
  const [editingId, setEditingId] = useState<number | null>(null)
  const [query, setQuery] = useState('')
  const [search, setSearch] = useState('')
  const [selectedFiles, setSelectedFiles] = useState<Record<number, File | undefined>>({})
  const [syllabus, setSyllabus] = useState<Record<number, Syllabus | null>>({})
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  async function load(searchTerm = search) {
    setLoading(true)
    try {
      const { data } = await axios.get('/api/courses/', { headers: authHeader(), params: searchTerm ? { q: searchTerm } : {} })
      setCourses(data)
    } catch {
      setError('Could not load courses')
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => {
    axios.get('/api/courses/', { headers: authHeader() })
      .then(({ data }) => setCourses(data))
      .catch(() => setError('Could not load courses'))
      .finally(() => setLoading(false))
  }, [])

  async function saveCourse(event: FormEvent) {
    event.preventDefault()
    setBusy(true); setError(''); setMessage('')
    try {
      if (editingId === null) {
        await axios.post('/api/courses/', form, { headers: authHeader() })
        setMessage('Course created')
      } else {
        await axios.put(`/api/courses/${editingId}`, form, { headers: authHeader() })
        setMessage('Course updated')
      }
      setForm(emptyForm); setEditingId(null); await load()
    } catch (err) {
      const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null
      setError(typeof detail === 'string' ? detail : 'Could not save the course')
    } finally {
      setBusy(false)
    }
  }

  async function deleteCourse(course: Course) {
    if (!window.confirm(`Delete course "${course.name}" and its syllabus?`)) return
    setError(''); setMessage('')
    try {
      await axios.delete(`/api/courses/${course.id}`, { headers: authHeader() })
      setMessage('Course deleted'); await load()
    } catch (err) {
      const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null
      setError(typeof detail === 'string' ? detail : 'Could not delete the course')
    }
  }

  async function uploadSyllabus(course: Course) {
    const file = selectedFiles[course.id]
    if (!file) { setError('Choose a PDF or TXT syllabus first'); return }
    const data = new FormData()
    data.append('file', file)
    setError(''); setMessage('')
    try {
      await axios.put(`/api/courses/${course.id}/syllabus`, data, { headers: { ...authHeader(), 'Content-Type': 'multipart/form-data' } })
      setSelectedFiles({ ...selectedFiles, [course.id]: undefined })
      setMessage('Syllabus uploaded'); await load()
    } catch (err) {
      const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null
      setError(typeof detail === 'string' ? detail : 'Could not upload syllabus')
    }
  }

  async function viewSyllabus(course: Course) {
    setError('')
    try {
      const { data } = await axios.get(`/api/courses/${course.id}/syllabus`, { headers: authHeader() })
      setSyllabus({ ...syllabus, [course.id]: data })
    } catch (err) {
      const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null
      setError(typeof detail === 'string' ? detail : 'Could not load syllabus')
    }
  }

  async function deleteSyllabus(course: Course) {
    if (!window.confirm(`Delete the syllabus for "${course.name}"?`)) return
    try {
      await axios.delete(`/api/courses/${course.id}/syllabus`, { headers: authHeader() })
      setSyllabus({ ...syllabus, [course.id]: null })
      setMessage('Syllabus deleted'); await load()
    } catch (err) {
      const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null
      setError(typeof detail === 'string' ? detail : 'Could not delete syllabus')
    }
  }

  return <div>
    <div className="page-heading"><div><span className="eyebrow">ADMINISTRATION</span><h1>Course management</h1></div></div>
    {message && <div className="alert success">{message}</div>}{error && <div className="alert error">{error}</div>}
    <section className="card admin-course-form"><h2>{editingId === null ? 'Create course' : 'Edit course'}</h2><form onSubmit={saveCourse}>
      <label>Course name<input required minLength={2} maxLength={160} value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} /></label>
      <label>Course code<input required minLength={2} maxLength={40} value={form.code} onChange={e => setForm({ ...form, code: e.target.value })} /></label>
      <label>Description<textarea maxLength={4000} value={form.description} onChange={e => setForm({ ...form, description: e.target.value })} /></label>
      <label className="checkbox-label"><input type="checkbox" checked={form.is_active} onChange={e => setForm({ ...form, is_active: e.target.checked })} /> Active and visible to students</label>
      <div className="row-actions"><button className="primary" disabled={busy}>{busy ? 'Saving...' : editingId === null ? 'Create course' : 'Save course'}</button>{editingId !== null && <button type="button" className="secondary" onClick={() => { setEditingId(null); setForm(emptyForm) }}>Cancel edit</button>}</div>
    </form></section>
    <section className="card course-list-card">
      <div className="card-heading"><div><h2>Courses</h2><p>{courses.length} result(s)</p></div><form className="search-form" onSubmit={event => { event.preventDefault(); setSearch(query.trim()); void load(query.trim()) }}><input aria-label="Search courses" placeholder="Search name, code or description" value={query} onChange={event => setQuery(event.target.value)} /><button className="secondary" type="submit">Search</button><button className="secondary" type="button" onClick={() => { setQuery(''); setSearch(''); void load('') }}>Clear</button></form></div>
      {loading ? <div className="empty">Loading courses...</div> : courses.length === 0 ? <div className="empty">No courses found</div> : <div className="table-wrap"><table><thead><tr><th>Course</th><th>Details</th><th>Syllabus</th><th>Actions</th></tr></thead><tbody>{courses.map(course => <tr key={course.id}><td><strong>{course.name}</strong><br /><span>{course.code} · {course.is_active ? 'Active' : 'Inactive'}</span></td><td>{course.description || '—'}</td><td><div className="syllabus-controls"><input aria-label={`Syllabus file for ${course.name}`} type="file" accept=".pdf,.txt,application/pdf,text/plain" onChange={event => setSelectedFiles({ ...selectedFiles, [course.id]: event.target.files?.[0] })} /><button className="primary" onClick={() => uploadSyllabus(course)}>{course.has_syllabus ? 'Replace syllabus' : 'Upload syllabus'}</button>{course.has_syllabus && <><button className="secondary" onClick={() => viewSyllabus(course)}>Read</button><button className="danger" onClick={() => deleteSyllabus(course)}>Delete syllabus</button></>}</div>{syllabus[course.id] && <div className="syllabus-preview"><strong>{syllabus[course.id]?.original_name}</strong><pre>{syllabus[course.id]?.extracted_text}</pre><button className="secondary" onClick={() => setSyllabus({ ...syllabus, [course.id]: null })}>Close syllabus</button></div>}</td><td><div className="row-actions"><button className="secondary" onClick={() => { setEditingId(course.id); setForm({ name: course.name, code: course.code, description: course.description, is_active: course.is_active }) }}>Edit</button><button className="danger" onClick={() => deleteCourse(course)}>Delete</button></div></td></tr>)}</tbody></table></div>}
    </section>
  </div>
}

function StudentCourses() {
  const [courses, setCourses] = useState<Course[]>([])
  const [query, setQuery] = useState('')
  const [search, setSearch] = useState('')
  const [syllabus, setSyllabus] = useState<Record<number, Syllabus | null>>({})
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  async function load(term = search) {
    setLoading(true)
    try { const { data } = await axios.get('/api/courses/', { headers: authHeader(), params: term ? { q: term } : {} }); setCourses(data) }
    catch { setError('Could not load courses') }
    finally { setLoading(false) }
  }
  useEffect(() => {
    axios.get('/api/courses/', { headers: authHeader() })
      .then(({ data }) => setCourses(data))
      .catch(() => setError('Could not load courses'))
      .finally(() => setLoading(false))
  }, [])
  async function toggleEnrollment(course: Course) {
    setError(''); setMessage('')
    try {
      if (course.enrolled) {
        await axios.delete(`/api/courses/${course.id}/enroll`, { headers: authHeader() })
        setMessage(`Left ${course.name}`)
      } else {
        await axios.post(`/api/courses/${course.id}/enroll`, {}, { headers: authHeader() })
        setMessage(`Joined ${course.name}`)
      }
      await load()
    } catch (err) {
      const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null
      setError(typeof detail === 'string' ? detail : 'Could not update course enrollment')
    }
  }
  async function readSyllabus(course: Course) {
    setError('')
    try { const { data } = await axios.get(`/api/courses/${course.id}/syllabus`, { headers: authHeader() }); setSyllabus({ ...syllabus, [course.id]: data }) }
    catch (err) {
      const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null
      setError(typeof detail === 'string' ? detail : 'Could not load syllabus')
    }
  }
  return <div><div className="page-heading"><span className="eyebrow">LEARNING</span><h1>Courses</h1></div>{message && <div className="alert success">{message}</div>}{error && <div className="alert error">{error}</div>}<form className="search-form course-search" onSubmit={event => { event.preventDefault(); setSearch(query.trim()); void load(query.trim()) }}><input aria-label="Search courses" placeholder="Search courses" value={query} onChange={event => setQuery(event.target.value)} /><button className="primary">Search</button><button className="secondary" type="button" onClick={() => { setQuery(''); setSearch(''); void load('') }}>Clear</button></form>{loading ? <div className="card empty">Loading courses...</div> : courses.length ? <div className="course-grid">{courses.map(course => <article className="card course-card" key={course.id}><span className="eyebrow">{course.code}</span><h2>{course.name}</h2><p>{course.description || 'Course information provided by your administrator.'}</p><div className="course-actions"><button className={course.enrolled ? 'secondary' : 'primary'} onClick={() => toggleEnrollment(course)}>{course.enrolled ? 'Leave course' : 'Join course'}</button>{course.has_syllabus && <button className="secondary" onClick={() => readSyllabus(course)}>Read syllabus</button>}</div>{syllabus[course.id] && <div className="syllabus-preview"><strong>{syllabus[course.id]?.original_name}</strong><pre>{syllabus[course.id]?.extracted_text}</pre><button className="secondary" onClick={() => setSyllabus({ ...syllabus, [course.id]: null })}>Close syllabus</button></div>}</article>)}</div> : <div className="card empty">No courses are available.</div>}</div>
}

function LearningGroups() {
  const [groups, setGroups] = useState<LearningGroup[]>([])
  const [name, setName] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  async function load() {
    try { const { data } = await axios.get('/api/groups/', { headers: authHeader() }); setGroups(data) }
    catch (err) {
      const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null
      setError(typeof detail === 'string' ? detail : 'Could not load your groups')
    } finally { setLoading(false) }
  }
  useEffect(() => {
    axios.get('/api/groups/', { headers: authHeader() })
      .then(({ data }) => setGroups(data))
      .catch(err => {
        const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null
        setError(typeof detail === 'string' ? detail : 'Could not load your groups')
      })
      .finally(() => setLoading(false))
  }, [])
  async function create(event: FormEvent) {
    event.preventDefault()
    setError(''); setMessage('')
    try { await axios.post('/api/groups/', { name }, { headers: authHeader() }); setName(''); setMessage('Group created'); await load() }
    catch (err) {
      const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null
      setError(typeof detail === 'string' ? detail : 'Could not create group')
    }
  }
  async function rename(group: LearningGroup) {
    const nextName = window.prompt('Rename learning group', group.name)
    if (!nextName?.trim()) return
    try { await axios.patch(`/api/groups/${group.id}`, { name: nextName.trim() }, { headers: authHeader() }); setMessage('Group renamed'); await load() }
    catch (err) {
      const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null
      setError(typeof detail === 'string' ? detail : 'Could not rename group')
    }
  }
  async function remove(group: LearningGroup) {
    if (!window.confirm(`Delete "${group.name}"? Its files will remain ungrouped.`)) return
    try { await axios.delete(`/api/groups/${group.id}`, { headers: authHeader() }); setMessage('Group deleted; its files are now ungrouped'); await load() }
    catch (err) {
      const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null
      setError(typeof detail === 'string' ? detail : 'Could not delete group')
    }
  }
  return <div><div className="page-heading"><span className="eyebrow">YOUR ORGANIZATION</span><h1>Learning groups</h1></div>{message && <div className="alert success">{message}</div>}{error && <div className="alert error">{error}</div>}<section className="card group-create"><h2>Create a private group</h2><form onSubmit={create}><label>Group name<input required minLength={1} maxLength={120} value={name} onChange={event => setName(event.target.value)} placeholder="e.g. Biology revision" /></label><button className="primary">Create group</button></form></section><section className="card"><h2>My groups</h2>{loading ? <div className="empty">Loading groups...</div> : groups.length ? <div className="group-list">{groups.map(group => <div className="group-row" key={group.id}><div><strong>{group.name}</strong><span>Private learning group</span></div><div className="row-actions"><button className="secondary" onClick={() => rename(group)}>Rename</button><button className="danger" onClick={() => remove(group)}>Delete</button></div></div>)}</div> : <div className="empty">You have not created any groups yet.</div>}</section></div>
}

function Landing() {
  const navigate = useNavigate()
  return <main className="landing"><header><Logo /><div><button className="secondary" onClick={() => navigate('/login')}>Log in</button><button className="primary" onClick={() => navigate('/register')}>Register</button></div></header><section className="hero-section"><span className="eyebrow">AGENTIC AI LEARNING PLATFORM</span><h1>Turn study effort into<br /><em>measurable progress.</em></h1><p>Agentic LMS analyzes your study materials and learning activity to identify strengths, close knowledge gaps, and guide a personalized study journey.</p><div><button className="primary" onClick={() => navigate('/register')}>Register now</button><button className="secondary" onClick={() => navigate('/login')}>Log in</button></div></section></main>
}

export default function App() {
  return <BrowserRouter><ThemeProvider><Routes><Route path="/" element={<Landing />} /><Route path="/login" element={<AuthPage mode="login" />} /><Route path="/register" element={<AuthPage mode="register" />} /><Route path="/forgot-password" element={<ForgotPassword />} /><Route path="/reset-password" element={<ResetPassword />} /><Route path="/dashboard" element={<Protected><Layout><Dashboard /></Layout></Protected>} /><Route path="/materials" element={<Protected><Layout><Materials /></Layout></Protected>} /><Route path="/courses" element={<Protected><Layout><StudentCourses /></Layout></Protected>} /><Route path="/groups" element={<Protected><Layout><LearningGroups /></Layout></Protected>} /><Route path="/learning" element={<Protected student><Layout><LearningHub /></Layout></Protected>} /><Route path="/chat" element={<Protected student><Layout><StudyChat /></Layout></Protected>} /><Route path="/personal" element={<Protected student><Layout><PersonalLearning /></Layout></Protected>} /><Route path="/profile" element={<Protected><Layout><Profile /></Layout></Protected>} /><Route path="/progress" element={<Protected student><Layout><Suspense fallback={<div className="empty" role="status">Loading progress page...</div>}><ProgressDashboard /></Suspense></Layout></Protected>} /><Route path="/settings" element={<Protected><Layout><SettingsPage /></Layout></Protected>} /><Route path="/admin" element={<Protected admin><Layout><AdminDashboard /></Layout></Protected>} /><Route path="/admin/students" element={<Protected admin><Layout><AdminDashboard /></Layout></Protected>} /><Route path="/admin/courses" element={<Protected admin><Layout><AdminCourses /></Layout></Protected>} /><Route path="/admin/analytics" element={<Protected admin><Layout><Suspense fallback={<div className="empty" role="status">Loading analytics page...</div>}><AdminAnalytics /></Suspense></Layout></Protected>} /><Route path="*" element={<Navigate to="/" replace />} /></Routes></ThemeProvider></BrowserRouter>
}
