import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { authApi } from './authApi.js'
import { useAuth } from './AuthContext.jsx'
import { dashboardForUser } from './roleRoutes.js'
import { programmeInterests } from './programmeInterests.js'
import SuccessToast from '../../components/SuccessToast.jsx'
import CampusLogo from '../../components/CampusLogo.jsx'

function AuthFrame({ eyebrow, title, description, children }) {
  return (
    <main className="grid min-h-[calc(100vh-72px)] grid-cols-1 bg-cover bg-center bg-fixed" style={{ backgroundImage: "linear-gradient(rgba(15, 23, 42, 0.42), rgba(15, 23, 42, 0.42)), url('/campus-background.jpg')" }}>
      <aside className="hidden">
        <div className="absolute -right-24 -top-24 size-96 rounded-full border border-white/10" />
        <Link className="relative flex items-center gap-3 text-sm font-semibold" to="/"><span className="grid size-10 place-items-center rounded-xl bg-white text-blue-900">STU</span> Smart Campus</Link>
        <div className="relative max-w-md"><p className="text-xs font-semibold uppercase tracking-[0.18em] text-blue-200">Sunyani Technical University</p><h2 className="mt-5 text-4xl font-semibold leading-tight">Your campus, connected.</h2><p className="mt-5 leading-7 text-blue-100">One secure account for campus information, learning resources, and student assistance.</p></div>
        <p className="relative text-xs text-blue-200">Smart Campus · Student and staff portal</p>
      </aside>
      <div className="flex w-full items-center justify-center px-4 py-12 sm:px-8">
        <section className="w-full max-w-lg rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-9">
          <div className="mb-4 flex justify-center"><CampusLogo className="size-24 rounded-xl border border-slate-100 p-1" /></div>
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-blue-700">{eyebrow}</p>
          <h1 className="mt-3 text-3xl font-semibold tracking-tight text-blue-950">{title}</h1>
          <p className="mt-3 text-sm leading-6 text-slate-600">{description}</p>
          <div className="mt-7">{children}</div>
        </section>
      </div>
    </main>
  )
}

function Field({ label, className = '', ...props }) {
  return <label className={`block ${className}`}><span className="mb-2 block text-sm font-medium text-slate-700">{label}</span><input className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-slate-950 outline-none transition placeholder:text-slate-400 focus:border-blue-600 focus:ring-4 focus:ring-blue-100" required {...props} /></label>
}

function SelectField({ label, children, ...props }) {
  return <label className="block"><span className="mb-2 block text-sm font-medium text-slate-700">{label}</span><select className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-slate-950 outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-100" required {...props}>{children}</select></label>
}

function FormMessage({ error, success }) {
  if (!error && !success) return null
  return <p className={`rounded-xl px-4 py-3 text-sm leading-6 ${error ? 'bg-rose-50 text-rose-800' : 'bg-blue-50 text-blue-900'}`} role={error ? 'alert' : 'status'}>{error || success}</p>
}

function Submit({ busy, children }) {
  return <button className="w-full rounded-xl bg-blue-800 px-5 py-3.5 font-semibold text-white shadow-sm transition hover:bg-blue-900 focus:outline-none focus:ring-4 focus:ring-blue-200 disabled:cursor-wait disabled:opacity-60" disabled={busy} type="submit">{busy ? 'Please wait…' : children}</button>
}

export function SignInPage() {
  const { signIn } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [identifier, setIdentifier] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const success = location.state?.message
  const submit = async (event) => {
    event.preventDefault(); setError(''); setBusy(true)
    try {
      const user = await signIn(identifier, password)
      const dashboard = dashboardForUser(user)
      if (!dashboard) {
        setError('This account does not have a dashboard role. Contact the university support team.')
        return
      }
      navigate(location.state?.from || dashboard.path, { replace: true, state: { successMessage: 'You have successfully signed in.' } })
    } catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  return <AuthFrame eyebrow="Welcome back" title="Sign in" description="Use your university email or student ID and password.">
    <form className="space-y-5" onSubmit={submit}>
      <FormMessage error={error} />
      <Field label="Email or student ID" autoComplete="username" value={identifier} onChange={(event) => setIdentifier(event.target.value)} />
      <Field label="Password" type="password" autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} />
      <div className="text-right"><Link className="text-sm font-semibold text-blue-800 hover:underline" to="/forgot-password">Forgot password?</Link></div>
      <Submit busy={busy}>Sign in</Submit>
    </form>
    <SuccessToast message={success} />
    <p className="mt-6 text-center text-sm text-slate-600">New student? <Link className="font-semibold text-blue-800 hover:underline" to="/signup">Create an account</Link></p>
  </AuthFrame>
}

