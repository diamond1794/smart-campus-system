import { Link, Route, Routes } from 'react-router'
import { SiteLayout } from './components/SiteLayout.jsx'
import { AboutPage, LandingPage } from './pages/PublicPages.jsx'
import { ForgotPasswordPage, ResetPasswordPage, SignInPage, SignUpPage, VerifyPhonePage } from './features/auth/AuthPages.jsx'
import { ProtectedDashboard } from './features/dashboard/Dashboard.jsx'

function NotFoundPage() {
  return <main className="grid min-h-[70vh] place-items-center px-4 py-16 text-center"><div><p className="text-sm font-semibold uppercase tracking-[0.16em] text-blue-700">Page not found</p><h1 className="mt-3 text-4xl font-semibold text-blue-950">That page isn’t here.</h1><p className="mt-3 text-slate-600">Check the address or return to the campus home page.</p><Link className="mt-7 inline-flex rounded-xl bg-blue-800 px-5 py-3 font-semibold text-white hover:bg-blue-900" to="/">Go to home</Link></div></main>
}

export default function App() {
  return <Routes>
    <Route element={<SiteLayout/>}>
      <Route index element={<LandingPage/>}/>
      <Route path="about" element={<AboutPage/>}/>
      <Route path="signup" element={<SignUpPage/>}/>
      <Route path="verify-phone" element={<VerifyPhonePage/>}/>
      <Route path="verify-email" element={<VerifyPhonePage/>}/>
      <Route path="signin" element={<SignInPage/>}/>
      <Route path="forgot-password" element={<ForgotPasswordPage/>}/>
      <Route path="reset-password" element={<ResetPasswordPage/>}/>
    </Route>
    <Route path="dashboard/:section/*" element={<ProtectedDashboard/>}/>
    <Route path="*" element={<NotFoundPage/>}/>
  </Routes>
}
