import { useCallback, useEffect, useMemo, useState } from 'react'
import { useReducedMotion } from 'motion/react'
import { api, auth, customerApi, setUnauthorizedHandler, type Analytics, type Article, type CustomerAskResult, type CustomerTicket, type EvalLatest, type Macro, type Similar, type Suggestion, type Ticket, type User } from './api'
import { TextEffect } from './components/motion/text-effect'
import { InView } from './components/motion/in-view'
import { BorderTrail } from './components/motion/border-trail'
import { AnimatedNumber } from './components/motion/animated-number'

type View = 'inbox' | 'analytics' | 'kb' | 'quality' | 'new' | 'macros'

const title = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

function ago(iso: string): string {
  const mins = Math.max(1, Math.round((Date.now() - new Date(iso).getTime()) / 60000))
  if (mins < 60) return `${mins}m`
  const hours = Math.round(mins / 60)
  if (hours < 24) return `${hours}h`
  return `${Math.round(hours / 24)}d`
}

function priorityTag(priority: string) {
  if (priority === 'urgent') return 'border-red-200 bg-red-50 text-red-700'
  if (priority === 'high') return 'border-orange-200 bg-orange-50 text-orange-700'
  return 'border-line text-muted'
}

function slaLabel(t: Ticket): { text: string; cls: string } | null {
  if (t.status === 'resolved') return null
  const sla = t.sla
  if (!sla) return null
  if (sla.state === 'breached')
    return { text: 'SLA breached', cls: 'border-red-200 bg-red-50 text-red-700' }
  if (sla.minutes_left === null) return null
  const left = sla.minutes_left >= 120
    ? `${Math.round(sla.minutes_left / 60)}h left`
    : `${sla.minutes_left}m left`
  if (sla.state === 'due_soon')
    return { text: `SLA ${left}`, cls: 'border-amber-200 bg-amber-50 text-amber-800' }
  return { text: `SLA ${left}`, cls: 'border-line text-muted' }
}

function Stars({ rating }: { rating: number }) {
  return (
    <span aria-label={`${rating} out of 5 stars`} className="text-[15px] leading-none">
      {[1, 2, 3, 4, 5].map((n) => (
        <span key={n} className={n <= rating ? 'text-amber-500' : 'text-line'}>★</span>
      ))}
    </span>
  )
}

