import { Link, NavLink, Outlet } from 'react-router'
import CampusLogo from './CampusLogo.jsx'

const primaryLink = ({ isActive }) =>
  `rounded-lg px-3 py-2 text-sm font-medium transition ${isActive ? 'bg-blue-50 text-blue-800' : 'text-slate-600 hover:bg-slate-50 hover:text-blue-800'}`

export function SiteLayout() {
  return (
    <div className="min-h-screen bg-white text-slate-900">
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex h-[72px] max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link className="flex items-center gap-3" to="/" aria-label="STU Smart Campus home">
            <CampusLogo className="size-10 rounded-xl border border-slate-200 p-0.5" />
            <span className="leading-tight"><span className="block text-sm font-semibold text-blue-950">Smart Campus</span><span className="text-xs text-slate-500">Sunyani Technical University</span></span>
          </Link>
          <nav aria-label="Main navigation" className="flex items-center gap-1 sm:gap-2">
            <NavLink className={primaryLink} end to="/">Home</NavLink>
            <NavLink className={`${primaryLink} hidden sm:inline-flex`} to="/about">About</NavLink>
            <Link className="hidden rounded-lg px-3 py-2 text-sm font-semibold text-blue-800 hover:bg-blue-50 sm:inline-flex" to="/signin">Sign in</Link>
            <Link className="rounded-lg bg-blue-800 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-900 focus:outline-none focus:ring-4 focus:ring-blue-200" to="/signup">Create account</Link>
          </nav>
        </div>
      </header>
      <Outlet />
      <footer className="border-t border-slate-200 bg-slate-50">
        <div className="mx-auto flex max-w-7xl flex-col gap-2 px-4 py-6 text-sm text-slate-500 sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
          <p>Sunyani Technical University · Smart Campus</p>
          <div className="flex gap-4"><Link className="hover:text-blue-800" to="/about">About the platform</Link><Link className="hover:text-blue-800" to="/signin">Student sign in</Link></div>
        </div>
      </footer>
    </div>
  )
}
