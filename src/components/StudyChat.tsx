import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import axios from 'axios'

type Conversation = { id: number; title: string; updated_at: string }
type ChatSource = { source_type: 'file' | 'syllabus'; source_id: string; title: string; page_number: number }
type ChatMessage = {
  id: number
  role: 'user' | 'assistant'
  content: string
  sources: ChatSource[]
  created_at: string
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

export default function StudyChat() {
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [activeId, setActiveId] = useState<number | null>(null)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [loadedConversationId, setLoadedConversationId] = useState<number | null>(null)
  const [draft, setDraft] = useState('')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    axios.get<Conversation[]>('/api/chat/conversations', authConfig())
      .then(({ data }) => {
        if (!active) return
        setConversations(data)
        if (data.length) setActiveId(data[0].id)
      })
      .catch(err => {
        if (active) setError(errorDetail(err, 'Could not load your conversations'))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => { active = false }
  }, [])

  useEffect(() => {
    if (activeId === null) return
    let active = true
    axios.get<ChatMessage[]>(`/api/chat/conversations/${activeId}/messages`, authConfig())
      .then(({ data }) => {
        if (!active) return
        setMessages(data)
        setLoadedConversationId(activeId)
      })
      .catch(err => {
        if (!active) return
        setMessages([])
        setError(errorDetail(err, 'Could not load this conversation'))
        setLoadedConversationId(activeId)
      })
    return () => { active = false }
  }, [activeId])

  async function createConversation() {
    setBusy(true)
    setError('')
    try {
      const { data } = await axios.post<Conversation>('/api/chat/conversations', {}, authConfig())
      setConversations(current => [data, ...current])
      setActiveId(data.id)
    } catch (err) {
      setError(errorDetail(err, 'Could not create a conversation'))
    } finally {
      setBusy(false)
    }
  }

  async function renameConversation(conversation: Conversation) {
    const title = window.prompt('Rename conversation', conversation.title)
    if (!title?.trim()) return
    setBusy(true)
    setError('')
    try {
      const { data } = await axios.patch<Conversation>(
        `/api/chat/conversations/${conversation.id}`,
        { title: title.trim() },
        authConfig(),
      )
      setConversations(current => current.map(item => item.id === data.id ? data : item))
    } catch (err) {
      setError(errorDetail(err, 'Could not rename the conversation'))
    } finally {
      setBusy(false)
    }
  }

  async function deleteConversation(conversation: Conversation) {
    if (!window.confirm(`Delete the "${conversation.title}" conversation and its messages?`)) return
    setBusy(true)
    setError('')
    try {
      await axios.delete(`/api/chat/conversations/${conversation.id}`, authConfig())
      setConversations(current => current.filter(item => item.id !== conversation.id))
      if (activeId === conversation.id) {
        setActiveId(null)
        setMessages([])
        setLoadedConversationId(null)
      }
    } catch (err) {
      setError(errorDetail(err, 'Could not delete the conversation'))
    } finally {
      setBusy(false)
    }
  }

  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (activeId === null || !draft.trim()) return
    const conversationId = activeId
    const message = draft.trim()
    setBusy(true)
    setError('')
    try {
      const { data } = await axios.post<{ user_message: ChatMessage; assistant_message: ChatMessage }>(
        `/api/chat/conversations/${conversationId}/messages`,
        { message },
        authConfig(),
      )
      setMessages(current => [...current, data.user_message, data.assistant_message])
      setDraft('')
    } catch (err) {
      setError(errorDetail(err, 'Could not send your message'))
    } finally {
      setBusy(false)
    }
  }

  const activeConversation = conversations.find(item => item.id === activeId) ?? null
  const loadingMessages = activeId !== null && loadedConversationId !== activeId

  return (
    <div>
      <div className="page-heading"><div><span className="eyebrow">YOUR STUDY COMPANION</span><h1>Study chat</h1></div></div>
      {error && <div className="alert error" role="alert">{error}</div>}
      {loading ? <div className="empty" role="status">Loading conversations...</div> : (
        <div className="chat-layout">
          <section className="card conversation-panel">
            <div className="card-heading"><h2>Conversations</h2><button type="button" className="primary" disabled={busy} onClick={() => void createConversation()}>New chat</button></div>
            {!conversations.length ? <p className="empty">No conversations yet. Start a chat to ask about your materials.</p> : conversations.map(conversation => (
              <div className={conversation.id === activeId ? 'conversation-row active' : 'conversation-row'} key={conversation.id}>
                <button type="button" className="conversation-select" disabled={busy} onClick={() => { setError(''); setActiveId(conversation.id) }}>{conversation.title}</button>
                <button type="button" aria-label={`Rename ${conversation.title}`} disabled={busy} onClick={() => void renameConversation(conversation)}>Rename</button>
                <button type="button" aria-label={`Delete ${conversation.title}`} className="danger" disabled={busy} onClick={() => void deleteConversation(conversation)}>Delete</button>
              </div>
            ))}
          </section>
          <section className="card chat-panel" aria-label="Conversation">
            {activeConversation ? <>
              <div className="chat-heading"><h2>{activeConversation.title}</h2><p>Answers use your own study files and enrolled-course syllabi.</p></div>
              <div className="chat-messages" aria-live="polite">
                {loadingMessages ? <p className="empty" role="status">Loading messages...</p> : messages.length ? messages.map(message => (
                  <article className={`chat-message ${message.role}`} key={message.id}>
                    <strong>{message.role === 'user' ? 'You' : 'Study assistant'}</strong>
                    <p>{message.content}</p>
                    {message.sources.length > 0 && <ul className="chat-sources">{message.sources.map((source, index) => <li key={`${source.source_id}-${source.page_number}-${index}`}><span>{source.source_type === 'file' ? 'File' : 'Syllabus'}:</span> {source.title} · page {source.page_number}</li>)}</ul>}
                  </article>
                )) : <p className="empty">Ask a question about your notes or an enrolled course syllabus.</p>}
              </div>
              <form className="chat-compose" onSubmit={sendMessage}>
                <label htmlFor="chat-message">Your question</label>
                <textarea id="chat-message" required maxLength={2000} value={draft} onChange={event => setDraft(event.target.value)} placeholder="Ask about your notes..." />
                <button className="primary" disabled={busy || loadingMessages || !draft.trim()}>{busy ? 'Sending...' : 'Send message'}</button>
              </form>
            </> : <div className="empty"><h2>No conversation selected</h2><p>Create a conversation to start asking questions.</p></div>}
          </section>
        </div>
      )}
    </div>
  )
}