export default function App() {
  const reduceMotion = useReducedMotion()
  const [user, setUser] = useState<User | null>(null)
  const [authChecked, setAuthChecked] = useState(false)
  const [agents, setAgents] = useState<User[]>([])
  const [view, setView] = useState<View>('inbox')
  const [tickets, setTickets] = useState<Ticket[]>([])
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [detail, setDetail] = useState<Ticket | null>(null)
  const [similar, setSimilar] = useState<Similar[]>([])
  const [similarRetriever, setSimilarRetriever] = useState('')
  const [suggestion, setSuggestion] = useState<Suggestion | null>(null)
  const [suggestionState, setSuggestionState] = useState<'idle' | 'loading' | 'ready' | 'error'>('idle')
  const [trailVisible, setTrailVisible] = useState(false)
  const [replyText, setReplyText] = useState('')
  const [usedAi, setUsedAi] = useState(false)
  const [filter, setFilter] = useState('all')
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [toast, setToast] = useState('')
  const [mobileDetail, setMobileDetail] = useState(false)
  const [replyMode, setReplyMode] = useState<'reply' | 'note'>('reply')
  const [macros, setMacros] = useState<Macro[]>([])

  const showToast = (msg: string) => {
    setToast(msg)
    window.setTimeout(() => setToast(''), 3200)
  }

  useEffect(() => {
    setUnauthorizedHandler(() => setUser(null))
    if (!auth.token()) {
      setAuthChecked(true)
      return
    }
    api.me()
      .then(setUser)
      .catch(() => auth.clear())
      .finally(() => setAuthChecked(true))
  }, [])

  useEffect(() => {
    if (user) {
      api.agents().then(setAgents).catch(() => setAgents([]))
      api.macros().then(setMacros).catch(() => setMacros([]))
    }
  }, [user])

  async function logout() {
    try { await api.logout() } catch { /* token already gone */ }
    auth.clear()
    setUser(null)
    setDetail(null)
    setTickets([])
    setSelectedId(null)
  }

  const loadTickets = useCallback(async () => {
    const params: Record<string, string> = {}
    if (filter === 'mine') params.assignee = 'me'
    else if (filter === 'unassigned') params.assignee = 'unassigned'
    else if (filter !== 'all') params.status = filter
    if (query.trim()) params.q = query.trim()
    const data = await api.tickets(params)
    setTickets(data)
    return data
  }, [filter, query])

  useEffect(() => {
    if (!user) return
    setLoading(true)
    loadTickets()
      .then((data) => {
        if (data.length && selectedId === null) setSelectedId(data[0].id)
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loadTickets, user])

  useEffect(() => {
    if (selectedId === null || !user) return
    setSuggestion(null)
    setSuggestionState('idle')
    setReplyText('')
    setUsedAi(false)
    api.ticket(selectedId).then(setDetail).catch((e) => setError(e.message))
    api.similar(selectedId).then((r) => { setSimilar(r.results); setSimilarRetriever(r.retriever) }).catch(() => setSimilar([]))
  }, [selectedId, user])

  const counts = useMemo(() => ({
    all: tickets.length,
    open: tickets.filter((t) => t.status === 'open').length,
  }), [tickets])

  async function getSuggestion() {
    if (!detail) return
    setSuggestionState('loading')
    try {
      setSuggestion(await api.suggestion(detail.id))
      setSuggestionState('ready')
      setTrailVisible(!reduceMotion)
    } catch {
      setSuggestionState('error')
    }
  }

  async function sendReply() {
    if (!detail || !replyText.trim()) return
    if (replyMode === 'note') {
      await api.note(detail.id, replyText.trim())
      setReplyText('')
      setDetail(await api.ticket(detail.id))
      showToast('Internal note saved')
      return
    }
    await api.reply(detail.id, replyText.trim(), usedAi)
    setReplyText('')
    setUsedAi(false)
    setSuggestion(null)
    setSuggestionState('idle')
    setDetail(await api.ticket(detail.id))
    await loadTickets()
    showToast('Reply sent')
  }

  async function toggleResolve() {
    if (!detail) return
    const updated = detail.status === 'resolved'
      ? await api.reopen(detail.id)
      : await api.resolve(detail.id)
    setDetail({ ...updated, messages: detail.messages })
    await loadTickets()
    showToast(updated.status === 'resolved' ? 'Ticket resolved' : 'Ticket reopened')
  }

  async function assign(assignee: string) {
    if (!detail) return
    const updated = await api.assign(detail.id, assignee)
    setDetail({ ...updated, messages: detail.messages })
    await loadTickets()
    showToast(assignee ? `Assigned to ${assignee}` : 'Unassigned')
  }

  const navItem = (v: View, label: string, count?: number) => (
    <button
      onClick={() => { setView(v); setMobileDetail(false) }}
      className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm transition-colors ${
        view === v ? 'bg-accent-soft font-medium text-ink' : 'text-body hover:bg-panel'}`}
    >
      {label}
      {count !== undefined && <span className="text-xs tabular-nums text-muted">{count}</span>}
    </button>
  )

  if (window.location.pathname === '/help') {
    return <CustomerPage />
  }
  if (!authChecked) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <p className="text-sm text-muted">Loading ResolveDesk…</p>
      </div>
    )
  }
  if (!user) {
    return <LoginPage onLoggedIn={setUser} />
  }

  return (
    <div className="flex min-h-screen flex-col lg:h-screen lg:flex-row lg:overflow-hidden">
      {/* Left nav */}
      <nav className="shrink-0 border-b border-line bg-canvas px-4 py-3 lg:w-56 lg:border-b-0 lg:border-r lg:px-3 lg:py-5">
        <div className="mb-1 px-3 text-base font-semibold tracking-tight text-ink lg:mb-5">
          ResolveDesk <span className="text-accent">AI</span>
        </div>
        <div className="flex flex-wrap gap-1 lg:flex-col">
          {navItem('inbox', 'Inbox', counts.open)}
          {navItem('analytics', 'Analytics')}
          {navItem('kb', 'Knowledge base')}
          {navItem('quality', 'AI quality')}
          {navItem('new', 'New ticket')}
          {navItem('macros', 'Macros')}
          <a href="/help"
            className="flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm text-body transition-colors hover:bg-panel">
            Customer page
            <span className="text-xs text-muted">/help</span>
          </a>
        </div>
        <div className="mt-4 flex items-center justify-between gap-2 px-3 lg:mt-8">
          <div className="min-w-0">
            <p className="truncate text-sm font-medium text-ink">{user.name}</p>
            <p className="truncate text-xs text-muted">@{user.username} · agent</p>
          </div>
          <button onClick={logout}
            className="shrink-0 rounded-lg border border-line bg-card px-3 py-1.5 text-[12.5px] text-body transition-colors hover:border-muted">
            Log out
          </button>
        </div>
        <p className="mt-6 hidden px-3 text-xs leading-relaxed text-muted lg:block">
          Created with ❤ by Sushil
        </p>
      </nav>

      {view === 'inbox' && (
        <>
          {/* Ticket list */}
          <section className={`${mobileDetail ? 'hidden' : 'flex'} w-full shrink-0 flex-col border-line bg-panel lg:flex lg:w-[340px] lg:border-r`}>
            <div className="flex items-center justify-between px-5 pb-3 pt-5">
              <h1 className="text-[17px] font-semibold tracking-tight text-ink">Inbox</h1>
              <span className="text-[13px] text-muted">{tickets.length} shown</span>
            </div>
            <div className="px-4 pb-3">
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search tickets"
                className="w-full rounded-lg border border-line bg-card px-3 py-2 text-sm text-ink outline-none placeholder:text-muted focus:border-accent"
              />
              <div className="mt-3 flex flex-wrap gap-1.5">
                {[['all', 'All'], ['open', 'Open'], ['pending', 'Pending'], ['resolved', 'Resolved'],
                  ['mine', 'Mine'], ['unassigned', 'Unassigned']].map(([value, label]) => (
                  <button key={value} onClick={() => setFilter(value)}
                    className={`rounded-full border px-3 py-1 text-[12.5px] transition-colors ${
                      filter === value ? 'border-ink bg-ink text-white' : 'border-line bg-card text-body hover:border-muted'}`}>
                    {label}
                  </button>
                ))}
              </div>
            </div>
            <div className="flex-1 overflow-y-auto">
              {loading && <p className="px-5 py-8 text-sm text-muted">Loading tickets…</p>}
              {!loading && error && (
                <p className="px-5 py-8 text-sm text-red-700">
                  Could not load tickets. Is the backend running on port 8000?
                </p>
              )}
              {!loading && !error && tickets.length === 0 && (
                <p className="px-5 py-8 text-sm text-muted">No tickets match this filter.</p>
              )}
              {tickets.map((t, i) => (
                <InView key={`${filter}-${t.id}`} once
                  viewOptions={{ once: true, margin: '0px 0px -8px 0px' }}
                  variants={{
                    hidden: { opacity: 0, y: reduceMotion ? 0 : 8 },
                    visible: { opacity: 1, y: 0 },
                  }}
                  transition={{
                    duration: reduceMotion ? 0 : 0.28,
                    delay: reduceMotion ? 0 : Math.min(i, 10) * 0.03,
                    ease: [0.22, 1, 0.36, 1],
                  }}>
                <button
                  onClick={() => { setSelectedId(t.id); setMobileDetail(true) }}
                  className={`block w-full border-t border-line px-5 py-3.5 text-left transition-colors hover:bg-card ${
                    t.id === selectedId ? 'bg-card shadow-[inset_3px_0_0_var(--color-accent)]' : ''}`}>
                  <div className="flex items-baseline justify-between gap-2">
                    <span className="truncate text-[13px] font-medium text-ink">{t.customer.name}</span>
                    <span className="shrink-0 text-xs tabular-nums text-muted">{ago(t.created_at)}</span>
                  </div>
                  <div className="mt-0.5 truncate text-sm font-medium text-ink">{t.subject}</div>
                  <div className="truncate text-[13px] text-muted">{t.preview}</div>
                  <div className="mt-2 flex gap-1.5">
                    <span className={`rounded-full border px-2 py-0.5 text-[11.5px] ${priorityTag(t.priority)}`}>
                      {title(t.priority)} priority
                    </span>
                    <span className="rounded-full border border-line px-2 py-0.5 text-[11.5px] text-muted">
                      {title(t.category)}
                    </span>
                    {t.status === 'resolved' && (
                      <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11.5px] text-emerald-700">
                        Resolved
                      </span>
                    )}
                    {(() => { const sla = slaLabel(t); return sla ? (
                      <span className={`rounded-full border px-2 py-0.5 text-[11.5px] ${sla.cls}`}>
                        {sla.text}
                      </span>) : null })()}
                  </div>
                </button>
                </InView>
              ))}
            </div>
          </section>

          {/* Conversation */}
          <main className={`${mobileDetail ? 'flex' : 'hidden'} min-w-0 flex-1 flex-col bg-card lg:flex`}>
            {!detail && (
              <p className="p-8 text-sm text-muted">Select a ticket to read the conversation.</p>
            )}
            {detail && (
              <>
                <div className="flex items-start justify-between gap-3 border-b border-line px-5 py-4 lg:px-7">
                  <div className="min-w-0">
                    <button onClick={() => setMobileDetail(false)}
                      className="mb-1 text-[13px] text-accent lg:hidden">← Back to inbox</button>
                    <h2 className="truncate text-lg font-semibold tracking-tight text-ink">{detail.subject}</h2>
                    <p className="mt-0.5 truncate text-[13px] text-muted">
                      {detail.customer.name} · {detail.customer.email} · Ticket #{detail.id}
                    </p>
                  </div>
                  <button onClick={toggleResolve}
                    className="shrink-0 rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white transition-opacity hover:opacity-90">
                    {detail.status === 'resolved' ? 'Reopen' : 'Resolve'}
                  </button>
                </div>

                <div className="flex-1 overflow-y-auto px-5 py-6 lg:px-7">
                  {(detail.messages ?? []).map((m) => m.kind === 'internal_note' ? (
                    <div key={m.id} className="mb-5 max-w-[640px]">
                      <div className="mb-1.5 text-[13px] text-muted">
                        <span className="font-medium text-ink">{m.author}</span>
                        {' · '}{ago(m.created_at)} ago · internal note
                      </div>
                      <div className="whitespace-pre-wrap rounded-xl border border-amber-200 bg-amber-50 px-4 py-3.5 text-[14.5px] leading-relaxed">
                        {m.body}
                        <p className="mt-2 text-[12px] text-amber-800">
                          Internal note — the customer can't see this.
                        </p>
                      </div>
                    </div>
                  ) : (
                    <div key={m.id} className={`mb-5 max-w-[640px] ${m.kind === 'agent' ? 'ml-auto' : ''}`}>
                      <div className={`mb-1.5 text-[13px] text-muted ${m.kind === 'agent' ? 'text-right' : ''}`}>
                        <span className="font-medium text-ink">{m.kind === 'agent' ? 'You' : m.author}</span>
                        {' · '}{ago(m.created_at)} ago
                      </div>
                      <div className={`whitespace-pre-wrap rounded-xl border px-4 py-3.5 text-[14.5px] leading-relaxed ${
                        m.kind === 'agent' ? 'border-transparent bg-accent-soft' : 'border-line bg-panel'}`}>
                        {m.body}
                      </div>
                    </div>
                  ))}

                  {/* AI suggestion */}
                  <div className="relative mt-2 rounded-xl border border-line bg-card p-5">
                    {trailVisible && suggestionState === 'ready' && (
                      <BorderTrail size={90}
                        className="bg-ai"
                        transition={{ duration: 2.2, ease: 'easeInOut', repeat: 0 }}
                        onAnimationComplete={() => setTrailVisible(false)} />
                    )}
                    {suggestionState === 'idle' && (
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div>
                          <p className="text-sm font-medium text-ink">Suggested reply</p>
                          <p className="mt-0.5 text-[13px] text-muted">
                            Drafted from your knowledge base and similar resolved tickets.
                          </p>
                        </div>
                        <button onClick={getSuggestion}
                          className="rounded-lg border border-ai px-4 py-2 text-sm font-medium text-ai transition-colors hover:bg-ai-soft">
                          Draft with AI
                        </button>
                      </div>
                    )}
                    {suggestionState === 'loading' && (
                      <p className="text-sm text-muted">Reading the knowledge base and similar tickets…</p>
                    )}
                    {suggestionState === 'error' && (
                      <p className="text-sm text-red-700">Could not draft a reply. Try again.</p>
                    )}
                    {suggestionState === 'ready' && suggestion && (
                      <>
                        <p className="text-[12.5px] font-semibold text-ai">
                          Suggested reply · grounded in your knowledge base
                        </p>
                        <p className="mt-2 whitespace-pre-wrap text-[14.5px] leading-relaxed">{suggestion.text}</p>
                        <p className="mt-3 text-[12.5px] text-muted">
                          Sources: {suggestion.sources.map((s) =>
                            s.kind === 'article' ? s.title : `Ticket #${s.id}`).join(' · ') || 'none found'}
                          {' · '}Match {Math.round(suggestion.confidence * 100)}%
                          {' · '}{suggestion.mode === 'gemini' ? 'Gemini' : 'Extractive draft'}
                          {' · '}{suggestion.retriever === 'embeddings+qdrant'
                            ? 'Semantic search (embeddings + Qdrant)'
                            : 'Keyword search (TF-IDF fallback)'}
                        </p>
                        <div className="mt-4 flex flex-wrap gap-2">
                          <button
                            onClick={() => { setReplyText(suggestion.text); setUsedAi(true) }}
                            className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:opacity-90">
                            Use this reply
                          </button>
                          <button onClick={getSuggestion}
                            className="rounded-lg border border-line px-4 py-2 text-sm text-ink hover:bg-panel">
                            Redraft
                          </button>
                          <button
                            onClick={() => { setSuggestion(null); setSuggestionState('idle'); setUsedAi(false) }}
                            className="rounded-lg border border-line px-4 py-2 text-sm text-ink hover:bg-panel">
                            Discard
                          </button>
                        </div>
                      </>
                    )}
                  </div>
                </div>

                {/* Reply box */}
                <div className="border-t border-line px-5 py-4 lg:px-7">
                  <div className="mb-2.5 flex flex-wrap items-center gap-2">
                    {(['reply', 'note'] as const).map((mode) => (
                      <button key={mode} onClick={() => setReplyMode(mode)}
                        className={`rounded-full border px-3 py-1 text-[12.5px] transition-colors ${
                          replyMode === mode
                            ? mode === 'note'
                              ? 'border-amber-300 bg-amber-50 font-medium text-amber-900'
                              : 'border-ink bg-ink text-white'
                            : 'border-line bg-card text-body hover:border-muted'}`}>
                        {mode === 'reply' ? 'Reply' : 'Internal note'}
                      </button>
                    ))}
                    {replyMode === 'reply' && macros.length > 0 && (
                      <select aria-label="Insert a macro" value=""
                        onChange={(e) => {
                          const macro = macros.find((m) => m.id === Number(e.target.value))
                          if (macro) { setReplyText(macro.body); setUsedAi(false) }
                        }}
                        className="rounded-full border border-line bg-card px-3 py-1 text-[12.5px] text-body outline-none">
                        <option value="">Insert macro…</option>
                        {macros.map((m) => (
                          <option key={m.id} value={m.id}>{m.title}</option>
                        ))}
                      </select>
                    )}
                  </div>
                  <textarea
                    value={replyText}
                    onChange={(e) => setReplyText(e.target.value)}
                    rows={3}
                    placeholder={replyMode === 'note'
                      ? 'Note for your team — the customer will not see this…'
                      : `Reply to ${detail.customer.name.split(' ')[0]}…`}
                    className={`w-full resize-none rounded-xl border px-4 py-3 text-[14.5px] text-ink outline-none placeholder:text-muted focus:border-accent ${
                      replyMode === 'note' ? 'border-amber-200 bg-amber-50' : 'border-line bg-panel'}`}
                  />
                  <div className="mt-2.5 flex items-center justify-between">
                    <span className="text-[12.5px] text-muted">
                      {replyMode === 'note'
                        ? 'Only agents see internal notes'
                        : usedAi ? 'AI draft loaded — edit before sending if needed' : ''}
                    </span>
                    <button onClick={sendReply} disabled={!replyText.trim()}
                      className="rounded-lg bg-ink px-5 py-2 text-sm font-medium text-white transition-opacity hover:opacity-85 disabled:opacity-35">
                      {replyMode === 'note' ? 'Save note' : 'Send reply'}
                    </button>
                  </div>
                </div>
              </>
            )}
          </main>

          {/* Right panel */}
          {detail && (
            <aside className={`${mobileDetail ? 'block' : 'hidden'} w-full shrink-0 overflow-y-auto border-t border-line bg-panel p-5 lg:block lg:w-72 lg:border-l lg:border-t-0`}>
              <h3 className="text-[13px] font-semibold text-ink">Ticket details</h3>
              <dl className="mt-2 text-[13.5px]">
                {[
                  ['Priority', title(detail.priority)],
                  ['Category', title(detail.category)],
                  ['Sentiment', title(detail.sentiment)],
                  ['Status', title(detail.status)],
                  ['City', detail.customer.city || '—'],
                ].map(([k, v]) => (
                  <div key={k} className="flex justify-between py-1.5">
                    <dt className="text-muted">{k}</dt>
                    <dd className="font-medium text-ink">{v}</dd>
                  </div>
                ))}
              </dl>
              <dl className="mt-1 text-[13.5px]">
                <div className="flex justify-between py-1.5">
                  <dt className="text-muted">First-response SLA</dt>
                  <dd className={`font-medium ${
                    detail.sla?.state === 'breached' ? 'text-red-700'
                    : detail.sla?.state === 'due_soon' ? 'text-amber-800' : 'text-ink'}`}>
                    {detail.sla?.state === 'met' ? `Met (${detail.sla.policy_hours}h policy)`
                      : detail.sla?.state === 'breached' ? `Breached (${detail.sla.policy_hours}h policy)`
                      : detail.sla?.minutes_left !== null && detail.sla?.minutes_left !== undefined
                        ? `${detail.sla.minutes_left >= 120
                            ? `${Math.round(detail.sla.minutes_left / 60)}h`
                            : `${detail.sla.minutes_left}m`} left of ${detail.sla.policy_hours}h`
                        : '—'}
                  </dd>
                </div>
                {detail.csat_rating !== null && detail.csat_rating !== undefined && (
                  <div className="flex items-center justify-between py-1.5">
                    <dt className="text-muted">Customer rating</dt>
                    <dd><Stars rating={detail.csat_rating} /></dd>
                  </div>
                )}
              </dl>
              {detail.csat_comment && (
                <p className="mt-1 rounded-lg border border-line bg-card px-3 py-2 text-[12.5px] leading-relaxed text-muted">
                  “{detail.csat_comment}”
                </p>
              )}
              {detail.predicted_category && (
                <p className="mt-2 rounded-lg border border-line bg-card px-3 py-2 text-[12.5px] leading-relaxed text-muted">
                  Classifier predicted {title(detail.predicted_category)} / {title(detail.predicted_priority)}
                  {detail.prediction_confidence !== null &&
                    ` with ${Math.round(detail.prediction_confidence * 100)}% confidence`} when this ticket arrived.
                </p>
              )}
              <h3 className="mt-6 text-[13px] font-semibold text-ink">Assignee</h3>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {agents.map((a) => (
                  <button key={a.username} onClick={() => assign(a.username)}
                    className={`rounded-full border px-3 py-1 text-[12.5px] transition-colors ${
                      detail.assignee_username === a.username ? 'border-ink bg-ink text-white' : 'border-line bg-card text-body hover:border-muted'}`}>
                    {a.name}
                  </button>
                ))}
                <button onClick={() => assign('')}
                  className={`rounded-full border px-3 py-1 text-[12.5px] transition-colors ${
                    !detail.assignee_username ? 'border-ink bg-ink text-white' : 'border-line bg-card text-body hover:border-muted'}`}>
                  Unassigned
                </button>
              </div>
              <h3 className="mt-6 text-[13px] font-semibold text-ink">Similar resolved tickets</h3>
              {similarRetriever && (
                <p className="mt-1 text-[12px] text-muted">
                  {similarRetriever === 'embeddings+qdrant'
                    ? 'Found by meaning, not keywords (embeddings + Qdrant)'
                    : 'Keyword match (TF-IDF fallback)'}
                </p>
              )}
              <div className="mt-2 space-y-2">
                {similar.length === 0 && (
                  <p className="text-[13px] text-muted">No similar resolved tickets yet.</p>
                )}
                {similar.map((s) => (
                  <button key={s.id} onClick={() => setSelectedId(s.id)}
                    className="block w-full rounded-lg border border-line bg-card px-3 py-2.5 text-left transition-colors hover:border-muted">
                    <span className="block text-[13.5px] font-medium text-ink">{s.title}</span>
                    <span className="mt-0.5 block text-[12.5px] text-muted">
                      #{s.id} · {Math.round(s.score * 100)}% match
                      {s.resolution_hours !== null && ` · resolved in ${s.resolution_hours}h`}
                    </span>
                  </button>
                ))}
              </div>
            </aside>
          )}
        </>
      )}

      {view === 'macros' && (
        <MacrosPage macros={macros} setMacros={setMacros} showToast={showToast} />
      )}
      {view === 'analytics' && <AnalyticsPage />}
      {view === 'kb' && <KnowledgeBasePage />}
      {view === 'quality' && <AiQualityPage />}
      {view === 'new' && (
        <NewTicketPage onCreated={(t) => {
          setView('inbox')
          setFilter('all')
          setQuery('')
          setSelectedId(t.id)
          setMobileDetail(true)
          showToast(`Ticket #${t.id} created — predicted ${title(t.predicted_category)} / ${title(t.predicted_priority)}`)
        }} />
      )}

      {toast && (
        <div className="fixed bottom-5 left-1/2 z-10 -translate-x-1/2 rounded-lg bg-ink px-4 py-2.5 text-sm text-white shadow-lg">
          {toast}
        </div>
      )}
    </div>
  )
}

