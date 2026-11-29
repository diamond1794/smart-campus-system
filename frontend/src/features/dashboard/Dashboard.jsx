import { useEffect, useState } from 'react'
import { Link, Navigate, NavLink, useLocation, useNavigate, useParams } from 'react-router'
import { campusApi } from '../../services/campusApi.js'
import { useAuth } from '../auth/AuthContext.jsx'
import { rolePriority, roleRoutes } from '../auth/roleRoutes.js'
import SuccessToast from '../../components/SuccessToast.jsx'
import CampusLogo from '../../components/CampusLogo.jsx'

const dashboardConfigs = {
  student: {
    segment: 'student', label: 'Student Dashboard', role: 'student',
    navigation: [['', 'Overview'], ['calendar', 'Calendar'], ['learning', 'Learning'], ['profile', 'My profile'], ['resources', 'University documents'], ['appointments', 'Lecturer appointments'], ['assistant', 'AI assistant'], ['notifications', 'Notifications']],
    resources: {
      courses: '/courses?limit=50', documents: '/documents?limit=50', announcements: '/announcements?limit=10',
      appointments: '/appointments?limit=10', notifications: '/notifications?limit=20', profile: '/students/me',
    },
  },
  lecturer: {
    segment: 'lecturer', label: 'Lecturer Dashboard', role: 'lecturer',
    navigation: [['', 'Overview'], ['calendar', 'Calendar'], ['insights', 'Insights'], ['learning', 'Courses'], ['profile', 'My profile'], ['resources', 'Documents'], ['appointments', 'Appointments'], ['notifications', 'Notifications']],
    resources: {
      courses: '/courses?limit=50', documents: '/documents?limit=50', announcements: '/announcements?limit=10',
      appointments: '/appointments?limit=20', notifications: '/notifications?limit=20', profile: '/lecturers/me', lecturer_analytics: '/analytics/lecturer-summary',
    },
  },
  administrator: {
    segment: 'administrator', label: 'Administrator Dashboard', role: 'student_support_officer',
    navigation: [['', 'Overview'], ['calendar', 'Calendar'], ['appointments', 'Appointments'], ['resources', 'Knowledge'], ['notifications', 'Notifications']],
    resources: { documents: '/documents?limit=50', announcements: '/announcements?limit=10', appointments: '/appointments?limit=30', notifications: '/notifications?limit=20' },
  },
  departmentHead: {
    segment: 'department-head', label: 'Department Head Dashboard', role: 'department_admin',
    navigation: [['', 'Overview'], ['calendar', 'Calendar'], ['students', 'Student records'], ['student-stats', 'Student statistics'], ['academics', 'Academic management'], ['announcements', 'Announcements'], ['resources', 'Published knowledge'], ['notifications', 'Notifications']],
    resources: { departments: '/departments', student_stats: '/students/stats', documents: '/documents?limit=50', announcements: '/announcements?limit=30', appointments: '/appointments?limit=30', notifications: '/notifications?limit=20' },
  },
  universityManagement: {
    segment: 'university-management', label: 'University Management Dashboard', role: 'system_admin',
    navigation: [['', 'Overview'], ['calendar', 'Calendar'], ['announcements', 'Announcements'], ['analytics', 'Analytics'], ['students', 'Student records'], ['student-stats', 'Student statistics'], ['academics', 'Academic management'], ['resources', 'Documents'], ['accounts', 'Accounts and roles'], ['audit-logs', 'Audit logs'], ['departments', 'Departments'], ['notifications', 'Notifications']],
    resources: { analytics: '/analytics/summary', student_stats: '/students/stats', users: '/administrators/users?limit=250', roles: '/administrators/roles', departments: '/departments', lecturers: '/lecturers?limit=100', documents: '/documents?limit=50', announcements: '/announcements?limit=30', appointments: '/appointments?limit=30', notifications: '/notifications?limit=20' },
  },
}

const configsBySegment = Object.fromEntries(Object.values(dashboardConfigs).map((config) => [config.segment, config]))

