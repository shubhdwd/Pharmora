import { useCallback, useEffect, useState } from 'react'
import { usePharmacyStore } from './store'

export type LoadState = 'loading' | 'ready' | 'error'

/**
 * Runs a services/api call and tracks loading / ready / error. Reloads when the
 * store's `version` bumps (after any write), and keeps showing the last data
 * while it refetches so rows do not flash. `forced` pins a state for the canvas.
 */
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[] = [], forcedState?: string | null) {
  const forced = (forcedState === 'loading' || forcedState === 'error' ? forcedState : null) as LoadState | null
  const version = usePharmacyStore((s) => s.version)
  const [state, setState] = useState<LoadState>('loading')
  const [data, setData] = useState<T | null>(null)
  const [nonce, setNonce] = useState(0)

  useEffect(() => {
    if (forced && forced !== 'ready') {
      setState(forced)
      return
    }
    let live = true
    if (data === null) setState('loading')
    fn()
      .then((d) => {
        if (!live) return
        setData(d)
        setState('ready')
      })
      .catch(() => live && setState('error'))
    return () => {
      live = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, nonce, forced, version])

  const reload = useCallback(() => setNonce((n) => n + 1), [])
  return { state, data, reload }
}