function BarChart({ data, unit }: { data: { label: string; value: number }[]; unit?: string }) {
  const max = Math.max(...data.map((d) => d.value), 1)
  return (
    <div className="space-y-2.5">
      {data.map((d) => (
        <div key={d.label} className="flex items-center gap-3 text-[13px]">
          <span className="w-24 shrink-0 text-muted">{d.label}</span>
          <div className="h-5 flex-1 overflow-hidden rounded bg-canvas">
            <div className="h-full rounded bg-accent" style={{ width: `${(d.value / max) * 100}%` }} />
          </div>
          <span className="w-14 shrink-0 text-right font-medium tabular-nums text-ink">
            {d.value}{unit ?? ''}
          </span>
        </div>
      ))}
    </div>
  )
}

function AnalyticsPage() {
  const [data, setData] = useState<Analytics | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    api.analytics().then(setData).catch((e) => setError(e.message))
  }, [])
  if (error) return <p className="p-8 text-sm text-red-700">Could not load analytics. Is the backend running?</p>
  if (!data) return <p className="p-8 text-sm text-muted">Loading analytics…</p>

  const maxVolume = Math.max(...data.volume_by_day.map((d) => d.count), 1)
  const stats: { label: string; value: number | null; decimals?: number; suffix?: string }[] = [
    { label: 'Total tickets', value: data.total },
    { label: 'Open now', value: data.open + data.pending },
    { label: 'Avg. resolution', value: data.avg_resolution_hours, decimals: 1, suffix: 'h' },
    { label: 'AI replies used', value: data.ai_usage_rate !== null
      ? Math.round(data.ai_usage_rate * 100) : null, suffix: '%' },
  ]
  return (
    <main className="min-w-0 flex-1 overflow-y-auto p-5 lg:p-8">
      <h1 className="text-xl font-semibold tracking-tight text-ink">Analytics</h1>
      <p className="mt-1 text-sm text-muted">Computed with Pandas over the ticket table.</p>
      <div className="mt-6 grid grid-cols-2 gap-3 xl:grid-cols-4">
        {stats.map((s) => (
          <div key={s.label} className="rounded-xl border border-line bg-card p-5">
            <div className="text-[26px] font-semibold tabular-nums text-ink">
              {s.value !== null
                ? <AnimatedNumber value={s.value} decimals={s.decimals} suffix={s.suffix} />
                : '—'}
            </div>
            <div className="mt-1 text-[12.5px] text-muted">{s.label}</div>
          </div>
        ))}
      </div>
      <div className="mt-3 grid grid-cols-2 gap-3 xl:grid-cols-4">
        {([
          { label: 'AI deflection rate', value: data.deflection_rate !== null
              ? Math.round(data.deflection_rate * 100) : null, suffix: '%',
            note: `${data.deflected_count} of ${data.customer_asks_settled} customer questions solved without a ticket` },
          { label: 'First-response SLA', value: data.sla_compliance_rate !== null
              ? Math.round(data.sla_compliance_rate * 100) : null, suffix: '%',
            note: `${data.sla_breached_count} breached, ${data.sla_met_count} met` },
          { label: 'Customer rating (CSAT)', value: data.csat_average, decimals: 2, suffix: ' / 5',
            note: `${data.csat_count} ratings after resolution` },
          { label: 'Resolved tickets', value: data.resolved,
            note: `Median resolution ${data.median_resolution_hours ?? '—'}h` },
        ] as { label: string; value: number | null; decimals?: number; suffix?: string; note: string }[])
          .map((s) => (
          <div key={s.label} className="rounded-xl border border-line bg-card p-5">
            <div className="text-[26px] font-semibold tabular-nums text-ink">
              {s.value !== null
                ? <AnimatedNumber value={s.value} decimals={s.decimals} suffix={s.suffix} />
                : '—'}
            </div>
            <div className="mt-1 text-[12.5px] font-medium text-ink">{s.label}</div>
            <div className="mt-0.5 text-[12px] leading-relaxed text-muted">{s.note}</div>
          </div>
        ))}
      </div>
      <div className="mt-4 grid gap-4 xl:grid-cols-2">
        <section className="rounded-xl border border-line bg-card p-5">
          <h2 className="mb-4 text-sm font-semibold text-ink">Tickets by category</h2>
          <BarChart data={data.by_category.map((c) => ({ label: title(c.category), value: c.count }))} />
        </section>
        <section className="rounded-xl border border-line bg-card p-5">
          <h2 className="mb-4 text-sm font-semibold text-ink">Avg. resolution time by category</h2>
          <BarChart unit="h"
            data={data.resolution_by_category.map((c) => ({ label: title(c.category), value: c.avg_hours }))} />
        </section>
      </div>
      <section className="mt-4 rounded-xl border border-line bg-card p-5">
        <h2 className="text-sm font-semibold text-ink">Ticket volume, last 14 days</h2>
        <div className="mt-5 flex h-36 items-end gap-1.5">
          {data.volume_by_day.map((d) => (
            <div key={d.date} className="flex flex-1 flex-col items-center gap-1.5">
              <span className="text-[11px] tabular-nums text-muted">{d.count || ''}</span>
              <div className="w-full rounded-t bg-accent"
                style={{ height: `${Math.max(3, (d.count / maxVolume) * 100)}px` }} />
              <span className="text-[10.5px] tabular-nums text-muted">
                {new Date(d.date).getDate()}
              </span>
            </div>
          ))}
        </div>
        <p className="mt-3 text-[12.5px] text-muted">
          AI suggestions: {data.ai_suggestions_used} of {data.ai_suggestions_generated} drafts were used.
          Median resolution {data.median_resolution_hours ?? '—'}h.
        </p>
      </section>
    </main>
  )
}

