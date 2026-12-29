
import { useEffect, useRef, useState } from 'react'
import {
  UploadCloud,
  MessageSquare,
  Files,
  LogOut,
  Sparkles,
  Send,
  Trash2,
  ShieldCheck,
  Building2,
  Plus,
  RefreshCw
} from 'lucide-react'
import api from './api'

const initialForm = {
  name: '',
  email: '',
  password: '',
  organization_name: ''
}

function renderInlineMarkdown(text) {
  const tokens = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g)

  return tokens.map((token, index) => {
    if (token.startsWith('**') && token.endsWith('**')) {
      return <strong key={index}>{token.slice(2, -2)}</strong>
    }

    if (token.startsWith('`') && token.endsWith('`')) {
      return <code key={index}>{token.slice(1, -1)}</code>
    }

    return token
  })
}

function MessageBody({ content }) {
  return (
    <div className="message-content">
      {String(content || '').split(/\r?\n/).map((line, index) => {
        const trimmed = line.trim()

        if (!trimmed) {
          return <div className="message-paragraph-gap" key={index} />
        }

        if (/^#{1,3}\s/.test(trimmed)) {
          const heading = trimmed.replace(/^#{1,3}\s*/, '')
          return <h4 key={index}>{renderInlineMarkdown(heading)}</h4>
        }

        if (/^[-*]\s+/.test(trimmed)) {
          return (
            <div className="message-list-item" key={index}>
              <span aria-hidden="true">•</span>
              <div>{renderInlineMarkdown(trimmed.replace(/^[-*]\s+/, ''))}</div>
            </div>
          )
        }

        const ordered = trimmed.match(/^(\d+)\.\s+(.*)$/)
        if (ordered) {
          return (
            <div className="message-list-item" key={index}>
              <span>{ordered[1]}.</span>
              <div>{renderInlineMarkdown(ordered[2])}</div>
            </div>
          )
        }

        return <p key={index}>{renderInlineMarkdown(trimmed)}</p>
      })}
    </div>
  )
}
export default function App() {
  const [user, setUser] = useState(() =>
    JSON.parse(localStorage.getItem('nexus_user') || 'null')
  )
  const [mode, setMode] = useState('login')
  const [form, setForm] = useState(initialForm)
  const [tab, setTab] = useState('chat')
  const [docs, setDocs] = useState([])
  const [question, setQuestion] = useState('')
  const [messages, setMessages] = useState([])
  const [conversationId, setConversationId] = useState(null)
  const [conversations, setConversations] = useState([])
  const [busy, setBusy] = useState(false)
  const [historyLoading, setHistoryLoading] = useState(false)
  const [deletingConversationId, setDeletingConversationId] = useState(null)
  const [error, setError] = useState('')
  const [openingConversationId, setOpeningConversationId] = useState(null)
  const messagesEndRef = useRef(null)

  // ---------------- AUTHENTICATION ----------------

  const saveAuth = data => {
    localStorage.setItem('nexus_token', data.access_token)
    localStorage.setItem('nexus_user', JSON.stringify(data.user))
    setUser(data.user)
    setError('')
  }

  const logout = () => {
    localStorage.removeItem('nexus_token')
    localStorage.removeItem('nexus_user')

    setUser(null)
    setMessages([])
    setConversationId(null)
    setConversations([])
    setDocs([])
    setQuestion('')
    setError('')
  }

  // ---------------- DOCUMENTS ----------------

  const loadDocs = async () => {
    try {
      const { data } = await api.get('/documents')
      setDocs(data)
    } catch (e) {
      console.error('Document loading failed:', e)
      setError(
        e.response?.data?.detail || 'Could not load documents'
      )
    }
  }

  const upload = async e => {
    const file = e.target.files?.[0]
    if (!file) return

    const body = new FormData()
    body.append('file', file)

    setBusy(true)
    setError('')

    try {
      const { data } = await api.post('/documents/upload', body)
      console.log('Document uploaded:', data)
      await loadDocs()
    } catch (e) {
      console.error('Upload failed:', e)
      setError(
        e.response?.data?.detail || 'Upload failed'
      )
    } finally {
      setBusy(false)
      e.target.value = ''
    }
  }

  const remove = async id => {
    try {
      await api.delete(`/documents/${id}`)
      await loadDocs()
    } catch (e) {
      console.error('Document deletion failed:', e)
      setError(
        e.response?.data?.detail || 'Delete failed'
      )
    }
  }

  // ---------------- CONVERSATION HISTORY ----------------

  const loadHistory = async () => {
    setHistoryLoading(true)

    try {
      const { data } = await api.get('/chat/history')
      setConversations(data)
    } catch (e) {
      console.error('History loading failed:', e)
    } finally {
      setHistoryLoading(false)
    }
  }

  const newChat = () => {
    setConversationId(null)
    setMessages([])
    setQuestion('')
    setError('')
    setTab('chat')
  }

  const openConversation = async conversation => {
    if (busy || openingConversationId) return

    setOpeningConversationId(conversation.id)
    setMessages([])
    setConversationId(conversation.id)
    setQuestion('')
    setError('')
    setTab('chat')

    try {
      const { data } = await api.get(`/chat/history/${conversation.id}`)
      setMessages(data.messages || [])
    } catch (e) {
      setError(
        e.response?.data?.detail ||
        'Could not open this conversation. Please try again.'
      )
    } finally {
      setOpeningConversationId(null)
    }
  }

  // Delete an individual conversation and its messages.
  const deleteConversation = async (id, title) => {
    if (deletingConversationId || busy) return

    const confirmed = window.confirm(
      `Delete "${title || 'this conversation'}"? This action cannot be undone.`
    )

    if (!confirmed) return

    setDeletingConversationId(id)
    setError('')

    try {
      await api.delete(`/chat/history/${id}`)

      // Remove the deleted conversation from the sidebar.
      setConversations(previous =>
        previous.filter(conversation => conversation.id !== id)
      )

      // Reset the chat if the deleted conversation was open.
      if (conversationId === id) {
        setConversationId(null)
        setMessages([])
        setQuestion('')
        setTab('chat')
      }
    } catch (e) {
      console.error('Conversation deletion failed:', e)
      setError(
        e.response?.data?.detail ||
        'Could not delete conversation. Please try again.'
      )
    } finally {
      setDeletingConversationId(null)
    }
  }

  // Load documents and history after login.
  useEffect(() => {
    if (user) {
      loadDocs()
      loadHistory()
    }
  }, [user])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages, busy])

  // ---------------- LOGIN / REGISTER ----------------

  const authenticate = async e => {
    e.preventDefault()
    setBusy(true)
    setError('')

    try {
      const endpoint =
        mode === 'login' ? '/auth/login' : '/auth/register'

      const payload =
        mode === 'login'
          ? {
              email: form.email,
              password: form.password
            }
          : form

      const { data } = await api.post(endpoint, payload)
      saveAuth(data)
    } catch (e) {
      console.error('Authentication failed:', e)

      setError(
        e.response?.data?.detail || 'Authentication failed'
      )
    } finally {
      setBusy(false)
    }
  }

  // ---------------- AI CHAT ----------------

  const ask = async e => {
    e.preventDefault()

    if (!question.trim() || busy) return

    const q = question.trim()
    const pendingId = `pending-${Date.now()}`

    setQuestion('')
    setError('')
    setMessages(previous => [
      ...previous,
      { id: `user-${pendingId}`, role: 'user', content: q },
      {
        id: pendingId,
        role: 'assistant',
        content: 'Searching your documents and preparing a cited answer…',
        pending: true
      }
    ])
    setBusy(true)

    try {
      const { data } = await api.post(
        '/chat',
        {
          question: q,
          conversation_id: conversationId
        },
        {
          timeout: 120000
        }
      )

      setConversationId(data.conversation_id)
      setMessages(previous =>
        previous.map(message =>
          message.id === pendingId
            ? {
                id: data.message_id,
                role: 'assistant',
                content: data.answer,
                sources: data.sources || []
              }
            : message
        )
      )

      // Update sidebar metadata locally instead of reloading every chat.
      setConversations(previous => {
        const existing = previous.find(
          conversation => conversation.id === data.conversation_id
        )
        const item = {
          id: data.conversation_id,
          title: existing?.title || q.slice(0, 80)
        }
        return [
          item,
          ...previous.filter(
            conversation => conversation.id !== data.conversation_id
          )
        ].slice(0, 50)
      })

      if (data.persistence_warning) {
        setError(data.persistence_warning)
      }
    } catch (e) {
      console.error('Chat request failed:', e)
      const detail = e.response?.data?.detail
      const message =
        (typeof detail === 'string' ? detail : detail?.message) ||
        e.response?.data?.message ||
        'NexusAI could not complete this request. Please try again.'

      if (detail && typeof detail === 'object' && detail.conversation_id) {
        setConversationId(detail.conversation_id)
        setConversations(previous => {
          const existing = previous.find(
            conversation => conversation.id === detail.conversation_id
          )
          const item = {
            id: detail.conversation_id,
            title: existing?.title || q.slice(0, 80)
          }
          return [
            item,
            ...previous.filter(
              conversation => conversation.id !== detail.conversation_id
            )
          ].slice(0, 50)
        })
      }

      setMessages(previous =>
        previous.map(item =>
          item.id === pendingId
            ? {
                ...item,
                pending: false,
                failed: true,
                content: message
              }
            : item
        )
      )
      // Keep the error in the assistant bubble only; the composer retains
      // the question so the user can retry after a temporary provider error.
      setError('')
      setQuestion(q)
    } finally {
      setBusy(false)
    }
  }

  // ---------------- LOGIN SCREEN ----------------

  if (!user) {
    return (
      <main className="auth-wrap">
        <section className="auth-card">

          <div className="brand">
            <div className="brand-icon">
              <Sparkles size={22} />
            </div>

            <div>
              <h1>NexusAI</h1>
              <p>Enterprise Knowledge Intelligence</p>
            </div>
          </div>

          <h2>
            {mode === 'login'
              ? 'Welcome back'
              : 'Create your workspace'}
          </h2>

          <p className="muted">
            Ask questions across your organization's knowledge.
          </p>

          <form onSubmit={authenticate} className="stack">

            {mode === 'register' && (
              <>
                <input
                  required
                  placeholder="Your name"
                  value={form.name}
                  onChange={e =>
                    setForm({ ...form, name: e.target.value })
                  }
                />

                <input
                  required
                  placeholder="Organization name"
                  value={form.organization_name}
                  onChange={e =>
                    setForm({
                      ...form,
                      organization_name: e.target.value
                    })
                  }
                />
              </>
            )}

            <input
              required
              type="email"
              placeholder="Work email"
              value={form.email}
              onChange={e =>
                setForm({ ...form, email: e.target.value })
              }
            />

            <input
              required
              minLength="8"
              type="password"
              placeholder="Password (8+ characters)"
              value={form.password}
              onChange={e =>
                setForm({ ...form, password: e.target.value })
              }
            />

            <button className="primary" disabled={busy}>
              {busy
                ? 'Please wait…'
                : mode === 'login'
                  ? 'Sign in'
                  : 'Create account'}
            </button>

          </form>

          <button
            className="link-btn"
            onClick={() =>
              setMode(
                mode === 'login' ? 'register' : 'login'
              )
            }
          >
            {mode === 'login'
              ? 'New here? Create an account'
              : 'Already registered? Sign in'}
          </button>

          {error && <div className="error">{error}</div>}

        </section>
      </main>
    )
  }

  // ---------------- MAIN APPLICATION ----------------

  return (
    <div className="app-shell">

      {/* SIDEBAR */}

      <aside className="sidebar">

        <div className="brand">
          <div className="brand-icon">
            <Sparkles size={20} />
          </div>

          <div>
            <h1>NexusAI</h1>
            <p>Knowledge workspace</p>
          </div>
        </div>

        <div className="org">
          <Building2 size={16} />
          <span>
            {user.organization_id?.slice(0, 8)} workspace
          </span>
        </div>

        <button
          className={tab === 'chat' ? 'nav active' : 'nav'}
          onClick={() => setTab('chat')}
        >
          <MessageSquare size={17} />
          AI Assistant
        </button>

        <button
          className={tab === 'docs' ? 'nav active' : 'nav'}
          onClick={() => setTab('docs')}
        >
          <Files size={17} />
          Knowledge Base
          <span className="count">{docs.length}</span>
        </button>

        {/* NEW CHAT */}

        <button
          className="nav new-chat-btn"
          onClick={newChat}
          disabled={busy || openingConversationId !== null}
        >
          <Plus size={17} />
          New Chat
        </button>

        {/* CONVERSATION HISTORY */}

        <div className="history-section">

          <div className="history-title-row">
            <p className="history-heading">
              RECENT CONVERSATIONS
            </p>

            <button
              className="history-refresh"
              title="Refresh history"
              onClick={loadHistory}
              disabled={historyLoading}
            >
              <RefreshCw
                size={14}
                className={historyLoading ? 'spin' : ''}
              />
            </button>
          </div>

          {historyLoading && conversations.length === 0 && (
            <p className="history-empty">
              Loading conversations...
            </p>
          )}

          {conversations.map(conversation => (
            <div
              key={conversation.id}
              className={
                conversationId === conversation.id
                  ? 'history-item active'
                  : 'history-item'
              }
            >
              <button
                className="history-open-btn"
                onClick={() => openConversation(conversation)}
                disabled={busy || openingConversationId !== null}
                title={conversation.title}
              >
                <MessageSquare size={15} />

                <span>
                  {conversation.title || 'New conversation'}
                </span>
              </button>

              <button
                className="history-delete-btn"
                title="Delete conversation"
                aria-label={`Delete ${conversation.title || 'conversation'}`}
                disabled={
                  deletingConversationId === conversation.id ||
                  busy ||
                  openingConversationId !== null ||
                  deletingConversationId !== null
                }
                onClick={() =>
                  deleteConversation(
                    conversation.id,
                    conversation.title
                  )
                }
              >
                <Trash2 size={15} />
              </button>
            </div>
          ))}

          {!historyLoading && conversations.length === 0 && (
            <p className="history-empty">
              No conversations yet
            </p>
          )}

        </div>

        {/* SIDEBAR BOTTOM */}

        <div className="sidebar-bottom">

          <div className="secure">
            <ShieldCheck size={16} />
            Organization-scoped search
          </div>

          <div className="user-row">

            <div className="avatar">
              {user.name?.[0]?.toUpperCase()}
            </div>

            <div className="user-meta">
              <b>{user.name}</b>
              <small>{user.role}</small>
            </div>

            <button
              title="Sign out"
              className="icon-btn"
              onClick={logout}
            >
              <LogOut size={17} />
            </button>

          </div>
        </div>

      </aside>

      {/* MAIN CONTENT */}

      <main className="main">

        <header className="topbar">

          <div>
            <span className="eyebrow">
              WORKSPACE / {tab.toUpperCase()}
            </span>

            <h2>
              {tab === 'chat'
                ? 'Knowledge Assistant'
                : 'Knowledge Base'}
            </h2>
          </div>

          <div className="status">
            <i />
            AI workspace
          </div>

        </header>

        {error && (
          <div className="error global-error">
            {error}
            <button onClick={() => setError('')}>×</button>
          </div>
        )}

        {/* KNOWLEDGE BASE */}

        {tab === 'docs' ? (

          <section className="content">

            <div className="section-head">

              <div>
                <h3>Your documents</h3>
                <p className="muted">
                  Upload internal knowledge to make it searchable.
                </p>
              </div>

              <label className="primary upload-btn">
                <UploadCloud size={17} />
                Upload document

                <input
                  hidden
                  type="file"
                  accept=".pdf,.docx,.txt"
                  onChange={upload}
                />
              </label>

            </div>

            <div className="info-banner">
              Supported: PDF, DOCX, TXT · Maximum 20 MB ·
              Scanned PDFs require OCR before upload.
            </div>

            <div className="doc-list">

              {docs.map(d => (
                <div className="doc-row" key={d.id}>

                  <div className="file-icon">
                    <Files />
                  </div>

                  <div className="doc-info">
                    <b>{d.filename}</b>
                    <small>
                      {d.chunk_count} chunks · {d.status}
                    </small>
                  </div>

                  <span
                    className={
                      d.status === 'ready'
                        ? 'pill ready'
                        : 'pill'
                    }
                  >
                    {d.status}
                  </span>

                  <button
                    className="icon-btn danger"
                    onClick={() => remove(d.id)}
                    disabled={d.status === 'processing'}
                    title={d.status === 'processing' ? 'Wait until processing finishes' : 'Delete document'}
                  >
                    <Trash2 size={17} />
                  </button>

                </div>
              ))}

              {!docs.length && (
                <div className="empty">
                  <Files size={34} />
                  <b>No documents yet</b>
                  <p>
                    Upload your first company document to get started.
                  </p>
                </div>
              )}

            </div>

          </section>

        ) : (

          /* AI CHAT */

          <section className="chat-layout">

            {/* MESSAGES */}

            <div className="messages">
      {!messages.length && (
      <div className="chat-intro">

        <div className="hero-icon">
          <Sparkles size={24} />
        </div>

        <h3>
          {conversationId
            ? 'Continue your conversation'
            : 'Ask your company\'s knowledge'}
        </h3>

        <p>
          Get answers grounded in your uploaded documents,
          with source references.
        </p>

        {!messages.length && (
          <div className="suggestions">

            {[
              'What is our leave policy?',
              'Summarize the uploaded documents',
              'What are the key security guidelines?'
            ].map(s => (
              <button
                key={s}
                onClick={() => setQuestion(s)}
              >
                {s} <span>↗</span>
              </button>
            ))}

          </div>
        )}

      </div>
      )}



              {messages.map((m, i) => (

                <div
                  className={`message ${m.role} ${m.failed ? 'failed' : ''}`}
                  key={m.id || i}
                >

                  <div className="message-avatar">
                    {m.role === 'assistant'
                      ? <Sparkles size={16} />
                      : user.name?.[0]?.toUpperCase()}
                  </div>

                  <div className="bubble">

                    <b>
                      {m.role === 'assistant'
                        ? 'NexusAI'
                        : 'You'}
                    </b>

                    <MessageBody content={m.content} />

                    {m.sources?.length > 0 && (

                      <div className="sources">

                        <strong>Retrieved sources</strong>

                        {m.sources.map((s, j) => (

                          <div className="source" key={j}>

                            <span>
                              {s.filename} · page {s.page}
                            </span>

                            <p>
                              {s.text.slice(0, 220)}…
                            </p>

                          </div>

                        ))}

                      </div>

                    )}

                  </div>

                </div>

              ))}

              {openingConversationId && (
                <div className="chat-loading-note">
                  <span className="loader-dot" />
                  Loading conversation…
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>

            {/* MESSAGE COMPOSER */}

            <form className="composer" onSubmit={ask}>

              <textarea
                value={question}
                onChange={e => setQuestion(e.target.value)}
                placeholder="Ask a question about your company's documents… (Enter to send, Shift + Enter for a new line)"
                rows="1"
                disabled={busy}
                onKeyDown={e => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault()
                    ask(e)
                  }
                }}
              />

              <button
                className="send"
                disabled={busy || !question.trim()}
                type="submit"
              >
                <Send size={18} />
              </button>

            </form>

            <p className="disclaimer">
              NexusAI can make mistakes. Verify important
              information against the cited source documents.
            </p>

          </section>

        )}

      </main>

    </div>
  )
}
