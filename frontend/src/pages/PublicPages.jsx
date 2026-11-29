import { Link } from 'react-router'

const features = [
  ['Campus information', 'Browse published university guidance and announcements in one place.'],
  ['Student assistance', 'Ask questions and see which published sources support the answer.'],
  ['Personal dashboard', 'Keep learning resources, notifications, and appointments together.'],
]

export function LandingPage() {
  return (
    <main>
      <section className="relative isolate overflow-hidden bg-gradient-to-br from-blue-950 via-blue-900 to-blue-700 text-white">
        <div className="absolute -right-28 -top-40 -z-10 size-[34rem] rounded-full border border-white/10" />
        <div className="absolute -right-8 -top-20 -z-10 size-[25rem] rounded-full border border-white/10" />
        <div className="mx-auto grid max-w-7xl gap-12 px-4 py-20 sm:px-6 sm:py-28 lg:grid-cols-[1.2fr_0.8fr] lg:items-center lg:px-8 lg:py-32">
          <div>
            <p className="inline-flex rounded-full border border-blue-200/30 bg-white/10 px-3 py-1.5 text-xs font-semibold uppercase tracking-[0.16em] text-blue-100">Sunyani Technical University</p>
            <h1 className="mt-6 max-w-3xl text-4xl font-semibold leading-tight tracking-tight sm:text-5xl lg:text-6xl">Campus services, connected around you.</h1>
            <p className="mt-6 max-w-2xl text-lg leading-8 text-blue-100">A secure place for students and university teams to find campus information, follow updates, and get assistance.</p>
            <div className="mt-9 flex flex-wrap gap-3">
              <Link className="rounded-xl bg-white px-5 py-3.5 text-sm font-semibold text-blue-950 shadow-lg shadow-blue-950/20 transition hover:bg-blue-50" to="/signup">Create a student account</Link>
              <Link className="rounded-xl border border-white/35 px-5 py-3.5 text-sm font-semibold text-white transition hover:bg-white/10" to="/about">Explore the platform</Link>
            </div>
          </div>
          <div className="rounded-3xl border border-white/20 bg-white/10 p-5 shadow-2xl shadow-blue-950/20 backdrop-blur sm:p-7">
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-blue-100">One campus workspace</p>
            <div className="mt-5 space-y-3">
              {features.map(([title, description], index) => <div className="flex gap-4 rounded-2xl bg-white p-4 text-slate-900" key={title}>
                <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-blue-100 text-sm font-bold text-blue-800">0{index + 1}</span>
                <div><h2 className="font-semibold text-blue-950">{title}</h2><p className="mt-1 text-sm leading-6 text-slate-600">{description}</p></div>
              </div>)}
            </div>
          </div>
        </div>
      </section>
      <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="max-w-2xl"><p className="text-sm font-semibold uppercase tracking-[0.14em] text-blue-700">Built for the campus community</p><h2 className="mt-3 text-3xl font-semibold tracking-tight text-blue-950">Useful information, easier to reach.</h2><p className="mt-4 leading-7 text-slate-600">Students and staff see tools matched to their role. The assistant uses published campus material and presents citations when it finds a relevant source.</p></div>
        <div className="mt-9 grid gap-4 md:grid-cols-3">{features.map(([title, description]) => <article className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm" key={title}><h3 className="font-semibold text-blue-950">{title}</h3><p className="mt-3 text-sm leading-6 text-slate-600">{description}</p></article>)}</div>
      </section>
    </main>
  )
}

export function AboutPage() {
  return (
    <main className="mx-auto max-w-5xl px-4 py-16 sm:px-6 lg:px-8 lg:py-24">
      <p className="text-sm font-semibold uppercase tracking-[0.14em] text-blue-700">About the platform</p>
      <h1 className="mt-3 max-w-3xl text-4xl font-semibold tracking-tight text-blue-950 sm:text-5xl">A digital front door for campus support.</h1>
      <p className="mt-6 max-w-3xl text-lg leading-8 text-slate-600">The STU Smart Campus system is being developed to bring approved campus information and student assistance into one accessible web experience.</p>
      <div className="mt-12 grid gap-6 md:grid-cols-2">
        <section className="rounded-2xl border border-slate-200 p-6"><h2 className="text-lg font-semibold text-blue-950">For students</h2><p className="mt-3 leading-7 text-slate-600">Find published resources, read announcements, review notifications, and ask questions with source references.</p></section>
        <section className="rounded-2xl border border-slate-200 p-6"><h2 className="text-lg font-semibold text-blue-950">For university teams</h2><p className="mt-3 leading-7 text-slate-600">Role-specific workspaces help authorized staff reach the information and tools relevant to their responsibilities.</p></section>
      </div>
      <p className="mt-8 max-w-3xl text-sm leading-6 text-slate-500">AI responses are informational and based on indexed published material. When a relevant source is not available, the assistant is designed to say so.</p>
      <Link className="mt-8 inline-flex rounded-xl bg-blue-800 px-5 py-3 font-semibold text-white hover:bg-blue-900" to="/signup">Get started</Link>
    </main>
  )
}