function KnowledgeBasePage() {
  const [articles, setArticles] = useState<Article[]>([])
  const [selected, setSelected] = useState<Article | null>(null)
  const [error, setError] = useState('')
  const [editing, setEditing] = useState<Article | 'new' | null>(null)
  const [form, setForm] = useState({ title: '', category: 'orders', body: '' })
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')

  const load = useCallback(async (keepId?: number) => {
    const data = await api.kb()
    setArticles(data)
    setSelected(data.find((a) => a.id === keepId) ?? data[0] ?? null)
  }, [])

  useEffect(() => {
    load().catch((e) => setError(e.message))
  }, [load])

  function startEdit(article: Article | 'new') {
    setEditing(article)
    setNotice('')
    setForm(article === 'new'
      ? { title: '', category: 'orders', body: '' }
      : { title: article.title, category: article.category, body: article.body })
  }

  async function save() {
    setBusy(true)
    setError('')
    try {
      const saved = editing === 'new'
        ? await api.createArticle(form)
        : await api.updateArticle((editing as Article).id, form)
      await load(saved.id)
      setEditing(null)
      setNotice(saved.indexed_at
        ? 'Saved and indexed — AI answers can use this article now.'
        : 'Saved, but indexing failed. Search will fall back until it is re-indexed.')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not save the article')
    } finally {
      setBusy(false)
    }
  }

  async function remove(article: Article) {
    if (!window.confirm(`Delete "${article.title}"? AI answers will stop using it.`)) return
    await api.deleteArticle(article.id)
    setEditing(null)
    await load()
    setNotice('Article deleted and removed from search.')
  }

  const inputCls = 'w-full rounded-lg border border-line bg-panel px-3.5 py-2.5 text-sm text-ink outline-none placeholder:text-muted focus:border-accent'
  return (
    <main className="flex min-w-0 flex-1 flex-col overflow-y-auto lg:flex-row lg:overflow-hidden">
      <section className="shrink-0 p-5 lg:w-80 lg:overflow-y-auto lg:p-6">
        <h1 className="text-xl font-semibold tracking-tight text-ink">Knowledge base</h1>
        <p className="mt-1 text-sm text-muted">
          These articles ground every AI suggestion. No article, no claim.
        </p>
        <button onClick={() => startEdit('new')}
          className="mt-4 rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:opacity-90">
          New article
        </button>
        {notice && <p className="mt-3 text-[13px] leading-relaxed text-emerald-700">{notice}</p>}
        {error && <p className="mt-3 text-[13px] text-red-700">{error}</p>}
        <div className="mt-5 space-y-2">
          {articles.map((a) => (
            <button key={a.id} onClick={() => { setSelected(a); setEditing(null) }}
              className={`block w-full rounded-xl border px-4 py-3 text-left transition-colors ${
                selected?.id === a.id && !editing ? 'border-accent bg-card' : 'border-line bg-panel hover:bg-card'}`}>
              <span className="block text-sm font-medium text-ink">{a.title}</span>
              <span className="mt-0.5 block text-[12.5px] text-muted">
                {title(a.category)} · {a.indexed_at ? 'indexed' : 'not indexed'}
              </span>
            </button>
          ))}
        </div>
      </section>
      <section className="min-w-0 flex-1 p-5 lg:overflow-y-auto lg:p-8">
        {editing ? (
          <div className="max-w-[680px] rounded-xl border border-line bg-card p-6 lg:p-8">
            <h2 className="text-lg font-semibold tracking-tight text-ink">
              {editing === 'new' ? 'New article' : 'Edit article'}
            </h2>
            <p className="mt-1 text-[13px] text-muted">
              Saving embeds the article into Qdrant immediately, so AI drafts and
              the customer page can use it straight away.
            </p>
            <div className="mt-5 space-y-4">
              <label className="block">
                <span className="mb-1.5 block text-[13px] font-medium text-ink">Title</span>
                <input value={form.title} placeholder="Refund timelines and how refunds are paid"
                  onChange={(e) => setForm({ ...form, title: e.target.value })}
                  className={inputCls} />
              </label>
              <label className="block">
                <span className="mb-1.5 block text-[13px] font-medium text-ink">Category</span>
                <select value={form.category}
                  onChange={(e) => setForm({ ...form, category: e.target.value })}
                  className={inputCls}>
                  {['billing', 'bug', 'orders', 'returns', 'account'].map((c) => (
                    <option key={c} value={c}>{title(c)}</option>
                  ))}
                </select>
              </label>
              <label className="block">
                <span className="mb-1.5 block text-[13px] font-medium text-ink">Body</span>
                <textarea value={form.body} rows={9}
                  placeholder="Write the answer the way an agent should say it…"
                  onChange={(e) => setForm({ ...form, body: e.target.value })}
                  className={`${inputCls} resize-y leading-relaxed`} />
              </label>
              <div className="flex flex-wrap gap-2">
                <button onClick={save} disabled={busy || !form.title.trim() || !form.body.trim()}
                  className="rounded-lg bg-accent px-5 py-2.5 text-sm font-medium text-white hover:opacity-90 disabled:opacity-50">
                  {busy ? 'Saving and indexing…' : 'Save article'}
                </button>
                <button onClick={() => setEditing(null)}
                  className="rounded-lg border border-line px-4 py-2.5 text-sm text-ink hover:bg-panel">
                  Cancel
                </button>
              </div>
            </div>
          </div>
        ) : selected && (
          <article className="max-w-[680px] rounded-xl border border-line bg-card p-6 lg:p-8">
            <p className="text-[12.5px] font-medium text-muted">{title(selected.category)}</p>
            <h2 className="mt-1.5 text-xl font-semibold tracking-tight text-ink">{selected.title}</h2>
            <p className="mt-2 text-[12.5px] text-muted">
              Updated {new Date(selected.updated_at).toLocaleString('en-IN')}
              {' · '}{selected.indexed_at
                ? `indexed for semantic search ${new Date(selected.indexed_at).toLocaleString('en-IN')}`
                : 'not indexed yet'}
            </p>
            <p className="mt-4 whitespace-pre-wrap text-[15px] leading-relaxed">{selected.body}</p>
            <div className="mt-6 flex flex-wrap gap-2">
              <button onClick={() => startEdit(selected)}
                className="rounded-lg border border-line px-4 py-2 text-sm text-ink hover:bg-panel">
                Edit article
              </button>
              <button onClick={() => remove(selected)}
                className="rounded-lg border border-red-200 px-4 py-2 text-sm text-red-700 hover:bg-red-50">
                Delete
              </button>
            </div>
          </article>
        )}
      </section>
    </main>
  )
}