function useDashboardData(token, resources) {
  const [data, setData] = useState({})
  const [loading, setLoading] = useState(true)
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    let active = true
    setLoading(true)
    const entries = Object.entries(resources)
    Promise.all(entries.map(async ([key, path]) => {
      try { return [key, await campusApi.get(path, token)] }
      catch (error) { return [key, { error: error.message }] }
    })).then((values) => {
      if (active) setData(Object.fromEntries(values))
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [token, resources, refreshKey])

  return { data, loading, refresh: () => setRefreshKey((value) => value + 1) }
}

function Panel({ title, action, children, id }) {
  return <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6" id={id}>
    <div className="mb-5 flex items-center justify-between gap-3"><h2 className="font-semibold text-blue-950">{title}</h2>{action}</div>
    {children}
  </section>
}

function StatusBadge({ status }) {
  const normalized = status || 'unknown'
  const isActive = normalized === 'active'
  const isInactive = ['inactive', 'suspended', 'disabled', 'rejected', 'archived'].includes(normalized)
  const colors = isActive
    ? 'bg-emerald-100 text-emerald-800'
    : isInactive
      ? 'bg-rose-100 text-rose-800'
      : 'bg-amber-100 text-amber-800'
  const dot = isActive ? 'bg-emerald-600' : isInactive ? 'bg-rose-600' : 'bg-amber-600'
  return <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold capitalize ${colors}`}><span aria-hidden="true" className={`size-1.5 rounded-full ${dot}`}/>{normalized.replaceAll('_', ' ')}</span>
}

function EmptyState({ title = 'Nothing to show yet.', detail = 'New information will appear here when it is available.' }) {
  return <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 px-4 py-8 text-center"><p className="text-sm font-medium text-slate-700">{title}</p><p className="mt-1 text-sm text-slate-500">{detail}</p></div>
}

function LoadError({ message, onRetry }) {
  if (!message) return null
  return <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-800"><p role="alert">{message}</p><button className="font-semibold underline" onClick={onRetry} type="button">Retry</button></div>
}

function MetricCard({ label, value, note }) {
  return <article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"><p className="text-sm font-medium text-slate-500">{label}</p><p className="mt-3 text-3xl font-semibold tracking-tight text-blue-950">{value ?? '—'}</p>{note && <p className="mt-2 text-xs text-slate-500">{note}</p>}</article>
}

function DistributionChart({ title, rows, labelKey = 'status', valueKey = 'count', color = 'bg-blue-700', colorByLabel = {} }) {
  const maximum = Math.max(1, ...(rows || []).map((row) => Number(row[valueKey] || 0)))
  return <Panel title={title}>{rows?.length ? <div className="space-y-4">{rows.map((row) => {
    const value = Number(row[valueKey] || 0)
    return <div key={row[labelKey]}><div className="mb-1.5 flex justify-between gap-3 text-sm"><span className="capitalize text-slate-700">{String(row[labelKey]).replaceAll('_', ' ')}</span><span className="font-semibold text-blue-950">{value}</span></div><div aria-label={`${row[labelKey]}: ${value}`} className="h-2.5 overflow-hidden rounded-full bg-slate-100" role="img"><div className={`h-full rounded-full ${colorByLabel[row[labelKey]] || color}`} style={{ width: `${value ? Math.max(4, value / maximum * 100) : 0}%` }}/></div></div>
  })}</div> : <EmptyState title="No data is available yet."/>}</Panel>
}

function LecturerInsights({ data, loading, refresh }) {
  if (loading && !data) return <LoadingCards/>
  if (data?.error) return <LoadError message={data.error} onRetry={refresh}/>
  const stats = data || {}
  return <>
    <PageHeading config={{ label: 'Lecturer Dashboard' }} subtitle="Department and activity insights"/>
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"><MetricCard label="Students in your department" value={stats.department_students ?? 0}/><MetricCard label="Active department courses" value={stats.department_active_courses ?? 0}/><MetricCard label="Your appointment requests" value={stats.appointments_total ?? 0}/><MetricCard label="Documents you uploaded" value={stats.documents_uploaded ?? 0}/></div>
    <div className="mt-5 grid gap-5 xl:grid-cols-2"><DistributionChart title="Appointment status" rows={stats.appointments_by_status}/><DistributionChart title="Your uploaded documents" rows={stats.documents_by_status} color="bg-teal-700"/></div>
    <p className="mt-4 text-xs leading-5 text-slate-500">Department figures summarize active records associated with your assigned department. Appointment and document figures are scoped to your account.</p>
  </>
}

function dayKey(value) {
  const date = value instanceof Date ? value : new Date(value)
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
}

function CalendarPage({ config, appointments, announcements, loading }) {
  const [month, setMonth] = useState(() => new Date(new Date().getFullYear(), new Date().getMonth(), 1))
  const [selectedDay, setSelectedDay] = useState(() => dayKey(new Date()))
  const events = [
    ...(appointments || []).map((item) => ({
      id: `appointment-${item.id}`, type: 'Appointment', title: item.subject,
      date: new Date(item.scheduled_start), status: item.appointment_status,
    })),
    ...(announcements || []).filter((item) => item.publish_at).map((item) => ({
      id: `announcement-${item.id}`, type: 'Announcement', title: item.title,
      date: new Date(item.publish_at), status: 'published',
    })),
  ].sort((left, right) => left.date - right.date)
  const eventsByDay = new Map()
  for (const event of events) {
    const key = dayKey(event.date)
    eventsByDay.set(key, [...(eventsByDay.get(key) || []), event])
  }
  const firstWeekday = month.getDay()
  const dayCount = new Date(month.getFullYear(), month.getMonth() + 1, 0).getDate()
  const cellCount = Math.ceil((firstWeekday + dayCount) / 7) * 7
  const cells = Array.from({ length: cellCount }, (_, index) => new Date(month.getFullYear(), month.getMonth(), index - firstWeekday + 1))
  const selectedEvents = eventsByDay.get(selectedDay) || []
  const todayKey = dayKey(new Date())
  const upcoming = events.filter((event) => dayKey(event.date) >= todayKey).slice(0, 8)
  const shiftMonth = (amount) => {
    const next = new Date(month.getFullYear(), month.getMonth() + amount, 1)
    setMonth(next); setSelectedDay(dayKey(next))
  }

  return <>
    <PageHeading config={config} subtitle="Campus calendar"/>
    {loading && <p className="mb-4 text-sm text-slate-500" role="status">Updating calendar…</p>}
    <div className="grid gap-5 xl:grid-cols-[1.4fr_0.6fr]">
      <Panel title={month.toLocaleDateString(undefined, { month: 'long', year: 'numeric' })} action={<div className="flex gap-2"><button aria-label="Previous month" className="rounded-lg border border-slate-200 px-3 py-2 text-sm hover:bg-slate-50" onClick={() => shiftMonth(-1)} type="button">←</button><button aria-label="Next month" className="rounded-lg border border-slate-200 px-3 py-2 text-sm hover:bg-slate-50" onClick={() => shiftMonth(1)} type="button">→</button></div>}>
        <div className="grid grid-cols-7 gap-1 sm:gap-2">{['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].map((label) => <div className="py-2 text-center text-xs font-semibold uppercase text-slate-400" key={label}>{label}</div>)}
          {cells.map((date) => {
            const key = dayKey(date), dailyEvents = eventsByDay.get(key) || [], inMonth = date.getMonth() === month.getMonth()
            return <button aria-label={`${date.toLocaleDateString()}, ${dailyEvents.length} events`} aria-pressed={selectedDay === key} className={`min-h-20 overflow-hidden rounded-xl border p-1.5 text-left transition sm:min-h-24 sm:p-2 ${!inMonth ? 'border-transparent bg-slate-50/70 text-slate-300' : selectedDay === key ? 'border-blue-500 bg-blue-50 ring-2 ring-blue-100' : 'border-slate-100 bg-white hover:border-blue-200'} ${key === todayKey ? 'font-bold' : ''}`} key={key} onClick={() => setSelectedDay(key)} type="button">
              <span className="text-xs sm:text-sm">{date.getDate()}</span><span className="mt-1 block space-y-1">{dailyEvents.slice(0, 2).map((event) => <span className={`block truncate rounded px-1 py-0.5 text-[9px] font-medium sm:text-[10px] ${event.type === 'Appointment' ? 'bg-teal-50 text-teal-800' : 'bg-indigo-50 text-indigo-800'}`} key={event.id}>{event.title}</span>)}{dailyEvents.length > 2 && <span className="block text-[9px] text-slate-500">+{dailyEvents.length - 2} more</span>}</span>
            </button>
          })}
        </div>
        <div className="mt-4 flex flex-wrap gap-4 text-xs text-slate-600"><span><i className="mr-2 inline-block size-2.5 rounded-full bg-teal-500"/>Appointments</span><span><i className="mr-2 inline-block size-2.5 rounded-full bg-indigo-500"/>Announcements</span></div>
      </Panel>
      <div className="space-y-5">
        <Panel title={new Date(`${selectedDay}T12:00:00`).toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })}>{selectedEvents.length ? <div className="divide-y divide-slate-100">{selectedEvents.map((event) => <article className="py-3 first:pt-0" key={event.id}><p className="text-xs font-semibold uppercase text-blue-700">{event.type} · {event.status.replaceAll('_', ' ')}</p><h3 className="mt-1 font-semibold text-blue-950">{event.title}</h3><p className="mt-1 text-sm text-slate-500">{event.date.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}{event.type === 'Appointment' ? ` – ${event.status}` : ''}</p></article>)}</div> : <EmptyState title="No events on this day." detail="Appointments and published announcements appear here."/>}</Panel>
        <Panel title="Coming up">{upcoming.length ? <div className="divide-y divide-slate-100">{upcoming.map((event) => <article className="py-3 first:pt-0" key={event.id}><p className="text-xs font-semibold text-slate-500">{event.date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })} · {event.type}</p><p className="mt-1 text-sm font-medium text-blue-950">{event.title}</p></article>)}</div> : <EmptyState title="Nothing coming up yet."/>}</Panel>
      </div>
    </div>
  </>
}

function LoadingCards() {
  return <div className="grid animate-pulse gap-4 sm:grid-cols-2 xl:grid-cols-4"><div className="h-28 rounded-2xl bg-slate-200"/><div className="h-28 rounded-2xl bg-slate-200"/><div className="h-28 rounded-2xl bg-slate-200"/><div className="h-28 rounded-2xl bg-slate-200"/></div>
}

function DashboardShell({ config, user, data, unreadCount, children, onSignOut }) {
  const location = useLocation()
  const navigate = useNavigate()
  const [mobileOpen, setMobileOpen] = useState(false)
  const [search, setSearch] = useState('')
  const [successMessage, setSuccessMessage] = useState('')
  const base = `/dashboard/${config.segment}`
  const initials = `${user.first_name?.[0] || ''}${user.last_name?.[0] || ''}`.toUpperCase()

  useEffect(() => { setMobileOpen(false) }, [location.pathname])
  useEffect(() => {
    setSuccessMessage(location.state?.successMessage || '')
  }, [location.key])

  return <div className="min-h-screen bg-slate-50 text-slate-900">
    <SuccessToast message={successMessage} onClose={() => setSuccessMessage('')}/>
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white">
      <div className="flex h-[72px] items-center justify-between gap-4 px-4 sm:px-6">
        <div className="flex min-w-0 items-center gap-3">
          <button aria-label="Open dashboard navigation" aria-expanded={mobileOpen} className="grid size-10 place-items-center rounded-xl border border-slate-200 text-blue-900 lg:hidden" onClick={() => setMobileOpen((value) => !value)} type="button"><span aria-hidden="true" className="text-xl">☰</span></button>
          <Link className="flex shrink-0 items-center gap-2.5" to={base}><CampusLogo className="size-9 rounded-lg border border-slate-200 p-0.5"/><span className="hidden text-sm font-semibold text-blue-950 sm:inline">Smart Campus</span></Link>
        </div>
        <label className="hidden max-w-xl flex-1 lg:block"><span className="sr-only">Search this dashboard</span><input className="w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-4 focus:ring-blue-100" placeholder="Search the information on this page…" type="search" value={search} onChange={(event) => setSearch(event.target.value)} /></label>
        <div className="flex items-center gap-2 sm:gap-3">
          <button aria-label={`${unreadCount} unread notifications`} className="relative grid size-10 place-items-center rounded-xl text-blue-900 hover:bg-blue-50" onClick={() => navigate(`${base}/notifications`)} type="button"><svg aria-hidden="true" className="size-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.8"><path strokeLinecap="round" strokeLinejoin="round" d="M15 17h5l-1.4-1.4A2 2 0 0 1 18 14.2V11a6 6 0 0 0-4.5-5.8V4a1.5 1.5 0 0 0-3 0v1.2A6 6 0 0 0 6 11v3.2a2 2 0 0 1-.6 1.4L4 17h5m6 0a3 3 0 0 1-6 0"/></svg>{unreadCount > 0 && <span className="absolute right-1 top-1 grid min-h-4 min-w-4 place-items-center rounded-full bg-blue-700 px-1 text-[10px] font-bold text-white">{unreadCount}</span>}</button>
          <div className="hidden text-right sm:block"><p className="max-w-40 truncate text-sm font-semibold text-blue-950">{user.first_name} {user.last_name}</p><p className="text-xs text-slate-500">{config.label.replace(' Dashboard', '')}</p></div>
          <span className="grid size-10 place-items-center rounded-full bg-blue-100 text-sm font-semibold text-blue-900" aria-hidden="true">{initials || 'U'}</span>
          <button className="hidden rounded-xl border border-slate-200 px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 md:inline-flex" onClick={onSignOut} type="button">Sign out</button>
        </div>
      </div>
      <div className="border-t border-slate-100 px-4 py-2.5 lg:hidden"><label><span className="sr-only">Search this dashboard</span><input className="w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm outline-none focus:border-blue-500" placeholder="Search this page…" type="search" value={search} onChange={(event) => setSearch(event.target.value)} /></label></div>
    </header>
    <div className="mx-auto flex max-w-[1600px]">
      {mobileOpen && <button aria-label="Close navigation" className="fixed inset-0 top-[117px] z-30 bg-blue-950/30 lg:hidden" onClick={() => setMobileOpen(false)} type="button"/>}
      <aside className={`${mobileOpen ? 'fixed bottom-0 left-0 top-[117px] z-40 block w-72 shadow-xl' : 'hidden'} w-64 shrink-0 border-r border-slate-200 bg-white p-4 lg:sticky lg:top-[72px] lg:block lg:h-[calc(100vh-72px)]`}>
        <p className="px-3 pb-3 pt-2 text-xs font-semibold uppercase tracking-[0.14em] text-slate-400">Workspace</p>
        <nav aria-label="Dashboard sections" className="space-y-1">{config.navigation.map(([path, label]) => <NavLink end={!path} key={label} to={`${base}${path ? `/${path}` : ''}`} className={({ isActive }) => `block rounded-xl px-3 py-2.5 text-sm font-medium transition ${isActive ? 'bg-blue-50 text-blue-900' : 'text-slate-600 hover:bg-slate-50 hover:text-blue-900'}`}>{label}</NavLink>)}</nav>
        <div className="absolute bottom-4 left-4 right-4 border-t border-slate-100 pt-4 lg:static lg:mt-8 lg:border-0 lg:pt-0"><button className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-left text-sm font-medium text-slate-600 hover:bg-slate-50 md:hidden" onClick={onSignOut} type="button">Sign out</button><p className="hidden px-3 text-xs leading-5 text-slate-400 lg:block">Signed in as<br/><span className="break-all text-slate-500">{user.email}</span></p></div>
      </aside>
      <main className="min-w-0 flex-1 p-4 sm:p-6 lg:p-8">{children(search)}</main>
    </div>
  </div>
}

function filterRows(rows, query, fields) {
  const term = query.trim().toLowerCase()
  if (!term) return rows
  return rows.filter((row) => fields.some((field) => String(row[field] ?? '').toLowerCase().includes(term)))
}

function ResourceList({ rows, error, loading, retry, search, fields, render, emptyTitle }) {
  if (loading && (!rows || rows.length === 0)) return <p role="status" className="py-8 text-center text-sm text-slate-500">Loading information…</p>
  if (error) return <LoadError message={error} onRetry={retry}/>
  const list = filterRows(rows || [], search, fields)
  if (!list.length) return <EmptyState title={search ? 'No matching results.' : emptyTitle}/>
  return <div className="divide-y divide-slate-100">{list.map(render)}</div>
}

function AnnouncementRows({ rows, search, error, retry, loading }) {
  return <ResourceList rows={rows} error={error} loading={loading} retry={retry} search={search} fields={['title', 'body']} emptyTitle="No published announcements yet." render={(item) => <article className="py-4 first:pt-0" key={item.id}><h3 className="font-semibold text-blue-950">{item.title}</h3><p className="mt-1 line-clamp-3 text-sm leading-6 text-slate-600">{item.body}</p>{item.publish_at && <p className="mt-2 text-xs text-slate-400">{new Date(item.publish_at).toLocaleDateString()}</p>}</article>}/> 
}

function NotificationRows({ rows, search, error, retry, loading, onRead }) {
  return <ResourceList rows={rows} error={error} loading={loading} retry={retry} search={search} fields={['title', 'body', 'notification_type']} emptyTitle="You’re all caught up." render={(item) => <article className="flex items-start justify-between gap-4 py-4 first:pt-0" key={item.id}><div><h3 className="font-semibold text-blue-950">{item.title}</h3><p className="mt-1 text-sm leading-6 text-slate-600">{item.body}</p><p className="mt-2 text-xs text-slate-400">{item.notification_type.replaceAll("_", " ")} · {new Date(item.created_at).toLocaleString()}</p></div>{!item.read_at && <button className="shrink-0 rounded-lg px-3 py-2 text-xs font-semibold text-blue-800 hover:bg-blue-50" onClick={() => onRead(item.id)} type="button">Mark read</button>}</article>}/> 
}

function AppointmentsRows({ rows, search, error, retry, loading, token, canManage }) {
  const [errorAction, setErrorAction] = useState('')
  const [notes, setNotes] = useState({})
  const update = async (item, status) => {
    setErrorAction('')
    try { await campusApi.patch(`/appointments/${item.id}`, { appointment_status: status, staff_note: notes[item.id] ?? item.staff_note ?? null }, token); retry() }
    catch (err) { setErrorAction(err.message) }
  }
  return <>{errorAction && <p className="mb-3 rounded-xl bg-rose-50 p-3 text-sm text-rose-800" role="alert">{errorAction}</p>}<ResourceList rows={rows} error={error} loading={loading} retry={retry} search={search} fields={['subject', 'appointment_status', 'student_note', 'lecturer_name', 'lecturer_job_title']} emptyTitle="No appointments are listed." render={(item) => <article className="flex flex-wrap items-start justify-between gap-3 py-4 first:pt-0" key={item.id}><div className="min-w-0 flex-1"><h3 className="font-semibold text-blue-950">{item.subject}</h3>{item.lecturer_name && <p className="mt-1 text-sm text-slate-600">Lecturer: {item.lecturer_name}{item.lecturer_job_title ? ` · ${item.lecturer_job_title}` : ''}</p>}{item.student_name && <p className="mt-1 text-sm text-slate-600">Student: {item.student_name}</p>}<p className="mt-1 text-sm text-slate-500">{new Date(item.scheduled_start).toLocaleString()}</p>{item.student_note && <p className="mt-2 max-w-2xl text-sm text-slate-600">Student message: {item.student_note}</p>}{item.staff_note && <p className="mt-2 max-w-2xl text-sm text-slate-600">Staff reply: {item.staff_note}</p>}{canManage && ['requested', 'confirmed'].includes(item.appointment_status) && <label className="mt-3 block max-w-xl"><span className="mb-1 block text-xs font-medium text-slate-600">Reply to student</span><textarea className="min-h-16 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" maxLength={5000} value={notes[item.id] ?? item.staff_note ?? ''} onChange={(event) => setNotes((current) => ({ ...current, [item.id]: event.target.value }))}/></label>}</div><div className="flex flex-col items-end gap-2"><span className="rounded-full bg-blue-50 px-3 py-1.5 text-xs font-semibold capitalize text-blue-800">{item.appointment_status.replace('_', ' ')}</span>{canManage && ['requested', 'confirmed'].includes(item.appointment_status) && <div className="flex flex-wrap justify-end gap-2">{item.appointment_status === 'requested' && <><button className="rounded-lg bg-blue-800 px-3 py-2 text-xs font-semibold text-white" onClick={() => update(item, 'confirmed')} type="button">Approve / reply</button><button className="rounded-lg border border-rose-200 px-3 py-2 text-xs font-semibold text-rose-700" onClick={() => update(item, 'rejected')} type="button">Reject</button></>}{item.appointment_status === 'confirmed' && <button className="rounded-lg bg-blue-800 px-3 py-2 text-xs font-semibold text-white" onClick={() => update(item, 'confirmed')} type="button">Send reply</button>}<button className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700" onClick={() => update(item, 'cancelled')} type="button">Cancel</button>{item.appointment_status === 'confirmed' && <button className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700" onClick={() => update(item, 'completed')} type="button">Complete</button>}</div>}</div></article>}/></>
}

function CourseRows({ rows, search, error, retry, loading }) {
  return <ResourceList rows={rows} error={error} loading={loading} retry={retry} search={search} fields={['title', 'course_code', 'description']} emptyTitle="No courses are listed yet." render={(item) => <article className="py-4 first:pt-0" key={item.id}><p className="text-xs font-bold uppercase tracking-wide text-blue-700">{item.course_code}</p><h3 className="mt-1 font-semibold text-blue-950">{item.title}</h3>{item.description && <p className="mt-1 text-sm text-slate-600">{item.description}</p>}</article>}/> 
}

function DocumentRows({ rows, search, error, retry, loading }) {
  return <ResourceList rows={rows} error={error} loading={loading} retry={retry} search={search} fields={['title', 'description', 'mime_type']} emptyTitle="No published documents are available." render={(item) => <article className="py-4 first:pt-0" key={item.id}><h3 className="font-semibold text-blue-950">{item.title}</h3>{item.description && <p className="mt-1 text-sm leading-6 text-slate-600">{item.description}</p>}<span className="mt-2 inline-flex rounded-full bg-slate-100 px-2.5 py-1 text-xs capitalize text-slate-600">{item.access_scope}</span></article>}/> 
}

function UserRows({ rows, search, error, retry, loading }) {
  return <ResourceList rows={rows} error={error} loading={loading} retry={retry} search={search} fields={['email', 'first_name', 'last_name', 'account_status']} emptyTitle="No user accounts found." render={(item) => <article className="flex flex-wrap items-center justify-between gap-3 py-4 first:pt-0" key={item.id}><div><h3 className="font-semibold text-blue-950">{item.first_name} {item.last_name}</h3><p className="mt-1 text-sm text-slate-500">{item.email}</p></div><div className="flex flex-wrap gap-2">{item.roles?.map((role) => <span className="rounded-full bg-blue-50 px-2.5 py-1 text-xs font-medium text-blue-800" key={role.role_code}>{role.display_name}</span>)}</div></article>}/> 
}

function AccountAdministration({ token, users, roles, error, loading, refresh, search }) {
  const [statusFilter, setStatusFilter] = useState('')
  const [roleFilter, setRoleFilter] = useState('')
  const [verifiedFilter, setVerifiedFilter] = useState('')
  const [accountRows, setAccountRows] = useState(users || [])
  const [accountLoading, setAccountLoading] = useState(false)
  const [accountError, setAccountError] = useState('')
  const [offset, setOffset] = useState(0)
  const pageSize = 50
  const [roleChoices, setRoleChoices] = useState({})
  const [busyId, setBusyId] = useState(null)
  const [actionError, setActionError] = useState('')
  const roleList = Array.isArray(roles) ? roles : []
  const visibleUsers = accountRows

  useEffect(() => { setOffset(0) }, [search, statusFilter, roleFilter, verifiedFilter])

  useEffect(() => {
    let active = true
    const query = new URLSearchParams({ limit: String(pageSize), offset: String(offset) })
    if (search.trim().length >= 1) query.set('q', search.trim())
    if (statusFilter) query.set('account_status', statusFilter)
    if (roleFilter) query.set('role_code', roleFilter)
    if (verifiedFilter) query.set('verified', String(verifiedFilter === 'verified'))
    setAccountLoading(true); setAccountError('')
    campusApi.get(`/administrators/users?${query}`, token)
      .then((result) => { if (active) setAccountRows(result) })
      .catch((err) => { if (active) setAccountError(err.message) })
      .finally(() => { if (active) setAccountLoading(false) })
    return () => { active = false }
  }, [token, search, statusFilter, roleFilter, verifiedFilter, offset, users])

  const changeStatus = async (user, account_status) => {
    setActionError(''); setBusyId(user.id)
    try { await campusApi.patch(`/administrators/users/${user.id}/status`, { account_status }, token); refresh() }
    catch (err) { setActionError(err.message) }
    finally { setBusyId(null) }
  }
  const changeRole = async (user, roleCode, remove = false) => {
    if (!roleCode) return
    setActionError(''); setBusyId(user.id)
    try {
      const path = `/administrators/users/${user.id}/roles/${encodeURIComponent(roleCode)}`
      if (remove) await campusApi.delete(path, token)
      else await campusApi.post(path, {}, token)
      refresh()
    } catch (err) { setActionError(err.message) }
    finally { setBusyId(null) }
  }

  return <>
    {actionError && <p className="mb-4 rounded-xl bg-rose-50 p-3 text-sm text-rose-800" role="alert">{actionError}</p>}
    <Panel title="Filter accounts"><div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3"><label className="block"><span className="mb-1 block text-xs font-medium text-slate-600">Account status</span><select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}><option value="">All statuses</option>{['active', 'pending', 'suspended', 'disabled'].map((status) => <option key={status} value={status}>{status}</option>)}</select></label><label className="block"><span className="mb-1 block text-xs font-medium text-slate-600">Role</span><select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" value={roleFilter} onChange={(event) => setRoleFilter(event.target.value)}><option value="">All roles</option>{roleList.map((role) => <option key={role.role_code} value={role.role_code}>{role.display_name}</option>)}</select></label><label className="block"><span className="mb-1 block text-xs font-medium text-slate-600">Verification</span><select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" value={verifiedFilter} onChange={(event) => setVerifiedFilter(event.target.value)}><option value="">All accounts</option><option value="verified">Verified</option><option value="unverified">Unverified</option></select></label></div></Panel>
    <div className="mt-5"><Panel title="Accounts">
      {accountError ? <LoadError message={accountError} onRetry={refresh}/> : accountLoading && !visibleUsers.length ? <p className="py-8 text-center text-sm text-slate-500" role="status">Loading accounts…</p> : !visibleUsers.length ? <EmptyState title="No accounts match these filters."/> : <div className="divide-y divide-slate-100">{visibleUsers.map((user) => <article className="py-5 first:pt-0" key={user.id}>
        <div className="flex flex-wrap items-start justify-between gap-4"><div className="min-w-0"><div className="flex flex-wrap items-center gap-2"><h3 className="font-semibold text-blue-950">{user.first_name} {user.last_name}</h3>{user.is_sample_data && <span className="rounded-full bg-amber-50 px-2 py-1 text-[10px] font-semibold uppercase text-amber-800">Sample</span>}</div><p className="mt-1 break-all text-sm text-slate-500">{user.email}</p>{user.roles?.some((role) => role.role_code === 'lecturer') && <p className="mt-1 text-xs font-medium text-blue-800">Lecturer applicant · Staff ID: {user.staff_number || 'Not provided'} · Department ID: {user.lecturer_department_id || 'Not provided'}</p>}<p className="mt-1 text-xs text-slate-500">Created {user.created_at ? new Date(user.created_at).toLocaleDateString() : '—'} · {user.phone_verified_at || user.email_verified_at ? 'Verified' : 'Unverified'}</p></div>
          <div className="flex flex-wrap items-center gap-2"><StatusBadge status={user.account_status}/><label className="flex items-center gap-2 text-xs font-medium text-slate-600"><span>Change status</span><select aria-label={`Status for ${user.email}`} className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 capitalize" disabled={busyId === user.id} value={user.account_status} onChange={(event) => changeStatus(user, event.target.value)}>{['active', 'pending', 'suspended', 'disabled'].map((status) => <option key={status} value={status}>{status}</option>)}</select></label></div>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-2">{user.roles?.map((role) => <span className="inline-flex items-center gap-1 rounded-full bg-blue-50 py-1 pl-2.5 pr-1 text-xs font-medium text-blue-800" key={role.role_code}>{role.display_name}<button aria-label={`Remove ${role.display_name} from ${user.email}`} className="grid size-5 place-items-center rounded-full hover:bg-blue-100" disabled={busyId === user.id} onClick={() => changeRole(user, role.role_code, true)} type="button">×</button></span>)}
          <div className="flex items-center gap-2"><select aria-label={`Role to add to ${user.email}`} className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs" value={roleChoices[user.id] || ''} onChange={(event) => setRoleChoices((current) => ({ ...current, [user.id]: event.target.value }))}><option value="">Add a role…</option>{roleList.filter((role) => !user.roles?.some((assigned) => assigned.role_code === role.role_code)).map((role) => <option key={role.role_code} value={role.role_code}>{role.display_name}</option>)}</select><button className="rounded-lg border border-blue-200 px-3 py-2 text-xs font-semibold text-blue-800 disabled:opacity-50" disabled={!roleChoices[user.id] || busyId === user.id} onClick={() => changeRole(user, roleChoices[user.id])} type="button">Add role</button></div>
        </div>
      </article>)}</div>}
      <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-4"><span className="text-xs text-slate-500">Showing up to {pageSize} accounts · page {Math.floor(offset / pageSize) + 1}</span><div className="flex gap-2"><button className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold disabled:opacity-40" disabled={offset === 0 || accountLoading} onClick={() => setOffset((value) => Math.max(0, value - pageSize))} type="button">Previous</button><button className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold disabled:opacity-40" disabled={visibleUsers.length < pageSize || accountLoading} onClick={() => setOffset((value) => value + pageSize)} type="button">Next</button></div></div>
    </Panel></div>
  </>
}

function DateSeriesChart({ title, data, valueKey, color = '#1d4ed8' }) {
  if (!data?.length) return <Panel title={title}><EmptyState title="No activity for this date range."/></Panel>
  const width = 760, height = 230, left = 34, right = 12, top = 18, bottom = 44
  const max = Math.max(1, ...data.map((item) => Number(item[valueKey] || 0)))
  const plotWidth = width - left - right, plotHeight = height - top - bottom
  const slot = plotWidth / data.length, barWidth = Math.max(5, slot * 0.58)
  const labelEvery = Math.max(1, Math.ceil(data.length / 10))
  return <Panel title={title}><div className="overflow-x-auto"><svg aria-label={title} className="h-56 min-w-[680px] w-full" role="img" viewBox={`0 0 ${width} ${height}`}>
    {[0, 0.5, 1].map((fraction) => { const y = top + plotHeight * fraction; return <g key={fraction}><line stroke="#e2e8f0" x1={left} x2={width - right} y1={y} y2={y}/><text fill="#64748b" fontSize="10" textAnchor="end" x={left - 6} y={y + 4}>{Math.round(max * (1 - fraction))}</text></g>})}
    {data.map((item, index) => { const value = Number(item[valueKey] || 0), barHeight = value ? Math.max(2, (value / max) * plotHeight) : 0, x = left + index * slot + (slot - barWidth) / 2, y = top + plotHeight - barHeight; return <g key={item.date}><title>{`${item.date}: ${value}`}</title><rect fill={color} height={barHeight} rx="2" width={barWidth} x={x} y={y}/>{index % labelEvery === 0 && <text fill="#64748b" fontSize="9" textAnchor="middle" x={x + barWidth / 2} y={height - 12}>{String(item.date).slice(5)}</text>}</g>})}
  </svg></div></Panel>
}

function AdminAnalyticsPage({ token, summary, studentStats }) {
  const today = new Date().toISOString().slice(0, 10)
  const startDefault = new Date(Date.now() - 29 * 86400000).toISOString().slice(0, 10)
  const [filters, setFilters] = useState({ start_date: startDefault, end_date: today })
  const [applied, setApplied] = useState(filters)
  const [report, setReport] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const setFilter = (key) => (event) => setFilters((current) => ({ ...current, [key]: event.target.value }))

  useEffect(() => {
    let active = true
    const query = new URLSearchParams(applied).toString()
    setLoading(true); setError('')
    campusApi.get(`/analytics/reports?${query}`, token).then((value) => { if (active) setReport(value) })
      .catch((err) => { if (active) setError(err.message) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [token, applied])

  const byDate = (rows, valueKey, actionKey = null) => {
    const values = new Map()
    for (const row of rows || []) values.set(row.date, (values.get(row.date) || 0) + Number(row[valueKey] || (actionKey ? row[actionKey] : 0)))
    return [...values].map(([date, value]) => ({ date, [valueKey]: value }))
  }
  const documentSeries = byDate(report?.document_usage, 'events')
  const accountStatusRows = Object.entries(summary?.account_status_breakdown || {}).map(([status, count]) => ({ status, count }))
  const announcementStatusRows = Object.entries(summary?.announcement_stats || {}).map(([status, count]) => ({ status, count }))
  const studentsByProgramme = (studentStats?.by_programme || []).map((item) => ({ programme: item.programme_name, count: item.student_count }))
  const summaryMetrics = [
    ['Registered students', summary?.total_students], ['Lecturers', summary?.total_lecturers], ['Departments', summary?.total_departments], ['Programmes', summary?.total_programmes],
    ['Courses', summary?.total_courses], ['Verified accounts', summary?.verified_accounts], ['Unverified accounts', summary?.unverified_accounts], ['Active accounts', summary?.active_accounts],
    ['Suspended accounts', summary?.suspended_accounts], ['Disabled accounts', summary?.disabled_accounts],
    ['Pending appointments', summary?.pending_appointments], ['Uploaded documents', summary?.uploaded_documents], ['Published announcements', summary?.announcement_stats?.published], ['Chatbot questions', summary?.chatbot_usage?.questions],
  ]

  return <>
    <div className="mb-6"><PageHeading config={{ label: 'University Management Dashboard' }} subtitle="Administration analytics"/></div>
    <Panel title="Report date range"><form className="grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end" onSubmit={(event) => { event.preventDefault(); setApplied({ ...filters }) }}><label className="block"><span className="mb-1 block text-xs font-medium text-slate-600">From</span><input className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm" max={filters.end_date} required type="date" value={filters.start_date} onChange={setFilter('start_date')}/></label><label className="block"><span className="mb-1 block text-xs font-medium text-slate-600">To</span><input className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm" min={filters.start_date} max={today} required type="date" value={filters.end_date} onChange={setFilter('end_date')}/></label><button className="rounded-xl bg-blue-800 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-900" type="submit">Apply dates</button></form></Panel>
    {error && <div className="mt-4"><LoadError message={error} onRetry={() => setApplied({ ...applied })}/></div>}
    <div className="mt-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{summaryMetrics.map(([label, value]) => <MetricCard key={label} label={label} value={loading ? '…' : value ?? 0}/>)}</div>
    <div className="mt-5 grid gap-5 xl:grid-cols-3"><DistributionChart title="Accounts by status" rows={accountStatusRows} colorByLabel={{ active: 'bg-emerald-600', pending: 'bg-amber-500', suspended: 'bg-rose-600', disabled: 'bg-rose-800' }}/><DistributionChart title="Announcements by status" rows={announcementStatusRows} colorByLabel={{ published: 'bg-emerald-600', draft: 'bg-amber-500', archived: 'bg-slate-500' }}/><DistributionChart title="Students by programme" rows={studentsByProgramme} labelKey="programme" color="bg-blue-700"/></div>
    <div className="mt-5 grid gap-5 xl:grid-cols-2"><DateSeriesChart title="User activity events per day" data={report?.user_activity} valueKey="events"/><DateSeriesChart title="Unique active users per day" data={report?.user_activity} valueKey="active_users" color="#0891b2"/><DateSeriesChart title="Document usage events per day" data={documentSeries} valueKey="events" color="#7c3aed"/><DateSeriesChart title="Chatbot questions per day" data={report?.chatbot_usage} valueKey="questions" color="#059669"/></div>
  </>
}

function AuditLogsPage({ token }) {
  const today = new Date().toISOString().slice(0, 10)
  const startDefault = new Date(Date.now() - 29 * 86400000).toISOString().slice(0, 10)
  const [filters, setFilters] = useState({ start_date: startDefault, end_date: today, action_code: '' })
  const [applied, setApplied] = useState(filters)
  const [logs, setLogs] = useState([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [offset, setOffset] = useState(0)
  const limit = 100
  const setFilter = (key) => (event) => setFilters((current) => ({ ...current, [key]: event.target.value }))

  useEffect(() => {
    let active = true
    const query = new URLSearchParams({ ...applied, limit: String(limit), offset: String(offset) })
    if (!applied.action_code) query.delete('action_code')
    setLoading(true); setError('')
    campusApi.get(`/administrators/audit-logs?${query}`, token).then((rows) => { if (active) setLogs(rows) })
      .catch((err) => { if (active) setError(err.message) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [token, applied, offset])

  return <>
    <PageHeading config={{ label: 'University Management Dashboard' }} subtitle="Audit logs"/>
    <Panel title="Filter audit history"><form className="grid gap-3 sm:grid-cols-2 xl:grid-cols-[1fr_1fr_1.5fr_auto] xl:items-end" onSubmit={(event) => { event.preventDefault(); setOffset(0); setApplied({ ...filters }) }}><label className="block"><span className="mb-1 block text-xs font-medium text-slate-600">From</span><input className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm" max={filters.end_date} required type="date" value={filters.start_date} onChange={setFilter('start_date')}/></label><label className="block"><span className="mb-1 block text-xs font-medium text-slate-600">To</span><input className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm" min={filters.start_date} max={today} required type="date" value={filters.end_date} onChange={setFilter('end_date')}/></label><label className="block"><span className="mb-1 block text-xs font-medium text-slate-600">Action prefix</span><input className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm" maxLength={100} placeholder="e.g. account. or document." value={filters.action_code} onChange={setFilter('action_code')}/></label><button className="rounded-xl bg-blue-800 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-900" type="submit">Apply filters</button></form></Panel>
    <div className="mt-5"><Panel title="Recorded actions">{error ? <LoadError message={error} onRetry={() => setApplied({ ...applied })}/> : loading ? <p className="py-8 text-center text-sm text-slate-500" role="status">Loading audit history…</p> : !logs.length ? <EmptyState title="No audit events in this date range."/> : <><div className="divide-y divide-slate-100">{logs.map((log) => <article className="py-4 first:pt-0" key={log.id}><div className="flex flex-wrap justify-between gap-2"><div><p className="font-semibold text-blue-950">{log.action_code.replaceAll('.', ' ')}</p><p className="mt-1 text-sm text-slate-600">{log.entity_type}{log.entity_id ? ` · record ${log.entity_id}` : ''} · actor {log.actor_user_id ?? 'system'}</p></div><time className="text-xs text-slate-500">{new Date(log.created_at).toLocaleString()}</time></div>{log.details && <details className="mt-2 text-xs text-slate-600"><summary className="cursor-pointer font-medium">View event details</summary><pre className="mt-2 overflow-x-auto rounded-lg bg-slate-50 p-3">{JSON.stringify(log.details, null, 2)}</pre></details>}</article>)}</div><div className="mt-4 flex justify-end gap-2"><button className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold disabled:opacity-40" disabled={offset === 0 || loading} onClick={() => setOffset(Math.max(0, offset - limit))} type="button">Previous</button><button className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold disabled:opacity-40" disabled={logs.length < limit || loading} onClick={() => setOffset(offset + limit)} type="button">Next</button></div></>}</Panel></div>
  </>
}

function DepartmentRows({ rows, search, error, retry, loading }) {
  return <ResourceList rows={rows} error={error} loading={loading} retry={retry} search={search} fields={['name', 'department_code', 'description']} emptyTitle="No active departments found." render={(item) => <article className="py-4 first:pt-0" key={item.id}><p className="text-xs font-bold uppercase tracking-wide text-blue-700">{item.department_code}</p><h3 className="mt-1 font-semibold text-blue-950">{item.name}</h3>{item.description && <p className="mt-1 text-sm text-slate-600">{item.description}</p>}</article>}/> 
}

function StudentManagementPage({ token, search, config }) {
  const [programmes, setProgrammes] = useState([])
  const [departments, setDepartments] = useState([])
  const [filters, setFilters] = useState({ programme_id: '', department_id: '', academic_level: '', account_status: '', enrollment_status: '' })
  const [applied, setApplied] = useState(filters)
  const [page, setPage] = useState(0)
  const [result, setResult] = useState({ items: [], total: 0 })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const isUniversityAdmin = config.role === 'system_admin'
  const limit = 25

  useEffect(() => {
    let active = true
    Promise.all([
      campusApi.get('/programmes?limit=250', token).catch(() => []),
      isUniversityAdmin ? campusApi.get('/departments', token).catch(() => []) : Promise.resolve([]),
    ]).then(([programmeRows, departmentRows]) => {
      if (active) { setProgrammes(programmeRows); setDepartments(departmentRows) }
    })
    return () => { active = false }
  }, [token, isUniversityAdmin])

  useEffect(() => {
    let active = true
    const timer = setTimeout(async () => {
      setLoading(true); setError('')
      const params = new URLSearchParams({ limit: String(limit), offset: String(page * limit) })
      if (search.trim()) params.set('q', search.trim())
      for (const [key, value] of Object.entries(applied)) if (value) params.set(key, value)
      try {
        const response = await campusApi.get(`/students?${params}`, token)
        if (active) setResult(response)
      } catch (err) { if (active) setError(err.message) }
      finally { if (active) setLoading(false) }
    }, search ? 250 : 0)
    return () => { active = false; clearTimeout(timer) }
  }, [token, search, applied, page])

  const setFilter = (key) => (event) => setFilters((current) => ({ ...current, [key]: event.target.value }))
  const apply = (event) => { event.preventDefault(); setApplied({ ...filters }); setPage(0) }
  const clear = () => { const empty = { programme_id: '', department_id: '', academic_level: '', account_status: '', enrollment_status: '' }; setFilters(empty); setApplied(empty); setPage(0) }
  const base = `/dashboard/${config.segment}`

  return <>
    <PageHeading config={config} subtitle="Student records"/>
    <Panel title="Search and filter students">
      <form className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3" onSubmit={apply}>
        {isUniversityAdmin && <label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Department</span><select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" value={filters.department_id} onChange={setFilter('department_id')}><option value="">All departments</option>{departments.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>}
        <label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Programme</span><select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" value={filters.programme_id} onChange={setFilter('programme_id')}><option value="">All programmes</option>{programmes.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
        <label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Academic level</span><select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" value={filters.academic_level} onChange={setFilter('academic_level')}><option value="">All levels</option>{[1, 2, 3, 4, 5, 6, 7, 8].map((level) => <option key={level} value={level}>Level {level}</option>)}</select></label>
        <label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Account status</span><select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" value={filters.account_status} onChange={setFilter('account_status')}><option value="">All account statuses</option>{['active', 'pending', 'suspended', 'disabled'].map((status) => <option key={status} value={status}>{status[0].toUpperCase() + status.slice(1)}</option>)}</select></label>
        <label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Enrollment status</span><select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" value={filters.enrollment_status} onChange={setFilter('enrollment_status')}><option value="">All enrollment statuses</option>{['applicant', 'active', 'deferred', 'graduated', 'withdrawn'].map((status) => <option key={status} value={status}>{status[0].toUpperCase() + status.slice(1)}</option>)}</select></label>
        <div className="flex items-end gap-2"><button className="rounded-xl bg-blue-800 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-900" type="submit">Apply filters</button><button className="rounded-xl border border-slate-300 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50" onClick={clear} type="button">Clear</button></div>
      </form>
    </Panel>
    <div className="mt-5"><Panel title={`Students · ${result.total}`}>
      {error ? <LoadError message={error} onRetry={() => setPage((value) => value)}/> : loading ? <p role="status" className="py-8 text-center text-sm text-slate-500">Loading student records…</p> : !result.items.length ? <EmptyState title="No students match these filters." detail="Try changing the search or filter values."/> : <>
        <div className="overflow-x-auto"><table className="w-full min-w-[900px] border-collapse text-left text-sm"><thead><tr className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500"><th className="pb-3 pr-4 font-semibold">Student</th><th className="pb-3 pr-4 font-semibold">Student ID</th><th className="pb-3 pr-4 font-semibold">Programme</th><th className="pb-3 pr-4 font-semibold">Department</th><th className="pb-3 pr-4 font-semibold">Level</th><th className="pb-3 pr-4 font-semibold">Account</th><th className="pb-3 font-semibold">Record</th></tr></thead><tbody className="divide-y divide-slate-100">{result.items.map((item) => <tr className="align-top" key={item.user_id}><td className="py-4 pr-4"><p className="font-semibold text-blue-950">{item.first_name} {item.last_name}</p><p className="mt-1 text-xs text-slate-500">{item.email}</p></td><td className="py-4 pr-4 font-medium text-slate-700">{item.student_number}</td><td className="py-4 pr-4 text-slate-700">{item.programme_name || 'Unassigned'}</td><td className="py-4 pr-4 text-slate-700">{item.department_name || '—'}</td><td className="py-4 pr-4 text-slate-700">{item.current_level ? `Level ${item.current_level}` : '—'}</td><td className="py-4 pr-4"><span className={`rounded-full px-2.5 py-1 text-xs font-semibold capitalize ${item.account_status === 'active' ? 'bg-emerald-50 text-emerald-800' : item.account_status === 'suspended' ? 'bg-rose-50 text-rose-800' : 'bg-amber-50 text-amber-800'}`}>{item.account_status}</span></td><td className="py-4"><Link className="font-semibold text-blue-800 hover:underline" to={`${base}/students/${item.user_id}`}>View record</Link></td></tr>)}</tbody></table></div>
        <div className="mt-5 flex items-center justify-between border-t border-slate-100 pt-4 text-sm"><p className="text-slate-500">Showing {result.total ? page * limit + 1 : 0}–{Math.min((page + 1) * limit, result.total)} of {result.total}</p><div className="flex gap-2"><button className="rounded-lg border border-slate-300 px-3 py-2 font-medium text-slate-700 disabled:opacity-40" disabled={page === 0} onClick={() => setPage((value) => value - 1)} type="button">Previous</button><button className="rounded-lg border border-slate-300 px-3 py-2 font-medium text-slate-700 disabled:opacity-40" disabled={(page + 1) * limit >= result.total} onClick={() => setPage((value) => value + 1)} type="button">Next</button></div></div>
      </>}
    </Panel></div>
  </>
}

function StudentRecordPage({ token, config, userId }) {
  const [record, setRecord] = useState(null)
  const [programmes, setProgrammes] = useState([])
  const [form, setForm] = useState(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const base = `/dashboard/${config.segment}`

  useEffect(() => {
    let active = true
    Promise.all([
      campusApi.get(`/students/${userId}`, token),
      campusApi.get('/programmes?limit=250', token).catch(() => []),
    ]).then(([student, programmeRows]) => {
      if (!active) return
      setRecord(student); setProgrammes(programmeRows)
      setForm({ student_number: student.student_number, programme_id: student.programme_id || '', current_level: student.current_level || '', enrollment_status: student.enrollment_status, account_status: student.account_status })
    }).catch((err) => { if (active) setError(err.message) }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [token, userId])

  const set = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }))
  const submit = async (event) => {
    event.preventDefault(); setBusy(true); setError(''); setMessage('')
    const body = {
      student_number: form.student_number,
      programme_id: form.programme_id ? Number(form.programme_id) : null,
      current_level: form.current_level ? Number(form.current_level) : null,
      enrollment_status: form.enrollment_status,
      account_status: form.account_status,
    }
    try {
      const updated = await campusApi.patch(`/students/${userId}`, body, token)
      setRecord(updated)
      setForm({ student_number: updated.student_number, programme_id: updated.programme_id || '', current_level: updated.current_level || '', enrollment_status: updated.enrollment_status, account_status: updated.account_status })
      setMessage('Student record saved.')
    } catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }

  const scopedProgrammes = config.role === 'department_admin' && record
    ? programmes.filter((programme) => programme.department_id === record.department_id)
    : programmes
  if (loading) return <p role="status" className="py-12 text-center text-sm text-slate-500">Loading student record…</p>
  if (error && !record) return <><PageHeading config={config} subtitle="Student record"/><LoadError message={error} onRetry={() => window.location.reload()}/></>
  if (!record || !form) return <EmptyState title="Student record unavailable."/>

  return <>
    <PageHeading config={config} subtitle="Student record"/>
    <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-blue-100 bg-blue-50 p-5"><div><p className="text-xs font-semibold uppercase tracking-wide text-blue-700">{record.student_number}</p><h2 className="mt-1 text-xl font-semibold text-blue-950">{record.first_name} {record.last_name}</h2><p className="mt-1 text-sm text-slate-600">{record.email}</p></div><Link className="rounded-lg border border-blue-200 bg-white px-3 py-2 text-sm font-semibold text-blue-800 hover:bg-blue-100" to={`${base}/students`}>Back to student search</Link></div>
    {error && <p className="mb-4 rounded-xl bg-rose-50 p-3 text-sm text-rose-800" role="alert">{error}</p>}{message && <p className="mb-4 rounded-xl bg-emerald-50 p-3 text-sm text-emerald-800" role="status">{message}</p>}
    <div className="grid gap-5 xl:grid-cols-[0.8fr_1.2fr]">
      <Panel title="Current academic information"><dl className="grid grid-cols-2 gap-4 text-sm"><div><dt className="text-slate-500">Programme</dt><dd className="mt-1 font-semibold text-blue-950">{record.programme_name || 'Unassigned'}</dd></div><div><dt className="text-slate-500">Department</dt><dd className="mt-1 font-semibold text-blue-950">{record.department_name || 'Unassigned'}</dd></div><div><dt className="text-slate-500">Academic level</dt><dd className="mt-1 font-semibold text-blue-950">{record.current_level ? `Level ${record.current_level}` : 'Not set'}</dd></div><div><dt className="text-slate-500">Enrollment</dt><dd className="mt-1 font-semibold capitalize text-blue-950">{record.enrollment_status}</dd></div><div><dt className="text-slate-500">Phone verification</dt><dd className="mt-1 font-semibold text-blue-950">{record.phone_verified_at ? 'Verified' : 'Not verified'}</dd></div><div><dt className="text-slate-500">Account status</dt><dd className="mt-1 font-semibold capitalize text-blue-950">{record.account_status}</dd></div></dl></Panel>
      <Panel title="Update authorized student details"><form className="grid gap-4 sm:grid-cols-2" onSubmit={submit}>
        <label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Student ID</span><input className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm focus:border-blue-600 focus:outline-none" maxLength={40} minLength={3} pattern="[A-Za-z0-9/-]+" required value={form.student_number} onChange={set('student_number')}/></label>
        <label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Programme</span><select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" value={form.programme_id} onChange={set('programme_id')}><option value="">Unassigned</option>{scopedProgrammes.map((programme) => <option key={programme.id} value={programme.id}>{programme.name}</option>)}</select></label>
        <label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Academic level</span><select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" value={form.current_level} onChange={set('current_level')}><option value="">Not set</option>{[1, 2, 3, 4, 5, 6, 7, 8].map((level) => <option key={level} value={level}>Level {level}</option>)}</select></label>
        <label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Enrollment status</span><select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" value={form.enrollment_status} onChange={set('enrollment_status')}>{['applicant', 'active', 'deferred', 'graduated', 'withdrawn'].map((status) => <option key={status} value={status}>{status[0].toUpperCase() + status.slice(1)}</option>)}</select></label>
        <label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Account status</span><select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" value={form.account_status} onChange={set('account_status')}>{['pending', 'active', 'suspended', 'disabled'].map((status) => <option key={status} value={status}>{status[0].toUpperCase() + status.slice(1)}</option>)}</select></label>
        <div className="flex items-end"><button className="rounded-xl bg-blue-800 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-900 disabled:opacity-60" disabled={busy} type="submit">{busy ? 'Saving…' : 'Save student record'}</button></div>
      </form></Panel>
    </div>
  </>
}

function StudentSelfProfile({ profile, token, refresh }) {
  const [form, setForm] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  useEffect(() => { if (profile && !profile.error) setForm({ first_name: profile.first_name, last_name: profile.last_name, phone: profile.phone || '' }) }, [profile])
  const set = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }))
  const submit = async (event) => {
    event.preventDefault(); setBusy(true); setError(''); setMessage('')
    try { await campusApi.patch('/students/me', { ...form, phone: form.phone || null }, token); await refresh(); setMessage('Profile updated.') }
    catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  if (profile?.error) return <LoadError message={profile.error} onRetry={refresh}/>
  if (!profile || !form) return <p role="status" className="py-8 text-sm text-slate-500">Loading your student profile…</p>
  return <div className="grid gap-5 xl:grid-cols-2"><Panel title="Academic profile"><dl className="grid grid-cols-2 gap-4 text-sm"><div><dt className="text-slate-500">Student ID</dt><dd className="mt-1 font-semibold text-blue-950">{profile.student_number}</dd></div><div><dt className="text-slate-500">Account status</dt><dd className="mt-1 font-semibold capitalize text-blue-950">{profile.account_status}</dd></div><div><dt className="text-slate-500">Programme</dt><dd className="mt-1 font-semibold text-blue-950">{profile.programme_name || profile.programme_interest || 'Pending confirmation'}</dd>{!profile.programme_name && profile.programme_interest && <p className="mt-1 text-xs text-slate-500">Interest awaiting STU confirmation</p>}</div><div><dt className="text-slate-500">Programme code</dt><dd className="mt-1 font-semibold text-blue-950">{profile.programme_code || '—'}</dd></div><div><dt className="text-slate-500">Department</dt><dd className="mt-1 font-semibold text-blue-950">{profile.department_name || '—'}</dd></div><div><dt className="text-slate-500">Academic level</dt><dd className="mt-1 font-semibold text-blue-950">{profile.current_level ? `Level ${profile.current_level}` : '—'}</dd></div><div><dt className="text-slate-500">Enrollment status</dt><dd className="mt-1 font-semibold capitalize text-blue-950">{profile.enrollment_status}</dd></div><div><dt className="text-slate-500">Email</dt><dd className="mt-1 break-all font-semibold text-blue-950">{profile.email}</dd></div></dl></Panel>
    <Panel title="Personal details"><p className="mb-4 text-sm leading-6 text-slate-600">You can update your name and phone number. Student ID, programme, and academic level are managed by authorized university staff.</p>{error && <p className="mb-3 rounded-lg bg-rose-50 p-3 text-sm text-rose-800" role="alert">{error}</p>}{message && <p className="mb-3 rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800" role="status">{message}</p>}<form className="space-y-4" onSubmit={submit}><label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">First name</span><input className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm" maxLength={100} minLength={1} required value={form.first_name} onChange={set('first_name')}/></label><label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Last name</span><input className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm" maxLength={100} minLength={1} required value={form.last_name} onChange={set('last_name')}/></label><label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Phone (optional)</span><input className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm" maxLength={32} type="tel" value={form.phone} onChange={set('phone')}/></label><button className="rounded-xl bg-blue-800 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-900 disabled:opacity-60" disabled={busy} type="submit">{busy ? 'Saving…' : 'Save personal details'}</button></form></Panel></div>
}

function StudentStats({ data, loading, refresh }) {
  const stats = data.student_stats
  if (loading && !stats) return <LoadingCards/>
  if (stats?.error) return <LoadError message={stats.error} onRetry={refresh}/>
  if (!stats) return <EmptyState title="Student statistics are unavailable."/>
  return <><div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"><MetricCard label="Total students" value={stats.total}/><MetricCard label="Active accounts" value={stats.active}/><MetricCard label="Pending accounts" value={stats.pending}/><MetricCard label="Suspended accounts" value={stats.suspended}/></div><div className="mt-5"><Panel title="Students by programme">{stats.by_programme.length ? <div className="divide-y divide-slate-100">{stats.by_programme.map((item) => <div className="flex items-center justify-between gap-4 py-3 first:pt-0" key={item.programme_id ?? 'unassigned'}><p className="font-medium text-blue-950">{item.programme_name}</p><span className="rounded-full bg-blue-50 px-3 py-1 text-sm font-semibold text-blue-800">{item.student_count}</span></div>)}</div> : <EmptyState title="No programme counts are available."/>}</Panel></div></>
}

function localDateTimeValue(date) {
  const adjusted = new Date(date.getTime() - date.getTimezoneOffset() * 60000)
  return adjusted.toISOString().slice(0, 16)
}

function StudentAppointments({ token, rows, loading, error, refresh, search }) {
  const [lecturers, setLecturers] = useState([])
  const [lecturerLoading, setLecturerLoading] = useState(true)
  const [form, setForm] = useState(() => {
    const start = new Date(Date.now() + 24 * 60 * 60 * 1000)
    const end = new Date(start.getTime() + 30 * 60 * 1000)
    return { staff_user_id: '', subject: '', student_note: '', scheduled_start: localDateTimeValue(start), scheduled_end: localDateTimeValue(end) }
  })
  const [busy, setBusy] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
  const [message, setMessage] = useState('')
  const loadLecturers = async () => {
    setLecturerLoading(true)
    setErrorMessage('')
    try { setLecturers(await campusApi.get('/lecturers/directory?limit=200', token)) }
    catch (err) { setErrorMessage(err.message) }
    finally { setLecturerLoading(false) }
  }
  useEffect(() => {
    let active = true
    campusApi.get('/lecturers/directory?limit=200', token).then((items) => { if (active) setLecturers(items) }).catch((err) => { if (active) setErrorMessage(err.message) }).finally(() => { if (active) setLecturerLoading(false) })
    return () => { active = false }
  }, [token])
  const change = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }))
  const submit = async (event) => {
    event.preventDefault(); setBusy(true); setErrorMessage(''); setMessage('')
    try {
      await campusApi.post('/appointments', {
        staff_user_id: Number(form.staff_user_id), subject: form.subject, student_note: form.student_note || null,
        scheduled_start: new Date(form.scheduled_start).toISOString(), scheduled_end: new Date(form.scheduled_end).toISOString(),
      }, token)
      setMessage('Appointment request sent to the lecturer.')
      setForm((current) => ({ ...current, subject: '', student_note: '' }))
      refresh()
    } catch (err) { setErrorMessage(err.message) }
    finally { setBusy(false) }
  }
  return <>
    <PageHeading config={{ label: 'Student Dashboard' }} subtitle="Appointments and lecturer messages"/>
    {errorMessage && <p className="mb-4 rounded-xl bg-rose-50 p-3 text-sm text-rose-800" role="alert">{errorMessage}</p>}{message && <p className="mb-4 rounded-xl bg-emerald-50 p-3 text-sm text-emerald-800" role="status">{message}</p>}
    <Panel title="Request a lecturer appointment">{!lecturerLoading && !lecturers.length && !errorMessage && <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900"><p>No approved lecturers are available yet. A system administrator must approve lecturer accounts before students can request appointments.</p><button className="shrink-0 font-semibold underline" onClick={loadLecturers} type="button">Refresh lecturer list</button></div>}<form className="grid gap-4 sm:grid-cols-2" onSubmit={submit}><label className="block sm:col-span-2"><span className="mb-2 block text-sm font-medium text-slate-700">Lecturer</span><select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" disabled={lecturerLoading || !lecturers.length} required value={form.staff_user_id} onChange={change('staff_user_id')}><option value="">{lecturerLoading ? 'Loading lecturers…' : lecturers.length ? 'Choose a lecturer' : 'No approved lecturers available'}</option>{lecturers.map((lecturer) => <option key={lecturer.user_id} value={lecturer.user_id}>{lecturer.first_name} {lecturer.last_name} · {lecturer.job_title || 'Lecturer'} · {lecturer.department_name} · Staff ID {lecturer.staff_number}</option>)}</select></label><label className="block sm:col-span-2"><span className="mb-2 block text-sm font-medium text-slate-700">Appointment purpose</span><input className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm" maxLength={180} minLength={2} required value={form.subject} onChange={change('subject')}/></label><label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Start time</span><input className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm" min={localDateTimeValue(new Date())} required type="datetime-local" value={form.scheduled_start} onChange={change('scheduled_start')}/></label><label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">End time</span><input className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm" min={form.scheduled_start} required type="datetime-local" value={form.scheduled_end} onChange={change('scheduled_end')}/></label><label className="block sm:col-span-2"><span className="mb-2 block text-sm font-medium text-slate-700">Message (optional)</span><textarea className="min-h-24 w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm" maxLength={5000} value={form.student_note} onChange={change('student_note')}/></label><div className="sm:col-span-2"><button className="rounded-xl bg-blue-800 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60" disabled={busy || lecturerLoading || !lecturers.length} type="submit">{busy ? 'Sending…' : 'Send appointment request'}</button></div></form></Panel>
    <div className="mt-5"><Panel title="Your appointment conversations"><AppointmentsRows rows={rows} error={error} loading={loading} retry={refresh} search={search} token={token} canManage={false}/></Panel></div>
  </>
}

const emptyAcademicForm = {
  departments: { department_code: '', name: '', description: '' },
  programmes: { department_id: '', programme_code: '', name: '', award_level: '', duration_years: '' },
  courses: { department_id: '', programme_id: '', course_code: '', title: '', description: '', credit_units: '' },
  lecturers: { user_id: '', staff_number: '', department_id: '', job_title: '', employment_status: 'active' },
}

function AnnouncementManager({ token, config, refreshKey = 0, showComposer = false, onUpdated = () => {} }) {
  const [items, setItems] = useState([])
  const [departments, setDepartments] = useState([])
  const [editing, setEditing] = useState(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const canPublish = config.role === 'system_admin'
  const [composer, setComposer] = useState({ title: '', body: '', department_id: '', audience_scope: 'authenticated', announcement_type: 'general' })
  const scopes = config.role === 'department_admin'
    ? ['department', 'students', 'lecturers', 'student', 'lecturer', 'department_admin']
    : ['public', 'authenticated', 'department', 'students', 'lecturers', 'student', 'lecturer', 'department_admin', 'student_support_officer', 'system_admin']
  const reload = async () => {
    setLoading(true); setError('')
    try { setItems(await campusApi.get('/announcements/manage', token)) }
    catch (err) { setError(err.message) }
    finally { setLoading(false) }
  }
  useEffect(() => { reload() }, [token, refreshKey])
  useEffect(() => {
    if (showComposer) campusApi.get('/departments?limit=250', token).then(setDepartments).catch(() => setDepartments([]))
  }, [token, showComposer])
  const startEdit = (item) => {
    setEditing({ id: item.id, department_id: item.department_id, title: item.title, body: item.body, audience_scope: item.audience_scope, announcement_type: item.announcement_type || 'general', announcement_status: item.announcement_status })
    setError(''); setNotice('')
  }
  const save = async (event) => {
    event.preventDefault(); setBusy(true); setError(''); setNotice('')
    try {
      const { id, ...body } = editing
      await campusApi.patch(`/announcements/${id}`, body, token)
      setEditing(null); setNotice('Announcement updated.'); await reload(); onUpdated()
    } catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  const action = async (item, kind) => {
    setBusy(true); setError(''); setNotice('')
    try {
      if (kind === 'publish') await campusApi.post(`/announcements/${item.id}/publish`, undefined, token)
      else await campusApi.delete(`/announcements/${item.id}`, token)
      setNotice(kind === 'publish' ? 'Announcement published and notifications sent.' : 'Announcement archived.')
      await reload(); onUpdated()
    } catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  const create = async (event) => {
    event.preventDefault(); setBusy(true); setError(''); setNotice('')
    try {
      const created = await campusApi.post('/announcements', { ...composer, department_id: composer.department_id ? Number(composer.department_id) : null }, token)
      if (canPublish) {
        await campusApi.post(`/announcements/${created.id}/publish`, undefined, token)
        setNotice('Announcement published and notifications sent.')
      } else {
        setNotice('Announcement draft saved for a system administrator to publish.')
      }
      setComposer((current) => ({ ...current, title: '', body: '' })); await reload(); onUpdated()
    } catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  return <div className="mt-5 space-y-5">{showComposer && <Panel title={canPublish ? 'Create announcement' : 'Submit announcement draft'}><form className="grid gap-3 sm:grid-cols-2" onSubmit={create}><label className="block"><span className="mb-1 block text-xs font-medium text-slate-600">Audience</span><select className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm" value={composer.audience_scope} onChange={(event) => setComposer((current) => ({ ...current, audience_scope: event.target.value }))}>{scopes.map((scope) => <option key={scope} value={scope}>{scope.replaceAll('_', ' ')}</option>)}</select></label><label className="block"><span className="mb-1 block text-xs font-medium text-slate-600">Department (optional)</span><select className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm" required={composer.audience_scope === 'department'} value={composer.department_id} onChange={(event) => setComposer((current) => ({ ...current, department_id: event.target.value }))}><option value="">All departments</option>{departments.map((department) => <option key={department.id} value={department.id}>{department.name}</option>)}</select></label><label className="block"><span className="mb-1 block text-xs font-medium text-slate-600">Type</span><select className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm" value={composer.announcement_type} onChange={(event) => setComposer((current) => ({ ...current, announcement_type: event.target.value }))}><option value="general">General announcement</option><option value="academic_reminder">Academic reminder</option></select></label><label className="block sm:col-span-2"><span className="mb-1 block text-xs font-medium text-slate-600">Title</span><input className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" minLength={2} maxLength={255} required value={composer.title} onChange={(event) => setComposer((current) => ({ ...current, title: event.target.value }))}/></label><label className="block sm:col-span-2"><span className="mb-1 block text-xs font-medium text-slate-600">Message</span><textarea className="min-h-24 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" maxLength={100000} required value={composer.body} onChange={(event) => setComposer((current) => ({ ...current, body: event.target.value }))}/></label><div className="sm:col-span-2"><button className="rounded-lg bg-blue-800 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60" disabled={busy} type="submit">{busy ? (canPublish ? 'Publishing…' : 'Saving draft…') : (canPublish ? 'Publish announcement' : 'Submit draft for administrator review')}</button></div></form></Panel>}
    <Panel title="Manage announcements"><p className="mb-4 text-sm text-slate-600">{canPublish ? 'Review drafts, publish announcements, edit published items, or archive announcements.' : 'Submit drafts for administrator review and manage your department drafts.'}</p>{error && <p className="mb-3 rounded-xl bg-rose-50 p-3 text-sm text-rose-800" role="alert">{error}</p>}{notice && <p className="mb-3 rounded-xl bg-emerald-50 p-3 text-sm text-emerald-800" role="status">{notice}</p>}{loading ? <p role="status" className="py-4 text-sm text-slate-500">Loading announcements…</p> : !items.length ? <EmptyState title="No announcements to manage."/> : <div className="divide-y divide-slate-100">{items.map((item) => <article className="py-4 first:pt-0" key={item.id}><div className="flex flex-wrap items-start justify-between gap-3"><div><h3 className="font-semibold text-blue-950">{item.title}</h3><p className="mt-1 text-xs text-slate-500">{item.announcement_status} · {item.audience_scope}{item.department_id ? ` · department ${item.department_id}` : ''} · {item.announcement_type === 'academic_reminder' ? 'Academic reminder' : 'General'}</p></div><div className="flex flex-wrap gap-2">{canPublish && item.announcement_status === 'draft' && <button className="rounded-lg bg-blue-800 px-3 py-2 text-xs font-semibold text-white disabled:opacity-60" disabled={busy} onClick={() => action(item, 'publish')} type="button">Publish</button>}{item.announcement_status !== 'archived' && (canPublish || item.announcement_status === 'draft') && <button className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700" disabled={busy} onClick={() => startEdit(item)} type="button">Edit</button>}{item.announcement_status !== 'archived' && <button className="rounded-lg border border-rose-200 px-3 py-2 text-xs font-semibold text-rose-700" disabled={busy} onClick={() => action(item, 'archive')} type="button">Archive</button>}</div></div>{editing?.id === item.id && <form className="mt-4 grid gap-3 border-t border-slate-100 pt-4 sm:grid-cols-2" onSubmit={save}><label className="block"><span className="mb-1 block text-xs font-medium text-slate-600">Title</span><input className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" maxLength={255} minLength={2} required value={editing.title} onChange={(event) => setEditing((current) => ({ ...current, title: event.target.value }))}/></label><label className="block"><span className="mb-1 block text-xs font-medium text-slate-600">Audience</span><select disabled={editing.announcement_status === 'published'} className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm disabled:bg-slate-100" value={editing.audience_scope} onChange={(event) => setEditing((current) => ({ ...current, audience_scope: event.target.value }))}>{scopes.map((scope) => <option key={scope} value={scope}>{scope.replaceAll('_', ' ')}</option>)}</select></label><label className="block sm:col-span-2"><span className="mb-1 block text-xs font-medium text-slate-600">Announcement</span><textarea className="min-h-24 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" maxLength={100000} required value={editing.body} onChange={(event) => setEditing((current) => ({ ...current, body: event.target.value }))}/></label><label className="block"><span className="mb-1 block text-xs font-medium text-slate-600">Type</span><select className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm" value={editing.announcement_type} onChange={(event) => setEditing((current) => ({ ...current, announcement_type: event.target.value }))}><option value="general">General</option><option value="academic_reminder">Academic reminder</option></select></label><div className="flex items-end gap-2"><button className="rounded-lg bg-blue-800 px-3 py-2 text-xs font-semibold text-white disabled:opacity-60" disabled={busy} type="submit">Save changes</button><button className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold" onClick={() => setEditing(null)} type="button">Cancel</button></div></form>}</article>)}</div>}</Panel></div>
}

function AcademicManagement({ token, config }) {
  const tabs = ['departments', 'programmes', 'courses', 'lecturers']
  const [tab, setTab] = useState('departments')
  const [records, setRecords] = useState({ departments: [], programmes: [], courses: [], lecturers: [], users: [] })
  const [form, setForm] = useState(emptyAcademicForm.departments)
  const [editingId, setEditingId] = useState('')
  const [headDepartment, setHeadDepartment] = useState('')
  const [headUser, setHeadUser] = useState('')
  const [announcement, setAnnouncement] = useState({ department_id: '', title: '', body: '', audience_scope: 'department', announcement_type: 'general' })
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)
  const isSystemAdmin = config.role === 'system_admin'

  useEffect(() => {
    let active = true
    setLoading(true); setError('')
    Promise.all([
      campusApi.get('/departments?include_inactive=true', token),
      campusApi.get('/programmes?include_inactive=true&limit=250', token),
      campusApi.get('/courses?include_inactive=true&limit=250', token),
      campusApi.get('/lecturers?limit=250', token),
      isSystemAdmin ? campusApi.get('/administrators/users?limit=250', token) : Promise.resolve([]),
    ]).then(([departments, programmes, courses, lecturers, users]) => {
      if (active) {
        setRecords({ departments, programmes, courses, lecturers, users })
        if (!headDepartment && departments.length) {
          setHeadDepartment(String(departments[0].id))
          setHeadUser(departments[0].head_user_id ? String(departments[0].head_user_id) : '')
        }
      }
    }).catch((err) => { if (active) setError(err.message) }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [token, refreshKey, isSystemAdmin])

  const selectedRecords = records[tab]
  const idOf = (record) => record.id ?? record.user_id
  const labelOf = (record) => tab === 'departments' ? `${record.department_code} · ${record.name}` : tab === 'programmes' ? `${record.programme_code} · ${record.name}` : tab === 'courses' ? `${record.course_code} · ${record.title}` : `${record.staff_number} · ${record.user?.first_name || ''} ${record.user?.last_name || ''}`
  const startNew = () => { setEditingId(''); setForm(emptyAcademicForm[tab]); setError(''); setMessage('') }
  const selectRecord = (event) => {
    const record = selectedRecords.find((item) => String(idOf(item)) === event.target.value)
    if (!record) return startNew()
    setEditingId(String(idOf(record)))
    const normalized = tab === 'departments'
      ? { department_code: record.department_code, name: record.name, description: record.description || '', is_active: record.is_active }
      : tab === 'programmes'
        ? { department_id: String(record.department_id), programme_code: record.programme_code, name: record.name, award_level: record.award_level || '', duration_years: record.duration_years || '', is_active: record.is_active }
        : tab === 'courses'
          ? { department_id: String(record.department_id), programme_id: record.programme_id ? String(record.programme_id) : '', course_code: record.course_code, title: record.title, description: record.description || '', credit_units: record.credit_units ?? '', is_active: record.is_active }
          : { staff_number: record.staff_number, department_id: String(record.department_id), job_title: record.job_title || '', employment_status: record.employment_status }
    setForm(normalized); setError(''); setMessage('')
  }
  const change = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }))
  const submit = async (event) => {
    event.preventDefault(); setBusy(true); setError(''); setMessage('')
    let path = `/${tab}`
    let body = { ...form }
    if (tab === 'departments') {
      if (editingId) path += `/${editingId}`
      if (body.is_active === undefined) delete body.is_active
      else body.is_active = body.is_active === true || body.is_active === 'true'
    } else if (tab === 'programmes') {
      if (editingId) path += `/${editingId}`
      body = { ...body, department_id: Number(body.department_id), duration_years: body.duration_years ? Number(body.duration_years) : null, award_level: body.award_level || null }
      if (editingId) body.is_active = body.is_active === true || body.is_active === 'true'
    } else if (tab === 'courses') {
      if (editingId) path += `/${editingId}`
      body = { ...body, department_id: Number(body.department_id), programme_id: body.programme_id ? Number(body.programme_id) : null, credit_units: body.credit_units ? Number(body.credit_units) : null, description: body.description || null }
      if (editingId) body.is_active = body.is_active === true || body.is_active === 'true'
    } else {
      if (editingId) path += `/${editingId}`
      else body.user_id = Number(body.user_id)
      body.department_id = Number(body.department_id)
      body.job_title = body.job_title || null
      if (!editingId) delete body.employment_status
    }
    try {
      if (editingId) await campusApi.patch(path, body, token)
      else await campusApi.post(path, body, token)
      setMessage(`${tab.slice(0, -1)} ${editingId ? 'updated' : 'created'}.`)
      setEditingId(''); setForm(emptyAcademicForm[tab]); setRefreshKey((value) => value + 1)
    } catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  const assignHead = async (event) => {
    event.preventDefault(); setError(''); setMessage('')
    try {
      await campusApi.patch(`/departments/${headDepartment}`, { head_user_id: headUser ? Number(headUser) : null }, token)
      setMessage('Department head assignment saved.'); setRefreshKey((value) => value + 1)
    } catch (err) { setError(err.message) }
  }
  const publishAnnouncement = async (event) => {
    event.preventDefault(); setError(''); setMessage(''); setBusy(true)
    try {
      const created = await campusApi.post('/announcements', {
        department_id: announcement.department_id ? Number(announcement.department_id) : null,
        title: announcement.title, body: announcement.body, audience_scope: announcement.audience_scope,
        announcement_type: announcement.announcement_type,
      }, token)
      if (!isSystemAdmin) {
        setMessage(`Announcement draft ${created.id} was saved for a system administrator to publish.`)
        setAnnouncement((current) => ({ ...current, title: '', body: '' }))
        setRefreshKey((value) => value + 1)
      } else try {
        await campusApi.post(`/announcements/${created.id}/publish`, undefined, token)
        setMessage('Academic announcement published.')
        setAnnouncement((current) => ({ ...current, title: '', body: '' }))
        setRefreshKey((value) => value + 1)
      } catch (publishError) {
        setMessage(`Announcement draft ${created.id} was saved but could not be published: ${publishError.message}`)
      }
    } catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  const field = (label, key, options = {}) => <label className="block" key={key}><span className="mb-2 block text-sm font-medium text-slate-700">{label}</span>{options.select ? <select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" required={options.required !== false} value={form[key] ?? ''} onChange={change(key)}><option value="">{options.placeholder || `Choose ${label.toLowerCase()}`}</option>{options.select.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}</select> : <input className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm" type={options.type || 'text'} min={options.min} max={options.max} maxLength={options.maxLength} required={options.required !== false} value={form[key] ?? ''} onChange={change(key)}/>}</label>

  if (loading) return <p role="status" className="py-10 text-center text-sm text-slate-500">Loading academic records…</p>
  return <>
    <PageHeading config={config} subtitle="Academic management"/>
    {error && <p className="mb-4 rounded-xl bg-rose-50 p-3 text-sm text-rose-800" role="alert">{error}</p>}{message && <p className="mb-4 rounded-xl bg-emerald-50 p-3 text-sm text-emerald-800" role="status">{message}</p>}
    <div className="mb-5 flex flex-wrap gap-2">{tabs.map((item) => <button className={`rounded-xl px-4 py-2 text-sm font-semibold capitalize ${tab === item ? 'bg-blue-800 text-white' : 'border border-slate-300 bg-white text-slate-700'}`} key={item} onClick={() => { setTab(item); setForm(emptyAcademicForm[item]); setEditingId(''); setError(''); setMessage('') }} type="button">{item}</button>)}</div>
    <div className="grid gap-5 xl:grid-cols-[0.8fr_1.2fr]">
      <Panel title={`Existing ${tab}`} action={(tab !== 'lecturers' && tab !== 'departments' || isSystemAdmin) && <button className="text-sm font-semibold text-blue-800" onClick={startNew} type="button">New record</button>}>
        {!selectedRecords.length ? <EmptyState title={`No ${tab} records found.`}/> : <div className="max-h-[28rem] space-y-2 overflow-y-auto">{selectedRecords.map((record) => <button className={`block w-full rounded-xl border px-4 py-3 text-left text-sm ${String(idOf(record)) === editingId ? 'border-blue-400 bg-blue-50' : 'border-slate-200 hover:bg-slate-50'}`} key={idOf(record)} onClick={() => selectRecord({ target: { value: String(idOf(record)) } })} type="button"><span className="font-semibold text-blue-950">{labelOf(record)}</span><span className="mt-2 block"><StatusBadge status={tab === 'lecturers' ? record.employment_status : record.is_active === false ? 'inactive' : 'active'}/></span></button>)}</div>}
      </Panel>
      <Panel title={`${editingId ? 'Edit' : 'Create'} ${tab.slice(0, -1)}`}>
        {!isSystemAdmin && !editingId && ['lecturers', 'departments'].includes(tab) ? <p className="text-sm leading-6 text-slate-600">{tab === 'lecturers' ? 'New lecturer profiles and staff-role assignments are handled by a system administrator. Select a lecturer record to edit authorized department details.' : 'Department records are created by a system administrator. Select your department to edit its details.'}</p> : <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit}>
          {tab === 'departments' && <>{field('Department code', 'department_code', { maxLength: 32 })}{field('Department name', 'name', { maxLength: 160 })}{field('Description', 'description', { required: false, maxLength: 500 })}{editingId && field('Status', 'is_active', { select: [{ value: 'true', label: 'Active' }, { value: 'false', label: 'Inactive' }], required: false })}</>}
          {tab === 'programmes' && <>{field('Department', 'department_id', { select: records.departments.filter((item) => item.is_active).map((item) => ({ value: item.id, label: item.name })) })}{field('Programme code', 'programme_code', { maxLength: 40 })}{field('Programme name', 'name', { maxLength: 180 })}{field('Award level', 'award_level', { required: false, maxLength: 80 })}{field('Duration (years)', 'duration_years', { type: 'number', min: 1, max: 12, required: false })}</>}
          {tab === 'courses' && <>{field('Department', 'department_id', { select: records.departments.filter((item) => item.is_active).map((item) => ({ value: item.id, label: item.name })) })}{field('Programme', 'programme_id', { required: false, select: records.programmes.filter((item) => item.is_active).map((item) => ({ value: item.id, label: item.name })) })}{field('Course code', 'course_code', { maxLength: 40 })}{field('Course name', 'title', { maxLength: 180 })}{field('Credit hours', 'credit_units', { type: 'number', min: 0.5, max: 99.9, required: false })}{field('Description', 'description', { required: false, maxLength: 2000 })}</>}
          {tab === 'lecturers' && <>{!editingId && field('Existing account', 'user_id', { select: records.users.filter((account) => account.account_status === 'active' && !account.staff_number).map((account) => ({ value: account.id, label: `${account.first_name} ${account.last_name} · ${account.email}${account.roles?.some((role) => role.role_code === 'lecturer') ? ' · lecturer profile missing' : ''}` })) })}{field('Staff ID', 'staff_number', { maxLength: 40 })}{field('Department', 'department_id', { select: records.departments.filter((item) => item.is_active).map((item) => ({ value: item.id, label: item.name })) })}{field('Job title', 'job_title', { required: false, maxLength: 120 })}{editingId && field('Employment status', 'employment_status', { select: ['active', 'on_leave', 'inactive'].map((item) => ({ value: item, label: item.replace('_', ' ') })) })}</>}
          {editingId && tab !== 'lecturers' && <label className="flex items-center gap-2 text-sm text-slate-600"><input checked={form.is_active !== false && form.is_active !== 'false'} onChange={(event) => setForm((current) => ({ ...current, is_active: event.target.checked }))} type="checkbox"/>Active record</label>}
          <div className="flex items-end gap-2"><button className="rounded-xl bg-blue-800 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60" disabled={busy} type="submit">{busy ? 'Saving…' : editingId ? 'Save changes' : 'Create record'}</button>{editingId && <button className="rounded-xl border border-slate-300 px-4 py-2.5 text-sm font-semibold text-slate-700" onClick={startNew} type="button">Cancel edit</button>}</div>
        </form>}
      </Panel>
    </div>
    {isSystemAdmin && <div className="mt-5"><Panel title="Department head assignment"><form className="grid gap-4 sm:grid-cols-3" onSubmit={assignHead}><label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Department</span><select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" required value={headDepartment} onChange={(event) => { setHeadDepartment(event.target.value); const current = records.departments.find((dept) => String(dept.id) === event.target.value); setHeadUser(current?.head_user_id ? String(current.head_user_id) : '') }}><option value="">Choose department</option>{records.departments.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Lecturer head</span><select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" value={headUser} onChange={(event) => setHeadUser(event.target.value)}><option value="">No head assigned</option>{records.lecturers.filter((person) => String(person.department_id) === headDepartment).map((person) => <option key={person.user_id} value={person.user_id}>{person.user.first_name} {person.user.last_name} · {person.staff_number}</option>)}</select></label><div className="flex items-end"><button className="rounded-xl bg-blue-800 px-4 py-2.5 text-sm font-semibold text-white" type="submit">Save head assignment</button></div></form></Panel></div>}
    <div className="mt-5"><Panel title={isSystemAdmin ? "Academic announcement" : "Submit academic announcement draft"}><form className="grid gap-4 sm:grid-cols-2" onSubmit={publishAnnouncement}><label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Department</span><select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" required={!isSystemAdmin || announcement.audience_scope === 'department' || config.role === 'department_admin'} value={announcement.department_id} onChange={(event) => setAnnouncement((current) => ({ ...current, department_id: event.target.value }))}><option value="">{isSystemAdmin ? 'University-wide' : 'Choose your department'}</option>{records.departments.filter((item) => item.is_active).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Audience</span><select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" value={announcement.audience_scope} onChange={(event) => setAnnouncement((current) => ({ ...current, audience_scope: event.target.value }))}>{(isSystemAdmin ? ['department', 'authenticated', 'students', 'lecturers', 'student', 'lecturer', 'department_admin', 'student_support_officer', 'system_admin', 'public'] : ['department', 'students', 'lecturers', 'student', 'lecturer', 'department_admin']).map((scope) => <option key={scope} value={scope}>{scope === 'authenticated' ? 'All signed-in users' : scope.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())}</option>)}</select></label><label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Type</span><select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" value={announcement.announcement_type} onChange={(event) => setAnnouncement((current) => ({ ...current, announcement_type: event.target.value }))}><option value="general">General announcement</option><option value="academic_reminder">Academic reminder</option></select></label><label className="block sm:col-span-2"><span className="mb-2 block text-sm font-medium text-slate-700">Title</span><input className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm" maxLength={255} minLength={2} required value={announcement.title} onChange={(event) => setAnnouncement((current) => ({ ...current, title: event.target.value }))}/></label><label className="block sm:col-span-2"><span className="mb-2 block text-sm font-medium text-slate-700">Announcement text</span><textarea className="min-h-32 w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm" maxLength={100000} required value={announcement.body} onChange={(event) => setAnnouncement((current) => ({ ...current, body: event.target.value }))}/></label><div className="sm:col-span-2"><button className="rounded-xl bg-blue-800 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60" disabled={busy} type="submit">{busy ? (isSystemAdmin ? 'Publishing…' : 'Saving draft…') : (isSystemAdmin ? 'Publish announcement' : 'Save draft for administrator review')}</button></div></form></Panel></div>
    <AnnouncementManager token={token} config={config} refreshKey={refreshKey}/>
  </>
}

function LecturerSelfProfile({ profile, token, refresh }) {
  const [jobTitle, setJobTitle] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  useEffect(() => { if (profile && !profile.error) setJobTitle(profile.job_title || '') }, [profile])
  const submit = async (event) => {
    event.preventDefault(); setBusy(true); setError(''); setMessage('')
    try { await campusApi.patch('/lecturers/me', { job_title: jobTitle || null }, token); refresh(); setMessage('Profile updated.') }
    catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  if (profile?.error) return <LoadError message={profile.error} onRetry={refresh}/>
  if (!profile) return <p role="status" className="py-8 text-sm text-slate-500">Loading your lecturer profile…</p>
  return <div className="grid gap-5 xl:grid-cols-2"><Panel title="Staff information"><dl className="grid grid-cols-2 gap-4 text-sm"><div><dt className="text-slate-500">Staff ID</dt><dd className="mt-1 font-semibold text-blue-950">{profile.staff_number}</dd></div><div><dt className="text-slate-500">Department ID</dt><dd className="mt-1 font-semibold text-blue-950">{profile.department_id}</dd></div><div><dt className="text-slate-500">Name</dt><dd className="mt-1 font-semibold text-blue-950">{profile.user.first_name} {profile.user.last_name}</dd></div><div><dt className="text-slate-500">Email</dt><dd className="mt-1 break-all font-semibold text-blue-950">{profile.user.email}</dd></div><div><dt className="text-slate-500">Employment status</dt><dd className="mt-1 font-semibold capitalize text-blue-950">{profile.employment_status.replace('_', ' ')}</dd></div></dl></Panel><Panel title="Editable profile"><p className="mb-4 text-sm text-slate-600">Staff ID, department, and employment status are managed by authorized staff.</p>{error && <p className="mb-3 text-sm text-rose-700" role="alert">{error}</p>}{message && <p className="mb-3 text-sm text-emerald-700" role="status">{message}</p>}<form className="space-y-4" onSubmit={submit}><label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Job title</span><input className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm" maxLength={120} value={jobTitle} onChange={(event) => setJobTitle(event.target.value)}/></label><button className="rounded-xl bg-blue-800 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60" disabled={busy} type="submit">{busy ? 'Saving…' : 'Save profile'}</button></form></Panel></div>
}

function Assistant({ token }) {
  const [question, setQuestion] = useState('')
  const [conversations, setConversations] = useState([])
  const [conversationId, setConversationId] = useState(null)
  const [messages, setMessages] = useState([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const prompts = ['How do I register for courses?', 'Where can I find the academic calendar?', 'What is the industrial attachment process?', 'How do I contact my department?', 'Where can I find examination information?']
  const loadConversations = async () => {
    try { setConversations(await campusApi.get('/chatbot/conversations', token)) }
    catch (err) { setError(err.message) }
  }
  useEffect(() => { loadConversations() }, [token])
  const openConversation = async (id) => {
    setBusy(true); setError('')
    try {
      const history = await campusApi.get(`/chatbot/conversations/${id}`, token)
      setConversationId(history.id); setMessages(history.messages || [])
    } catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  const newConversation = () => { setConversationId(null); setMessages([]); setError('') }
  const ask = async (event) => {
    event.preventDefault()
    const prompt = question.trim()
    if (!prompt || busy) return
    setBusy(true); setError('')
    try {
      const result = await campusApi.post('/chatbot/ask', { question: prompt, conversation_id: conversationId }, token)
      setConversationId(result.conversation_id)
      setMessages((current) => [...current,
        { sender_type: 'user', message_text: prompt },
        { sender_type: 'assistant', message_text: result.answer, citations: result.citations || [], abstained: result.abstained },
      ])
      setQuestion(''); await loadConversations()
    } catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  return <div className="grid gap-5 xl:grid-cols-[260px_1fr]">
    <Panel title="Conversations" action={<button className="text-sm font-semibold text-blue-800" onClick={newConversation} type="button">New chat</button>}>
      <div className="space-y-2">{conversations.length ? conversations.map((item) => <button className={`w-full rounded-xl px-3 py-2 text-left text-sm ${conversationId === item.id ? 'bg-blue-50 font-semibold text-blue-900' : 'text-slate-700 hover:bg-slate-50'}`} key={item.id} onClick={() => openConversation(item.id)} type="button">{item.title || 'Campus question'}<span className="mt-1 block text-xs font-normal text-slate-500">{new Date(item.updated_at).toLocaleDateString()}</span></button>) : <p className="text-sm text-slate-500">Your saved chats will appear here.</p>}</div>
    </Panel>
    <Panel title="Ask the campus assistant"><p className="mb-4 text-sm leading-6 text-slate-600">Answers use documents you are allowed to access. The assistant will say when it cannot find reliable information.</p>
      <div aria-live="polite" className="mb-5 max-h-[55vh] min-h-48 space-y-4 overflow-y-auto rounded-xl bg-slate-50 p-4">
        {!messages.length && <div><p className="mb-3 text-sm text-slate-600">Try a question:</p><div className="flex flex-wrap gap-2">{prompts.map((prompt) => <button className="rounded-full border border-blue-200 bg-white px-3 py-2 text-left text-xs font-medium text-blue-800 hover:bg-blue-50" key={prompt} onClick={() => setQuestion(prompt)} type="button">{prompt}</button>)}</div></div>}
        {messages.map((message, index) => <article className={`max-w-[90%] rounded-2xl p-4 ${message.sender_type === 'user' ? 'ml-auto bg-blue-800 text-white' : 'bg-white text-slate-700 shadow-sm'}`} key={message.id || `${index}-${message.sender_type}`}><p className="whitespace-pre-wrap text-sm leading-6">{message.message_text}</p>{message.citations?.length > 0 && <div className="mt-4 border-t border-slate-200 pt-3"><p className="mb-2 text-xs font-semibold uppercase tracking-wide text-blue-900">Sources</p><ul className="space-y-2">{message.citations.map((citation) => <li className="rounded-lg bg-slate-50 p-3 text-slate-700" key={citation.chunk_id}><p className="text-sm font-semibold">{citation.title}{citation.page_number ? ` · page ${citation.page_number}` : ''}</p><p className="mt-1 text-xs leading-5 text-slate-600">{citation.excerpt}</p></li>)}</ul></div>}</article>)}
        {busy && <p className="text-sm text-slate-500" role="status">Searching approved campus documents…</p>}
      </div>
      {error && <p className="mb-3 rounded-lg bg-rose-50 p-3 text-sm text-rose-800" role="alert">{error}</p>}
      <form className="space-y-3" onSubmit={ask}><label className="block"><span className="sr-only">Your question</span><textarea className="min-h-24 w-full rounded-xl border border-slate-300 px-4 py-3 outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-100" maxLength={4000} minLength={3} onChange={(event) => setQuestion(event.target.value)} placeholder="Ask about campus information…" required value={question}/></label><div className="flex justify-end"><button className="rounded-xl bg-blue-800 px-5 py-3 font-semibold text-white hover:bg-blue-900 disabled:opacity-60" disabled={busy || question.trim().length < 3} type="submit">{busy ? 'Searching…' : 'Send question'}</button></div></form>
    </Panel>
  </div>
}
function PageHeading({ config, subtitle }) {
  return <div className="mb-7"><p className="text-sm font-semibold text-blue-700">{config.label}</p><h1 className="mt-1 text-3xl font-semibold tracking-tight text-blue-950">{subtitle}</h1></div>
}

function Overview({ config, data, loading, refresh, search }) {
  const analytics = data.analytics || {}
  const courses = data.courses || []
  const documents = data.documents || []
  const announcements = data.announcements || []
  const appointments = data.appointments || []
  const notifications = data.notifications || []
  const users = data.users || []
  const departments = data.departments || []
  const unread = notifications.filter((item) => !item.read_at).length

  let metrics
  if (config.role === 'system_admin') metrics = [
    ['Registered students', analytics.total_students], ['Lecturers', analytics.total_lecturers], ['Departments', analytics.total_departments], ['Programmes', analytics.total_programmes],
    ['Courses', analytics.total_courses], ['Verified accounts', analytics.verified_accounts], ['Active accounts', analytics.active_accounts], ['Pending appointments', analytics.pending_appointments],
  ]
  else if (config.role === 'student') metrics = [
    ['Available courses', courses.length], ['Published resources', documents.length], ['Appointments', appointments.length], ['Unread notifications', unread],
  ]
  else if (config.role === 'lecturer') metrics = [
    ['Students in department', data.lecturer_analytics?.department_students], ['Active department courses', data.lecturer_analytics?.department_active_courses], ['My appointments', data.lecturer_analytics?.appointments_total], ['Documents uploaded', data.lecturer_analytics?.documents_uploaded],
  ]
  else if (config.role === 'department_admin') metrics = [
    ['Departments', departments.length], ['Published resources', documents.length], ['Announcements', announcements.length], ['Appointments', appointments.length],
  ]
  else metrics = [
    ['Assigned appointments', appointments.length], ['Published knowledge', documents.length], ['Announcements', announcements.length], ['Unread notifications', unread],
  ]

  const activity = [
    ...filterRows(announcements, search, ['title', 'body']).slice(0, 3).map((item) => ({ key: `a-${item.id}`, title: item.title, detail: 'Campus announcement', time: item.publish_at })),
    ...filterRows(appointments, search, ['subject']).slice(0, 3).map((item) => ({ key: `p-${item.id}`, title: item.subject, detail: `Appointment · ${item.appointment_status.replace('_', ' ')}`, time: item.scheduled_start })),
    ...filterRows(notifications, search, ['title', 'body']).slice(0, 3).map((item) => ({ key: `n-${item.id}`, title: item.title, detail: 'Notification', time: item.created_at })),
  ].sort((a, b) => new Date(b.time || 0) - new Date(a.time || 0)).slice(0, 6)

  const serviceErrors = Object.entries(data).filter(([, value]) => value?.error)
  return <>
    <div className="mb-7 flex flex-wrap items-end justify-between gap-3"><PageHeading config={config} subtitle={`Welcome, ${config.label.replace(' Dashboard', '')}`}/><div className="flex flex-wrap gap-2">{config.role === 'system_admin' && <Link className="rounded-xl bg-blue-800 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-900" to={`/dashboard/${config.segment}/announcements`}>Manage announcements</Link>}<button className="rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-blue-800 hover:bg-blue-50" onClick={refresh} type="button">Refresh data</button></div></div>
    {serviceErrors.length > 0 && <div className="mb-5 space-y-2">{serviceErrors.map(([key, value]) => <LoadError key={key} message={`${key}: ${value.error}`} onRetry={refresh}/>)}</div>}
    {loading ? <LoadingCards/> : <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{metrics.map(([label, value]) => <MetricCard key={label} label={label} value={value}/>)}</div>}
    <div className="mt-6 grid gap-5 xl:grid-cols-[1.15fr_0.85fr]">
      <Panel title="Recent activity">{activity.length ? <div className="divide-y divide-slate-100">{activity.map((item) => <article className="flex items-start justify-between gap-4 py-4 first:pt-0" key={item.key}><div><h3 className="font-medium text-blue-950">{item.title}</h3><p className="mt-1 text-sm text-slate-500">{item.detail}</p></div>{item.time && <time className="shrink-0 text-xs text-slate-400">{new Date(item.time).toLocaleDateString()}</time>}</article>)}</div> : <EmptyState title="No recent activity." detail="Announcements and updates will appear here."/>}</Panel>
      <Panel title="Quick actions"><div className="grid gap-3">{config.navigation.filter(([path]) => path).slice(0, 4).map(([path, label]) => <Link className="flex items-center justify-between rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-blue-900 transition hover:border-blue-300 hover:bg-blue-50" key={path} to={`/dashboard/${config.segment}/${path}`}><span>{label}</span><span aria-hidden="true">→</span></Link>)}{config.navigation.filter(([path]) => path).length === 0 && <EmptyState title="No quick actions available."/>}</div></Panel>
    </div>
    {config.role === 'student' && <div className="mt-5"><DistributionChart title="My appointment requests" rows={['requested', 'confirmed', 'completed', 'rejected', 'cancelled'].map((status) => ({ status, count: appointments.filter((item) => item.appointment_status === status).length }))} color="bg-teal-700"/></div>}
    {config.role === 'system_admin' && <div className="mt-5 grid gap-5 xl:grid-cols-2"><Panel title="Recent accounts"><UserRows rows={users.slice(0, 5)} error={data.users?.error} loading={loading} retry={refresh} search={search} fields={['email']}/></Panel><Panel title="Departments"><DepartmentRows rows={departments.slice(0, 5)} error={data.departments?.error} loading={loading} retry={refresh} search={search}/></Panel></div>}
  </>
}

function DocumentLibrary({ rows, search, loading, error, refresh, token }) {
  const [actionError, setActionError] = useState('')
  const [downloading, setDownloading] = useState(null)
  const download = async (item) => {
    setActionError(''); setDownloading(item.id)
    try {
      const { blob, filename } = await campusApi.download(`/documents/${item.id}/download`, token)
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url; anchor.download = filename; anchor.click(); URL.revokeObjectURL(url)
    } catch (err) { setActionError(err.message) }
    finally { setDownloading(null) }
  }
  return <><PageHeading config={{ label: 'Smart Campus' }} subtitle="University documents"/>{actionError && <p className="mb-4 rounded-xl bg-rose-50 p-3 text-sm text-rose-800" role="alert">{actionError}</p>}<Panel title="Published documents"><ResourceList rows={rows} error={error} loading={loading} retry={refresh} search={search} fields={['title', 'description', 'category', 'original_filename']} emptyTitle="No documents are available to your account." render={(item) => <article className="flex flex-wrap items-start justify-between gap-4 py-4 first:pt-0" key={item.id}><div><h2 className="font-semibold text-blue-950">{item.title}</h2><p className="mt-1 text-sm text-slate-600">{item.description || item.original_filename}</p><div className="mt-2 flex flex-wrap gap-2 text-xs text-slate-500"><span className="rounded-full bg-slate-100 px-2.5 py-1 capitalize">{item.category}</span><span className="rounded-full bg-slate-100 px-2.5 py-1 uppercase">{item.mime_type.split('/').at(-1)}</span><span>{Math.ceil(item.file_size_bytes / 1024)} KB</span></div></div><button className="rounded-xl bg-blue-800 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60" disabled={downloading === item.id} onClick={() => download(item)} type="button">{downloading === item.id ? 'Downloading…' : 'Download'}</button></article>}/></Panel></>
}

function DocumentManagement({ token, config, search }) {
  const [documents, setDocuments] = useState([])
  const [departments, setDepartments] = useState([])
  const [courses, setCourses] = useState([])
  const [profile, setProfile] = useState(null)
  const [statusFilter, setStatusFilter] = useState('')
  const [categoryFilter, setCategoryFilter] = useState('')
  const [form, setForm] = useState({ file: null, title: '', description: '', category: 'general', department_id: '', course_id: '', access_scope: ['lecturer', 'department_admin'].includes(config.role) ? 'department' : 'authenticated' })
  const [editing, setEditing] = useState(null)
  const [history, setHistory] = useState(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)
  const roles = config.role
  const canPublish = ['system_admin', 'department_admin'].includes(roles)
  const isWideAdmin = ['system_admin', 'student_support_officer'].includes(roles)

  const reload = () => setRefreshKey((value) => value + 1)
  useEffect(() => {
    let active = true
    const params = new URLSearchParams({ limit: '250' })
    if (search.trim()) params.set('q', search.trim())
    if (statusFilter) params.set('document_status', statusFilter)
    if (categoryFilter) params.set('category', categoryFilter)
    setLoading(true); setError('')
    Promise.all([
      campusApi.get(`/documents/manage?${params}`, token),
      campusApi.get('/departments?include_inactive=true', token).catch(() => []),
      campusApi.get('/courses?limit=250', token).catch(() => []),
      roles === 'lecturer' ? campusApi.get('/lecturers/me', token).catch(() => null) : Promise.resolve(null),
    ]).then(([docs, depts, courseRows, lecturerProfile]) => {
      if (!active) return
      setDocuments(docs); setDepartments(depts); setCourses(courseRows); setProfile(lecturerProfile)
      if (lecturerProfile) setForm((current) => ({ ...current, department_id: String(lecturerProfile.department_id) }))
      else if (roles === 'department_admin' && depts.length === 1) setForm((current) => ({ ...current, department_id: String(depts[0].id) }))
    }).catch((err) => { if (active) setError(err.message) }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [token, roles, refreshKey, search, statusFilter, categoryFilter])

  const change = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }))
  const message = (text) => { setNotice(text); setError('') }
  const upload = async (event) => {
    event.preventDefault(); setBusy(true); setError(''); setNotice('')
    const body = new FormData()
    body.append('file', form.file)
    body.append('title', form.title)
    body.append('category', form.category)
    body.append('access_scope', form.access_scope)
    if (form.description) body.append('description', form.description)
    if (form.department_id) body.append('department_id', form.department_id)
    if (form.course_id) body.append('course_id', form.course_id)
    try {
      const created = await campusApi.upload('/documents', body, token)
      message(`“${created.title}” uploaded and queued for review.`)
      setForm((current) => ({ ...current, file: null, title: '', description: '', course_id: '' }))
      const input = document.getElementById('document-file-input')
      if (input) input.value = ''
      reload()
    } catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  const runAction = async (item, action) => {
    setBusy(true); setError(''); setNotice('')
    try {
      if (action === 'publish') await campusApi.post(`/documents/${item.id}/publish`, undefined, token)
      else if (action === 'process') await campusApi.post(`/documents/${item.id}/process`, undefined, token)
      else if (action === 'archive') await campusApi.delete(`/documents/${item.id}`, token)
      else if (action === 'history') { setHistory({ item, rows: await campusApi.get(`/documents/${item.id}/history`, token) }); setBusy(false); return }
      else if (action === 'download') {
        const { blob, filename } = await campusApi.download(`/documents/${item.id}/download`, token)
        const url = URL.createObjectURL(blob); const anchor = document.createElement('a'); anchor.href = url; anchor.download = filename; anchor.click(); URL.revokeObjectURL(url)
      }
      if (action !== 'download') { message(action === 'publish' ? 'Document published. Prepare it for the assistant when ready.' : action === 'process' ? 'Document processing started.' : 'Document archived.'); reload() }
    } catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  const beginEdit = (item) => setEditing({ id: item.id, title: item.title, description: item.description || '', category: item.category, access_scope: item.access_scope, department_id: item.department_id || '', course_id: item.course_id || '' })
  const saveEdit = async (event) => {
    event.preventDefault(); setBusy(true); setError(''); setNotice('')
    try {
      await campusApi.patch(`/documents/${editing.id}`, {
        title: editing.title, description: editing.description || null, category: editing.category,
        access_scope: editing.access_scope,
        department_id: editing.department_id ? Number(editing.department_id) : null,
        course_id: editing.course_id ? Number(editing.course_id) : null,
      }, token)
      setEditing(null); message('Document details and permissions saved.'); reload()
    } catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  const deptOptions = departments.filter((item) => item.is_active)
  const courseOptions = courses.filter((item) => item.is_active && (!form.department_id || String(item.department_id) === String(form.department_id)))

  return <>
    <PageHeading config={config} subtitle="Document management"/>
    {error && <p className="mb-4 rounded-xl bg-rose-50 p-3 text-sm text-rose-800" role="alert">{error}</p>}{notice && <p className="mb-4 rounded-xl bg-emerald-50 p-3 text-sm text-emerald-800" role="status">{notice}</p>}
    <Panel title="Upload a university document"><p className="mb-4 text-sm leading-6 text-slate-600">Accepted formats: PDF, DOCX, and TXT. Maximum size: 20 MB. New uploads remain private pending review.</p><form className="grid gap-4 sm:grid-cols-2" onSubmit={upload}><label className="block sm:col-span-2"><span className="mb-2 block text-sm font-medium text-slate-700">File</span><input accept=".pdf,.docx,.txt,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain" className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" id="document-file-input" required type="file" onChange={(event) => setForm((current) => ({ ...current, file: event.target.files?.[0] || null }))}/></label><label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Document title</span><input className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm" maxLength={255} minLength={2} required value={form.title} onChange={change('title')}/></label><label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Category</span><select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" value={form.category} onChange={change('category')}>{['general', 'academic', 'course material', 'policy', 'forms', 'student services', 'administration'].map((item) => <option key={item} value={item}>{item}</option>)}</select></label><label className="block sm:col-span-2"><span className="mb-2 block text-sm font-medium text-slate-700">Description</span><textarea className="min-h-20 w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm" maxLength={10000} value={form.description} onChange={change('description')}/></label><label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Department</span>{['lecturer', 'department_admin'].includes(roles) ? <input className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm" readOnly value={deptOptions.find((item) => String(item.id) === String(form.department_id))?.name || profile?.department_id || ''}/> : <select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" value={form.department_id} onChange={change('department_id')}><option value="">No department</option>{deptOptions.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select>}</label><label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Course (optional)</span><select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" value={form.course_id} onChange={change('course_id')}><option value="">No course</option>{courseOptions.map((item) => <option key={item.id} value={item.id}>{item.course_code} · {item.title}</option>)}</select></label><label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">Access permission</span><select className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm" value={form.access_scope} onChange={change('access_scope')}>{(isWideAdmin ? ['public', 'authenticated', 'department', 'course', 'restricted'] : ['department', 'course', 'restricted']).map((item) => <option key={item} value={item}>{item[0].toUpperCase() + item.slice(1)}</option>)}</select></label><div className="flex items-end"><button className="rounded-xl bg-blue-800 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60" disabled={busy || !form.file} type="submit">{busy ? 'Uploading…' : 'Upload for review'}</button></div></form></Panel>
    <div className="mt-5"><Panel title="Document records" action={<div className="flex flex-wrap gap-2"><select aria-label="Filter documents by category" className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm" value={categoryFilter} onChange={(event) => setCategoryFilter(event.target.value)}><option value="">All categories</option>{['general', 'academic', 'course material', 'policy', 'forms', 'student services', 'administration'].map((item) => <option key={item} value={item}>{item}</option>)}</select><select aria-label="Filter documents by review status" className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}><option value="">All statuses</option>{['pending_review', 'published', 'rejected', 'archived'].map((item) => <option key={item} value={item}>{item.replace('_', ' ')}</option>)}</select></div>}>{loading ? <p role="status" className="py-8 text-center text-sm text-slate-500">Loading documents…</p> : documents.length === 0 ? <EmptyState title="No matching documents."/> : <div className="space-y-4">{documents.map((item) => <article className="rounded-xl border border-slate-200 p-4" key={item.id}><div className="flex flex-wrap items-start justify-between gap-3"><div className="min-w-0"><p className="text-xs font-semibold uppercase tracking-wide text-blue-700">{item.category} · {item.access_scope}</p><h3 className="mt-1 font-semibold text-blue-950">{item.title}</h3><p className="mt-1 break-all text-sm text-slate-600">{item.description || item.original_filename}</p><p className="mt-2 text-xs text-slate-500">{item.original_filename} · {Math.ceil(item.file_size_bytes / 1024)} KB · {new Date(item.created_at).toLocaleString()} · {item.document_status.replace('_', ' ')} · AI: {item.processing_status || 'pending'}{item.processing_error ? ' · ' + item.processing_error : ''}</p></div><div className="flex flex-wrap gap-2">{<button className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700" disabled={busy} onClick={() => runAction(item, 'download')} type="button">Download</button>}{canPublish && item.document_status === 'pending_review' && <button className="rounded-lg bg-blue-800 px-3 py-2 text-xs font-semibold text-white" disabled={busy} onClick={() => runAction(item, 'publish')} type="button">Publish</button>}{canPublish && item.document_status === 'published' && item.processing_status !== 'ready' && <button className="rounded-lg border border-blue-200 px-3 py-2 text-xs font-semibold text-blue-800" disabled={busy || item.processing_status === 'processing'} onClick={() => runAction(item, 'process')} type="button">{item.processing_status === 'processing' ? 'Processing…' : item.processing_status === 'failed' ? 'Retry AI processing' : 'Prepare for assistant'}</button>}<button className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700" disabled={busy} onClick={() => beginEdit(item)} type="button">Edit details</button><button className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700" disabled={busy} onClick={() => runAction(item, 'history')} type="button">Upload history</button>{item.document_status !== 'archived' && <button className="rounded-lg border border-rose-200 px-3 py-2 text-xs font-semibold text-rose-700" disabled={busy} onClick={() => runAction(item, 'archive')} type="button">Archive</button>}</div></div>{editing?.id === item.id && <form className="mt-4 grid gap-3 border-t border-slate-100 pt-4 sm:grid-cols-2" onSubmit={saveEdit}><label className="block"><span className="mb-1 block text-xs font-medium text-slate-600">Title</span><input className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" required value={editing.title} onChange={(event) => setEditing((current) => ({ ...current, title: event.target.value }))}/></label><label className="block"><span className="mb-1 block text-xs font-medium text-slate-600">Category</span><input className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" required value={editing.category} onChange={(event) => setEditing((current) => ({ ...current, category: event.target.value }))}/></label><label className="block sm:col-span-2"><span className="mb-1 block text-xs font-medium text-slate-600">Description</span><textarea className="min-h-16 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" value={editing.description} onChange={(event) => setEditing((current) => ({ ...current, description: event.target.value }))}/></label><label className="block"><span className="mb-1 block text-xs font-medium text-slate-600">Access scope</span><select className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm" value={editing.access_scope} onChange={(event) => setEditing((current) => ({ ...current, access_scope: event.target.value }))}>{(isWideAdmin ? ['public', 'authenticated', 'department', 'course', 'restricted'] : ['department', 'course', 'restricted']).map((scope) => <option key={scope} value={scope}>{scope}</option>)}</select></label><div className="flex items-end gap-2"><button className="rounded-lg bg-blue-800 px-3 py-2 text-xs font-semibold text-white" disabled={busy} type="submit">Save details and permissions</button><button className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold" onClick={() => setEditing(null)} type="button">Close</button></div></form>}</article>)}</div>}</Panel></div>
    {history && <div className="mt-5"><Panel title={`History: ${history.item.title}`} action={<button className="text-sm font-semibold text-blue-800" onClick={() => setHistory(null)} type="button">Close history</button>}>{history.rows.length ? <div className="divide-y divide-slate-100">{history.rows.map((row, index) => <div className="py-3 text-sm" key={`${row.action_code}-${index}`}><p className="font-semibold text-blue-950">{row.action_code.replaceAll('.', ' ')}</p><p className="mt-1 text-xs text-slate-500">{new Date(row.created_at).toLocaleString()} · User {row.actor_user_id ?? 'removed'}</p>{row.details && <pre className="mt-2 overflow-x-auto rounded-lg bg-slate-50 p-2 text-xs text-slate-600">{JSON.stringify(row.details, null, 2)}</pre>}</div>)}</div> : <EmptyState title="No history entries yet."/>}</Panel></div>}
  </>
}

function DashboardContent({ config, view, data, loading, refresh, search, token }) {
  const [markError, setMarkError] = useState('')
  const rows = (key) => Array.isArray(data[key]) ? data[key] : []
  const error = (key) => data[key]?.error
  const markRead = async (id) => {
    setMarkError('')
    try { await campusApi.post(`/notifications/${id}/read`, undefined, token); refresh() }
    catch (err) { setMarkError(err.message) }
  }
  if (view === 'overview') return <Overview config={config} data={data} loading={loading} refresh={refresh} search={search}/>
  if (view === 'calendar') return <CalendarPage config={config} appointments={rows('appointments')} announcements={rows('announcements')} loading={loading}/>
  if (view === 'learning' || view === 'courses') return <><PageHeading config={config} subtitle="Courses"/><Panel title="Available courses"><CourseRows rows={rows('courses')} error={error('courses')} loading={loading} retry={refresh} search={search}/></Panel></>
  if (view === 'insights' && config.role === 'lecturer') return <LecturerInsights data={data.lecturer_analytics} loading={loading} refresh={refresh}/>
  if (view === 'assistant') return <><PageHeading config={config} subtitle="AI student assistance"/><Assistant token={token}/></>
  if (view === 'notifications') return <><PageHeading config={config} subtitle="Notifications"/>{markError && <p className="mb-4 rounded-xl bg-rose-50 p-3 text-sm text-rose-800" role="alert">{markError}</p>}<Panel title="Your notifications"><NotificationRows rows={rows('notifications')} error={error('notifications')} loading={loading} retry={refresh} search={search} onRead={markRead}/></Panel></>
  if (view === 'appointments' && config.role === 'student') return <StudentAppointments token={token} rows={rows('appointments')} error={error('appointments')} loading={loading} refresh={refresh} search={search}/>
  if (view === 'appointments') return <><PageHeading config={config} subtitle="Appointments"/><Panel title="Appointment schedule"><AppointmentsRows rows={rows('appointments')} error={error('appointments')} loading={loading} retry={refresh} search={search} token={token} canManage={['lecturer', 'department_admin', 'system_admin'].includes(config.role)}/></Panel></>
  if (view === 'resources' && config.role === 'student') return <DocumentLibrary rows={rows('documents')} error={error('documents')} loading={loading} refresh={refresh} search={search} token={token}/>
  if (view === 'resources' && ['lecturer', 'department_admin', 'student_support_officer', 'system_admin'].includes(config.role)) return <DocumentManagement token={token} config={config} search={search}/>
  if (view === 'announcements') return <><PageHeading config={config} subtitle="Campus announcements"/>{['department_admin', 'student_support_officer', 'system_admin'].includes(config.role) && <AnnouncementManager token={token} config={config} showComposer={['department_admin', 'student_support_officer', 'system_admin'].includes(config.role)} onUpdated={refresh}/>}<Panel title="Published announcements"><AnnouncementRows rows={rows('announcements')} error={error('announcements')} loading={loading} retry={refresh} search={search}/></Panel></>
  if (view === 'accounts' && config.role === 'system_admin') return <AccountAdministration token={token} users={rows('users')} roles={rows('roles')} error={error('users') || error('roles')} loading={loading} refresh={refresh} search={search}/>
  if (view === 'analytics' && config.role === 'system_admin') return <AdminAnalyticsPage token={token} summary={data.analytics} studentStats={data.student_stats}/>
  if (view === 'audit-logs' && config.role === 'system_admin') return <AuditLogsPage token={token}/>
  if (view === 'departments') return <><PageHeading config={config} subtitle="Departments"/><Panel title="Active departments"><DepartmentRows rows={rows('departments')} error={error('departments')} loading={loading} retry={refresh} search={search}/></Panel></>
  if (view === 'academics' && ['system_admin', 'department_admin'].includes(config.role)) return <AcademicManagement token={token} config={config}/>
  if (view === 'profile' && config.role === 'lecturer') return <><PageHeading config={config} subtitle="My lecturer profile"/><LecturerSelfProfile profile={data.profile} token={token} refresh={refresh}/></>
  if (view === 'profile' && config.role === 'student') return <><PageHeading config={config} subtitle="My student profile"/><StudentSelfProfile profile={data.profile} token={token} refresh={refresh}/></>
  if (view === 'students' && ['system_admin', 'department_admin'].includes(config.role)) return <StudentManagementPage token={token} search={search} config={config}/>
  if (view === 'student-stats' && ['system_admin', 'department_admin'].includes(config.role)) return <><PageHeading config={config} subtitle="Student statistics"/><StudentStats data={data} loading={loading} refresh={refresh}/></>
  if (view.startsWith('students/') && ['system_admin', 'department_admin'].includes(config.role)) return <StudentRecordPage token={token} config={config} userId={view.split('/')[1]}/>
  return <Navigate replace to={`/dashboard/${config.segment}`}/> 
}

export function ProtectedDashboard() {
  const { session, signOut } = useAuth()
  const { section } = useParams()
  const location = useLocation()
  const navigate = useNavigate()
  const codes = session?.user?.roles?.map((role) => role.role_code) || []
  const roleCode = rolePriority.find((code) => codes.includes(code))
  const roleRoute = roleCode && roleRoutes[roleCode]
  const config = Object.values(dashboardConfigs).find((item) => item.role === roleCode)
  const pathParts = location.pathname.split('/').filter(Boolean)
  const view = pathParts.slice(2).join('/') || 'overview'

  if (!session) return <Navigate replace to="/signin" state={{ from: location.pathname }}/> 
  if (!config || !roleRoute) return <Navigate replace to="/signin" state={{ message: 'This account has no dashboard role.' }}/> 
  if (section !== config.segment) return <Navigate replace to={roleRoute.path}/>

  const { data, loading, refresh } = useDashboardData(session.token, config.resources)
  const unreadCount = Array.isArray(data.notifications) ? data.notifications.filter((item) => !item.read_at).length : 0
  return <DashboardShell config={config} user={session.user} data={data} unreadCount={unreadCount} onSignOut={async () => { try { await signOut() } catch {} navigate('/signin', { replace: true }) }}>
    {(search) => <DashboardContent config={config} view={view} data={data} loading={loading} refresh={refresh} search={search} token={session.token}/>}
  </DashboardShell>
}