export function SignUpPage() {
  const { signIn } = useAuth()
  const navigate = useNavigate()
  const [programmes, setProgrammes] = useState([])
  const [departments, setDepartments] = useState([])
  const [programmeError, setProgrammeError] = useState('')
  const [form, setForm] = useState({ account_type: 'student', full_name: '', student_id: '', staff_number: '', department_id: '', email: '', phone: '', programme_choice: '', academic_level: '1', password: '', confirm_password: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    authApi.getProgrammes().then(setProgrammes).catch((err) => setProgrammeError(err.message))
    authApi.getDepartments().then(setDepartments).catch((err) => setProgrammeError(err.message))
  }, [])
  const set = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }))
  const submit = async (event) => {
    event.preventDefault(); setError(''); setBusy(true)
    try {
      const isLecturer = form.account_type === 'lecturer'
      const isListedProgramme = form.programme_choice.startsWith('listed:')
      const registration = await authApi.register({
        account_type: form.account_type,
        full_name: form.full_name,
        email: form.email,
        phone: form.phone.trim() || null,
        password: form.password,
        confirm_password: form.confirm_password,
        ...(isLecturer
          ? { staff_number: form.staff_number, department_id: Number(form.department_id) }
          : {
            student_id: form.student_id,
            programme_id: isListedProgramme ? Number(form.programme_choice.slice('listed:'.length)) : null,
            programme_interest: isListedProgramme ? null : form.programme_choice.slice('interest:'.length),
            academic_level: Number(form.academic_level),
          }),
      })
      if (registration.verification_required) {
        navigate('/verify-email', { state: { email: form.email, accountType: form.account_type, successMessage: 'Signup submitted. Check your email for the verification code.' } })
      } else if (registration.approval_required) {
        navigate('/signin', { replace: true, state: { successMessage: registration.message } })
      } else {
        const user = await signIn(form.email, form.password)
        const dashboard = dashboardForUser(user)
        if (!dashboard) throw new Error('Your account was created, but its student dashboard could not be opened. Please sign in.')
        navigate(dashboard.path, { replace: true })
      }
    } catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  const isLecturer = form.account_type === 'lecturer'
  return <AuthFrame eyebrow="Campus account registration" title="Create an account" description="Choose your campus role and enter the matching identification details.">
    <form className="space-y-4" onSubmit={submit}>
      <FormMessage error={error || programmeError} />
      <SelectField label="I am registering as" value={form.account_type} onChange={set('account_type')}><option value="student">Student</option><option value="lecturer">Lecturer</option></SelectField>
      <Field label="Full name" autoComplete="name" minLength={3} value={form.full_name} onChange={set('full_name')} />
      <div className="grid gap-4 sm:grid-cols-2">{isLecturer ? <Field label="Staff ID" autoComplete="off" value={form.staff_number} onChange={set('staff_number')}/> : <Field label="Student ID" autoComplete="off" value={form.student_id} onChange={set('student_id')}/>}<Field label="Email address" type="email" autoComplete="email" value={form.email} onChange={set('email')} /></div>
      <Field label="Ghana mobile number (optional)" type="tel" autoComplete="tel" placeholder="024 123 4567 or +233 24 123 4567" required={false} value={form.phone} onChange={set('phone')} />
      {isLecturer ? <><SelectField label="Department" value={form.department_id} onChange={set('department_id')}><option value="">Choose your department</option>{departments.map((item) => <option key={item.id} value={item.id}>{item.name} ({item.department_code}) · sample</option>)}</SelectField><p className="-mt-2 text-xs leading-5 text-amber-800">These are example departments, not a confirmed official STU list. Please confirm the correct department with an administrator.</p></> : <><div className="grid gap-4 sm:grid-cols-2">
        <SelectField label="Programme or area of interest" value={form.programme_choice} onChange={set('programme_choice')}>
          <option value="">Choose a programme or area</option>
          {programmes.length > 0 && <optgroup label="Programmes listed in this STU system">{programmes.map((item) => <option key={item.id} value={`listed:${item.id}`}>{item.name} ({item.programme_code})</option>)}</optgroup>}
          <optgroup label="Common Ghanaian university programme interests — pending STU confirmation">
            {programmeInterests.map((name) => <option key={name} value={`interest:${name}`}>{name}</option>)}
          </optgroup>
        </SelectField>
        <SelectField label="Academic level" value={form.academic_level} onChange={set('academic_level')}>{[1, 2, 3, 4, 5, 6, 7, 8].map((level) => <option key={level} value={level}>Level {level}</option>)}</SelectField>
      </div>
      <p className="-mt-2 text-xs leading-5 text-slate-500">Programme interests are not an official STU programme list. University staff will confirm your programme after registration.</p></>}
      <div className="grid gap-4 sm:grid-cols-2"><Field label="Password (8+ characters)" type="password" minLength={8} autoComplete="new-password" value={form.password} onChange={set('password')} /><Field label="Confirm password" type="password" minLength={8} autoComplete="new-password" value={form.confirm_password} onChange={set('confirm_password')} /></div>
      <Submit busy={busy}>{isLecturer ? 'Request lecturer account' : 'Create student account'}</Submit>
    </form>
    {isLecturer && <p className="mt-3 text-center text-xs leading-5 text-slate-500">Lecturer access remains pending until an administrator confirms your staff ID and approves the account.</p>}
    <p className="mt-5 text-center text-sm text-slate-600">Already registered? <Link className="font-semibold text-blue-800 hover:underline" to="/signin">Sign in</Link></p>
  </AuthFrame>
}