function NewTicketPage({ onCreated }: { onCreated: (t: Ticket) => void }) {
  const [form, setForm] = useState({ name: '', email: '', city: '', subject: '', body: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const field = (key: keyof typeof form, label: string, placeholder: string) => (
    <label className="block">
      <span className="mb-1.5 block text-[13px] font-medium text-ink">{label}</span>
      <input value={form[key]} placeholder={placeholder}
        onChange={(e) => setForm({ ...form, [key]: e.target.value })}
        className="w-full rounded-lg border border-line bg-panel px-3.5 py-2.5 text-sm text-ink outline-none placeholder:text-muted focus:border-accent" />
    </label>
  )
  async function submit() {
    setBusy(true)
    setError('')
    try {
      onCreated(await api.createTicket(form))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not create the ticket')
    } finally {
      setBusy(false)
    }
  }
  return (
    <main className="min-w-0 flex-1 overflow-y-auto p-5 lg:p-8">
      <div className="max-w-[620px]">
        <h1 className="text-xl font-semibold tracking-tight text-ink">New ticket</h1>
        <p className="mt-1 text-sm leading-relaxed text-muted">
          Simulate a customer writing in. The classifier predicts category and priority
          the moment the ticket lands — you will see the prediction on the ticket.
        </p>
        <div className="mt-6 space-y-4 rounded-xl border border-line bg-card p-6">
          <div className="grid gap-4 sm:grid-cols-2">
            {field('name', 'Customer name', 'Priya Sharma')}
            {field('email', 'Email', 'priya@example.com')}
          </div>
          {field('city', 'City (optional)', 'Patna')}
          {field('subject', 'Subject', 'Refund not received')}
          <label className="block">
            <span className="mb-1.5 block text-[13px] font-medium text-ink">Message</span>
            <textarea value={form.body} rows={5}
              placeholder="Describe the problem the way a customer would…"
              onChange={(e) => setForm({ ...form, body: e.target.value })}
              className="w-full resize-none rounded-lg border border-line bg-panel px-3.5 py-2.5 text-sm text-ink outline-none placeholder:text-muted focus:border-accent" />
          </label>
          {error && <p className="text-sm text-red-700">{error}</p>}
          <button onClick={submit} disabled={busy}
            className="rounded-lg bg-accent px-5 py-2.5 text-sm font-medium text-white hover:opacity-90 disabled:opacity-50">
            {busy ? 'Creating…' : 'Create ticket'}
          </button>
        </div>
      </div>
    </main>
  )
}

function AiQualityPage() {
  const [data, setData] = useState<EvalLatest | null>(null)
  const [error, setError] = useState('')
  const [running, setRunning] = useState(false)
  const [openRow, setOpenRow] = useState<number | null>(null)

  useEffect(() => {
    api.evalLatest().then(setData).catch((e) => setError(e.message))
  }, [])

  async function runAgain() {
    setRunning(true)
    setError('')
    try {
      setData(await api.evalRun())
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Evaluation failed')
    } finally {
      setRunning(false)
    }
  }

  const run = data?.run
  const pct = (v: number) => `${Math.round(v * 100)}%`
  const metricCards: [string, number, string][] = run ? [
    ['Faithfulness', Math.round(run.metrics.faithfulness * 100),
      'Answer sentences supported by a retrieved source'],
    ['Context precision', Math.round(run.metrics.context_precision * 100),
      'Retrieved sources that were actually relevant, rank-weighted'],
    ['Context recall', Math.round(run.metrics.context_recall * 100),
      'Ground-truth points covered by the retrieved sources'],
    ['Answer relevancy', Math.round(run.metrics.answer_relevancy * 100),
      'How directly the draft answers the question asked'],
  ] : []

  return (
    <main className="min-w-0 flex-1 overflow-y-auto p-5 lg:p-8">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-ink">AI quality</h1>
          <p className="mt-1 max-w-[640px] text-sm leading-relaxed text-muted">
            A fixed set of customer questions is run through the same retrieval and
            drafting the inbox uses, then scored against ground-truth answers.
            These are RAGAS-style metrics computed locally with the embedding model —
            no LLM judge, so nothing here is a model grading itself.
          </p>
        </div>
        <button onClick={runAgain} disabled={running}
          className="shrink-0 rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:opacity-90 disabled:opacity-50">
          {running ? 'Running evaluation…' : run ? 'Run again' : 'Run evaluation'}
        </button>
      </div>

      {error && <p className="mt-6 text-sm text-red-700">{error}</p>}
      {!data && !error && <p className="mt-6 text-sm text-muted">Loading evaluation…</p>}
      {data && !run && (
        <p className="mt-6 rounded-xl border border-line bg-card p-5 text-sm text-muted">
          No evaluation has run yet. Run one to score the current retrieval and drafting.
        </p>
      )}

      {run && (
        <>
          <p className="mt-4 text-[12.5px] text-muted">
            Last run {new Date(run.created_at).toLocaleString('en-IN')} · {run.metrics.questions} questions
            {' · '}retriever: {run.retriever === 'embeddings+qdrant'
              ? 'embeddings + Qdrant' : 'TF-IDF fallback'}
            {' · '}model: {run.embedding_model}
            {' · '}method: {run.method}
            {data && data.runs_total > 1 && ` · ${data.runs_total} runs so far`}
          </p>
          <div className="mt-4 grid grid-cols-2 gap-3 xl:grid-cols-4">
            {metricCards.map(([label, value, note]) => (
              <div key={label} className="rounded-xl border border-line bg-card p-5">
                <div className="text-[26px] font-semibold tabular-nums text-ink">
                  <AnimatedNumber value={value} suffix="%" />
                </div>
                <div className="mt-1 text-[13px] font-medium text-ink">{label}</div>
                <div className="mt-0.5 text-[12px] leading-relaxed text-muted">{note}</div>
              </div>
            ))}
          </div>

          <section className="mt-4 overflow-x-auto rounded-xl border border-line bg-card">
            <table className="w-full min-w-[820px] text-left text-[13px]">
              <thead>
                <tr className="border-b border-line text-muted">
                  <th className="px-5 py-3 font-medium">Question</th>
                  <th className="px-3 py-3 font-medium">Top source</th>
                  <th className="px-3 py-3 text-right font-medium">Faith.</th>
                  <th className="px-3 py-3 text-right font-medium">Prec.</th>
                  <th className="px-3 py-3 text-right font-medium">Recall</th>
                  <th className="px-5 py-3 text-right font-medium">Relev.</th>
                </tr>
              </thead>
              <tbody>
                {run.results.map((r, i) => (
                  <>
                    <tr key={i} onClick={() => setOpenRow(openRow === i ? null : i)}
                      className="cursor-pointer border-b border-line transition-colors last:border-0 hover:bg-panel">
                      <td className="max-w-[360px] px-5 py-3 text-ink">{r.question}</td>
                      <td className="max-w-[240px] truncate px-3 py-3 text-muted">
                        {r.sources[0]
                          ? (r.sources[0].kind === 'article' ? r.sources[0].title : `Ticket #${r.sources[0].id} · ${r.sources[0].title}`)
                          : 'none'}
                      </td>
                      <td className="px-3 py-3 text-right tabular-nums">{pct(r.faithfulness)}</td>
                      <td className="px-3 py-3 text-right tabular-nums">{pct(r.context_precision)}</td>
                      <td className="px-3 py-3 text-right tabular-nums">{pct(r.context_recall)}</td>
                      <td className="px-5 py-3 text-right tabular-nums">{pct(r.answer_relevancy)}</td>
                    </tr>
                    {openRow === i && (
                      <tr key={`${i}-detail`} className="border-b border-line bg-panel last:border-0">
                        <td colSpan={6} className="px-5 py-4">
                          <p className="text-[12.5px] font-medium text-muted">Drafted answer</p>
                          <p className="mt-1 whitespace-pre-wrap leading-relaxed">{r.answer || '—'}</p>
                          <p className="mt-3 text-[12.5px] font-medium text-muted">Ground truth</p>
                          <p className="mt-1 leading-relaxed">{r.ground_truth}</p>
                          <p className="mt-3 text-[12.5px] text-muted">
                            Sources: {r.sources.map((s) =>
                              `${s.kind === 'article' ? s.title : `Ticket #${s.id}`} (${Math.round(s.score * 100)}%${s.relevant ? ', relevant' : ''})`
                            ).join(' · ') || 'none'}
                          </p>
                        </td>
                      </tr>
                    )}
                  </>
                ))}
              </tbody>
            </table>
          </section>
          <p className="mt-3 text-[12.5px] text-muted">
            Click a row to see the drafted answer, ground truth and every retrieved source.
          </p>
        </>
      )}
    </main>
  )
}

function LoginPage({ onLoggedIn }: { onLoggedIn: (u: User) => void }) {
  const reduceMotion = useReducedMotion()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    if (busy) return
    setBusy(true)
    setError('')
    try {
      const { token, user } = await api.login(username.trim(), password)
      auth.save(token)
      onLoggedIn(user)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not log in. Try again.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center px-4 py-10">
      <div className="w-full max-w-[400px]">
        <p className="text-base font-semibold tracking-tight text-ink">
          ResolveDesk <span className="text-accent">AI</span>
        </p>
        {reduceMotion ? (
          <h1 className="mt-6 text-[22px] font-semibold tracking-tight text-ink">
            Agent login
          </h1>
        ) : (
          <TextEffect as="h1" per="char" preset="fade-in-blur" speedReveal={1.6}
            variants={{
              item: {
                hidden: { opacity: 0, y: 8, filter: 'blur(6px)' },
                visible: { opacity: 1, y: 0, filter: 'blur(0px)' },
              },
            }}
            className="mt-6 text-[22px] font-semibold tracking-tight text-ink">
            Agent login
          </TextEffect>
        )}
        <p className="mt-1.5 text-sm leading-relaxed text-muted">
          Log in to work the support inbox — tickets, AI drafts and analytics
          are behind this door.
        </p>
        <form onSubmit={submit}
          className="mt-6 space-y-4 rounded-xl border border-line bg-card p-6">
          <label className="block">
            <span className="mb-1.5 block text-[13px] font-medium text-ink">Username</span>
            <input value={username} autoFocus autoComplete="username"
              onChange={(e) => setUsername(e.target.value)}
              placeholder="sushil"
              className="w-full rounded-lg border border-line bg-panel px-3.5 py-2.5 text-sm text-ink outline-none placeholder:text-muted focus:border-accent" />
          </label>
          <label className="block">
            <span className="mb-1.5 block text-[13px] font-medium text-ink">Password</span>
            <input value={password} type="password" autoComplete="current-password"
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Your password"
              className="w-full rounded-lg border border-line bg-panel px-3.5 py-2.5 text-sm text-ink outline-none placeholder:text-muted focus:border-accent" />
          </label>
          {error && (
            <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700">
              {error}
            </p>
          )}
          <button type="submit" disabled={busy || !username.trim() || !password}
            className="w-full rounded-lg bg-accent px-5 py-2.5 text-sm font-medium text-white transition-opacity hover:opacity-90 disabled:opacity-50">
            {busy ? 'Logging in…' : 'Log in'}
          </button>
        </form>
        <p className="mt-4 text-[12.5px] leading-relaxed text-muted">
          Demo agents: <span className="font-medium text-body">sushil</span> or{' '}
          <span className="font-medium text-body">meera</span>, password{' '}
          <span className="font-medium text-body">resolvedesk-demo</span>.
        </p>
        <p className="mt-5 text-sm text-muted">
          Are you a customer?{' '}
          <a href="/help" className="font-medium text-accent hover:underline">
            Get help here
          </a>
        </p>
        <p className="mt-6 text-xs text-muted">Created with ❤ by Sushil</p>
      </div>
    </div>
  )
}

function MacrosPage({ macros, setMacros, showToast }: {
  macros: Macro[]; setMacros: (m: Macro[]) => void; showToast: (m: string) => void
}) {
  const [form, setForm] = useState({ title: '', category: '', body: '' })
  const [error, setError] = useState('')
  const inputCls = 'w-full rounded-lg border border-line bg-panel px-3.5 py-2.5 text-sm text-ink outline-none placeholder:text-muted focus:border-accent'

  async function create() {
    try {
      const macro = await api.createMacro(form)
      setMacros([...macros, macro].sort((a, b) => a.title.localeCompare(b.title)))
      setForm({ title: '', category: '', body: '' })
      showToast('Macro saved')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not save the macro')
    }
  }

  async function remove(macro: Macro) {
    if (!window.confirm(`Delete the "${macro.title}" macro?`)) return
    await api.deleteMacro(macro.id)
    setMacros(macros.filter((m) => m.id !== macro.id))
    showToast('Macro deleted')
  }

  return (
    <main className="min-w-0 flex-1 overflow-y-auto p-5 lg:p-8">
      <div className="max-w-[760px]">
        <h1 className="text-xl font-semibold tracking-tight text-ink">Macros</h1>
        <p className="mt-1 text-sm leading-relaxed text-muted">
          Ready-made replies for the questions that come every day. Insert one from
          the reply box, edit it, then send — nothing goes out untouched.
        </p>
        <div className="mt-6 space-y-3">
          {macros.map((m) => (
            <section key={m.id} className="rounded-xl border border-line bg-card p-5">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h2 className="text-sm font-semibold text-ink">{m.title}</h2>
                  {m.category && (
                    <p className="mt-0.5 text-[12.5px] text-muted">{title(m.category)}</p>
                  )}
                </div>
                <button onClick={() => remove(m)}
                  className="shrink-0 rounded-lg border border-red-200 px-3 py-1.5 text-[12.5px] text-red-700 hover:bg-red-50">
                  Delete
                </button>
              </div>
              <p className="mt-2.5 whitespace-pre-wrap text-[14px] leading-relaxed">{m.body}</p>
            </section>
          ))}
          {macros.length === 0 && (
            <p className="text-sm text-muted">No macros yet. Write the first one below.</p>
          )}
        </div>
        <section className="mt-4 rounded-xl border border-line bg-card p-5">
          <h2 className="text-sm font-semibold text-ink">New macro</h2>
          <div className="mt-4 space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <label className="block">
                <span className="mb-1.5 block text-[13px] font-medium text-ink">Title</span>
                <input value={form.title} placeholder="Refund timeline"
                  onChange={(e) => setForm({ ...form, title: e.target.value })}
                  className={inputCls} />
              </label>
              <label className="block">
                <span className="mb-1.5 block text-[13px] font-medium text-ink">Category (optional)</span>
                <select value={form.category}
                  onChange={(e) => setForm({ ...form, category: e.target.value })}
                  className={inputCls}>
                  <option value="">Any</option>
                  {['billing', 'bug', 'orders', 'returns', 'account'].map((c) => (
                    <option key={c} value={c}>{title(c)}</option>
                  ))}
                </select>
              </label>
            </div>
            <label className="block">
              <span className="mb-1.5 block text-[13px] font-medium text-ink">Reply text</span>
              <textarea value={form.body} rows={4}
                placeholder="Hi, thanks for writing in…"
                onChange={(e) => setForm({ ...form, body: e.target.value })}
                className={`${inputCls} resize-y leading-relaxed`} />
            </label>
            {error && <p className="text-sm text-red-700">{error}</p>}
            <button onClick={create} disabled={!form.title.trim() || !form.body.trim()}
              className="rounded-lg bg-accent px-5 py-2.5 text-sm font-medium text-white hover:opacity-90 disabled:opacity-50">
              Save macro
            </button>
          </div>
        </section>
      </div>
    </main>
  )
}

// Public customer page (/help): no login. The AI answers from the
// knowledge base first; only unsolved questions become tickets.
function CustomerPage() {
  const [form, setForm] = useState({ name: '', email: '', question: '' })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<CustomerAskResult | null>(null)
  const [outcome, setOutcome] = useState<'deflected' | 'ticket' | null>(null)
  const [ticketId, setTicketId] = useState<number | null>(null)

  const [rateForm, setRateForm] = useState({ ticketId: '', email: '' })
  const [rateTicket, setRateTicket] = useState<CustomerTicket | null>(null)
  const [rating, setRating] = useState(0)
  const [comment, setComment] = useState('')
  const [rateError, setRateError] = useState('')
  const [rated, setRated] = useState(false)

  const inputCls = 'w-full rounded-lg border border-line bg-panel px-3.5 py-2.5 text-sm text-ink outline-none placeholder:text-muted focus:border-accent'

  async function ask(e: React.FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    setOutcome(null)
    try {
      const res = await customerApi.ask(form.name.trim(), form.email.trim(), form.question.trim())
      setResult(res)
      if (!res.deflected_candidate) {
        setOutcome('ticket')
        setTicketId(res.ticket_id ?? null)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong. Try again.')
    } finally {
      setBusy(false)
    }
  }

  async function settle(solved: boolean) {
    if (!result) return
    setBusy(true)
    try {
      const res = await customerApi.settle(result.ask_id, form.email.trim(), solved)
      setOutcome(res.outcome === 'deflected' ? 'deflected' : 'ticket')
      setTicketId(res.ticket_id)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong. Try again.')
    } finally {
      setBusy(false)
    }
  }

  async function lookupTicket() {
    setRateError('')
    setRated(false)
    try {
      setRateTicket(await customerApi.ticket(Number(rateForm.ticketId), rateForm.email.trim()))
    } catch (err) {
      setRateTicket(null)
      setRateError(err instanceof Error ? err.message : 'Ticket not found for that email')
    }
  }

  async function submitRating() {
    if (!rateTicket || rating === 0) return
    try {
      await customerApi.csat(rateTicket.id, rateForm.email.trim(), rating, comment.trim())
      setRated(true)
    } catch (err) {
      setRateError(err instanceof Error ? err.message : 'Could not save your rating')
    }
  }

  return (
    <div className="mx-auto min-h-screen w-full max-w-[680px] px-4 py-10 lg:py-14">
      <p className="text-base font-semibold tracking-tight text-ink">
        ResolveDesk <span className="text-accent">AI</span>
        <span className="ml-2 text-sm font-normal text-muted">customer help</span>
      </p>
      <h1 className="mt-6 text-[24px] font-semibold tracking-tight text-ink">
        How can we help?
      </h1>
      <p className="mt-1.5 text-sm leading-relaxed text-muted">
        Ask your question and we will try to answer it straight from our help
        articles. If that does not solve it, a support agent gets a ticket —
        no repeating yourself.
      </p>

      <form onSubmit={ask} className="mt-6 space-y-4 rounded-xl border border-line bg-card p-6">
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block">
            <span className="mb-1.5 block text-[13px] font-medium text-ink">Your name</span>
            <input value={form.name} placeholder="Priya Sharma" autoComplete="name"
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              className={inputCls} />
          </label>
          <label className="block">
            <span className="mb-1.5 block text-[13px] font-medium text-ink">Email</span>
            <input value={form.email} placeholder="priya@example.com" autoComplete="email"
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              className={inputCls} />
          </label>
        </div>
        <label className="block">
          <span className="mb-1.5 block text-[13px] font-medium text-ink">Your question</span>
          <textarea value={form.question} rows={4}
            placeholder="How long does a refund take to come back to my bank account?"
            onChange={(e) => setForm({ ...form, question: e.target.value })}
            className={`${inputCls} resize-y leading-relaxed`} />
        </label>
        {error && (
          <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700">
            {error}
          </p>
        )}
        <button type="submit"
          disabled={busy || !form.name.trim() || !form.email.trim() || form.question.trim().length < 10}
          className="rounded-lg bg-accent px-5 py-2.5 text-sm font-medium text-white hover:opacity-90 disabled:opacity-50">
          {busy ? 'Looking it up…' : 'Ask'}
        </button>
      </form>

      {result?.deflected_candidate && outcome === null && (
        <section className="mt-4 rounded-xl border border-line bg-card p-6">
          <p className="text-[12.5px] font-semibold text-ai">Instant answer from our help articles</p>
          <p className="mt-2 whitespace-pre-wrap text-[15px] leading-relaxed">{result.answer}</p>
          <p className="mt-3 text-[12.5px] text-muted">
            Source: {result.sources?.map((s) => s.title).join(' · ')}
            {' · '}Match {Math.round(result.confidence * 100)}%
          </p>
          <p className="mt-5 text-sm font-medium text-ink">Did this solve it?</p>
          <div className="mt-2.5 flex flex-wrap gap-2">
            <button onClick={() => settle(true)} disabled={busy}
              className="rounded-lg bg-ink px-4 py-2 text-sm font-medium text-white hover:opacity-85 disabled:opacity-50">
              Yes, solved
            </button>
            <button onClick={() => settle(false)} disabled={busy}
              className="rounded-lg border border-line px-4 py-2 text-sm text-ink hover:bg-panel disabled:opacity-50">
              No, I still need help
            </button>
          </div>
        </section>
      )}

      {outcome === 'deflected' && (
        <section className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50 p-6">
          <p className="text-sm font-medium text-emerald-900">
            Glad that helped. No ticket was created.
          </p>
          <p className="mt-1 text-[13px] text-emerald-800">
            If anything else comes up, ask here again any time.
          </p>
        </section>
      )}

      {outcome === 'ticket' && (
        <section className="mt-4 rounded-xl border border-line bg-card p-6">
          <p className="text-sm font-medium text-ink">
            A support ticket has been created{ticketId ? ` — reference #${ticketId}` : ''}.
          </p>
          <p className="mt-1 text-[13px] leading-relaxed text-muted">
            {result && !result.deflected_candidate
              ? 'We could not find a confident instant answer, so a human will take it from here. '
              : ''}
            Our team replies by email. Keep your ticket reference and email handy —
            you can rate the help below once it is resolved.
          </p>
        </section>
      )}

      <section className="mt-10 rounded-xl border border-line bg-card p-6">
        <h2 className="text-[15px] font-semibold text-ink">Rate a resolved ticket</h2>
        <p className="mt-1 text-[13px] text-muted">
          Enter your ticket reference and the email you used. We will show the
          conversation so you can confirm it is yours.
        </p>
        <div className="mt-4 grid gap-3 sm:grid-cols-[140px_1fr_auto]">
          <input value={rateForm.ticketId} placeholder="Ticket #"
            inputMode="numeric" aria-label="Ticket reference"
            onChange={(e) => setRateForm({ ...rateForm, ticketId: e.target.value })}
            className={inputCls} />
          <input value={rateForm.email} placeholder="Your email" aria-label="Your email"
            onChange={(e) => setRateForm({ ...rateForm, email: e.target.value })}
            className={inputCls} />
          <button onClick={lookupTicket}
            disabled={!rateForm.ticketId.trim() || !rateForm.email.trim()}
            className="rounded-lg border border-line px-4 py-2.5 text-sm text-ink hover:bg-panel disabled:opacity-50">
            Find ticket
          </button>
        </div>
        {rateError && <p className="mt-3 text-sm text-red-700">{rateError}</p>}
        {rateTicket && (
          <div className="mt-4">
            <p className="text-sm font-medium text-ink">
              #{rateTicket.id} · {rateTicket.subject}
              <span className="ml-2 text-[12.5px] font-normal text-muted">
                {title(rateTicket.status)}
              </span>
            </p>
            <div className="mt-3 space-y-2.5">
              {rateTicket.messages.map((m) => (
                <div key={m.id} className="rounded-lg border border-line bg-panel px-3.5 py-2.5">
                  <p className="text-[12px] text-muted">
                    {m.kind === 'agent' ? 'Support team' : 'You'} · {ago(m.created_at)} ago
                  </p>
                  <p className="mt-0.5 whitespace-pre-wrap text-[13.5px] leading-relaxed">{m.body}</p>
                </div>
              ))}
            </div>
            {rateTicket.status !== 'resolved' ? (
              <p className="mt-4 text-[13px] text-muted">
                This ticket is not resolved yet — you can rate it once it is.
              </p>
            ) : rated || rateTicket.csat_rating ? (
              <p className="mt-4 text-sm text-emerald-800">
                Thanks for rating us {rated ? rating : rateTicket.csat_rating} out of 5.
              </p>
            ) : (
              <div className="mt-4">
                <p className="text-sm font-medium text-ink">How was the help?</p>
                <div className="mt-1.5 flex gap-1">
                  {[1, 2, 3, 4, 5].map((n) => (
                    <button key={n} onClick={() => setRating(n)}
                      aria-label={`Rate ${n} out of 5`}
                      className={`text-[26px] leading-none transition-colors ${
                        n <= rating ? 'text-amber-500' : 'text-line hover:text-amber-300'}`}>
                      ★
                    </button>
                  ))}
                </div>
                <textarea value={comment} rows={2}
                  placeholder="Anything you want to tell us? (optional)"
                  onChange={(e) => setComment(e.target.value)}
                  className={`${inputCls} mt-3 resize-none`} />
                <button onClick={submitRating} disabled={rating === 0}
                  className="mt-3 rounded-lg bg-accent px-5 py-2.5 text-sm font-medium text-white hover:opacity-90 disabled:opacity-50">
                  Send rating
                </button>
              </div>
            )}
          </div>
        )}
      </section>

      <p className="mt-8 text-xs text-muted">
        Agent? <a href="/" className="font-medium text-accent hover:underline">Log in to the inbox</a>
        {' · '}Created with ❤ by Sushil
      </p>
    </div>
  )
}
