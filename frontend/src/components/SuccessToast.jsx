import { useEffect, useState } from 'react'

export default function SuccessToast({ message, onClose }) {
  const [visible, setVisible] = useState(Boolean(message))
  useEffect(() => {
    setVisible(Boolean(message))
    if (!message) return undefined
    const timeout = window.setTimeout(() => {
      setVisible(false)
      onClose?.()
    }, 5000)
    return () => window.clearTimeout(timeout)
  }, [message])

  if (!message || !visible) return null
  return <div className="fixed right-4 top-4 z-[100] flex max-w-md items-start gap-3 rounded-xl border border-emerald-200 bg-white px-4 py-3 text-emerald-900 shadow-lg" role="status" aria-live="polite">
    <span aria-hidden="true" className="grid size-6 shrink-0 place-items-center rounded-full bg-emerald-100 text-sm font-bold">✓</span>
    <p className="flex-1 text-sm font-medium leading-6">{message}</p>
    <button aria-label="Dismiss message" className="rounded p-1 text-emerald-700 hover:bg-emerald-50" onClick={() => { setVisible(false); onClose?.() }} type="button">×</button>
  </div>
}