export function VerifyPhonePage() {
  const location = useLocation()
  const navigate = useNavigate()
  const [email, setEmail] = useState(location.state?.email || '')
  const [code, setCode] = useState('')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('Enter the six-digit code sent to your email. It expires ten minutes after it is sent.')
  const [busy, setBusy] = useState(false)
  const [resending, setResending] = useState(false)
  const verify = async (event) => {
    event.preventDefault(); setError(''); setBusy(true)
    try {
      await authApi.verifyEmail({ email, code })
      const message = location.state?.accountType === 'lecturer'
        ? 'Email verified. Your lecturer account is waiting for administrator approval.'
        : 'Email verified. Your signup is complete; you can now sign in.'
      navigate('/signin', { replace: true, state: { successMessage: message } })
    }
    catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  const resend = async () => {
    setError(''); setResending(true)
    try { const result = await authApi.resendEmailOtp({ email }); setMessage(result.message) }
    catch (err) { setError(err.message) }
    finally { setResending(false) }
  }
  return <><SuccessToast message={location.state?.successMessage}/><AuthFrame eyebrow="Email verification" title="Check your inbox" description="Verify your email address to activate your student account.">
    <form className="space-y-5" onSubmit={verify}>
      <FormMessage error={error} success={message} />
      <Field label="Email address" type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} />
      <Field label="Six-digit code" inputMode="numeric" pattern="[0-9]{6}" maxLength={6} autoComplete="one-time-code" value={code} onChange={(event) => setCode(event.target.value.replace(/\D/g, '').slice(0, 6))} />
      <Submit busy={busy}>Verify email</Submit>
    </form>
    <button className="mt-4 w-full rounded-xl px-4 py-3 text-sm font-semibold text-blue-800 hover:bg-blue-50 disabled:opacity-50" disabled={resending} onClick={resend} type="button">{resending ? 'Requesting…' : 'Resend verification code'}</button>
    <p className="mt-3 text-center text-sm"><Link className="font-semibold text-blue-800 hover:underline" to="/signin">Back to sign in</Link></p>
  </AuthFrame></>
}

export function ForgotPasswordPage() {
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (event) => {
    event.preventDefault(); setError(''); setBusy(true)
    try { await authApi.forgotPassword({ email }); navigate('/reset-password', { state: { email } }) }
    catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  return <AuthFrame eyebrow="Account recovery" title="Forgot your password?" description="If an active account exists for that email, a password reset code will be sent to your email address.">
    <form className="space-y-5" onSubmit={submit}><FormMessage error={error} /><Field label="Email address" type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} /><Submit busy={busy}>Send reset code</Submit></form>
    <p className="mt-5 text-center text-sm"><Link className="font-semibold text-blue-800 hover:underline" to="/signin">Back to sign in</Link></p>
  </AuthFrame>
}

export function ResetPasswordPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const [form, setForm] = useState({ email: location.state?.email || '', code: '', new_password: '', confirm_password: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }))
  const submit = async (event) => {
    event.preventDefault(); setError(''); setBusy(true)
    try { await authApi.resetPassword(form); navigate('/signin', { replace: true, state: { message: 'Password updated. Sign in with your new password.' } }) }
    catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  return <AuthFrame eyebrow="Account recovery" title="Set a new password" description="Enter the six-digit reset code sent to your email and choose a new password.">
    <form className="space-y-5" onSubmit={submit}>
      <FormMessage error={error} />
      <Field label="Email address" type="email" autoComplete="email" value={form.email} onChange={set('email')} />
      <Field label="Six-digit reset code" inputMode="numeric" pattern="[0-9]{6}" maxLength={6} autoComplete="one-time-code" value={form.code} onChange={(event) => setForm((current) => ({ ...current, code: event.target.value.replace(/\D/g, '').slice(0, 6) }))} />
      <Field label="New password (8+ characters)" type="password" minLength={8} autoComplete="new-password" value={form.new_password} onChange={set('new_password')} />
      <Field label="Confirm new password" type="password" minLength={8} autoComplete="new-password" value={form.confirm_password} onChange={set('confirm_password')} />
      <Submit busy={busy}>Update password</Submit>
    </form>
  </AuthFrame>
}
