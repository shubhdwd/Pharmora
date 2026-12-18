import { useCallback, useEffect, useState } from 'react'
import { ApiError } from '../services/api'

export type LoadState = 'loading' | 'ready' | 'error' | 'offline'

/**
 * Runs an api.ts call and tracks loading / error / offline.
 * `forced` lets a screen's `state` arg pin a state for review on the canvas.
 */
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[], forced?: LoadState | null) {
  const [state, setState] = useState<LoadState>('loading')
  const [data, setData] = useState<T | null>(null)
  const [nonce, setNonce] = useState(0)

  useEffect(() => {
    if (forced && forced !== 'ready') {
      setState(forced)
      return
    }
    let live = true
    setState('loading')
    fn()
      .then((d) => {
        if (!live) return
        setData(d)
        setState('ready')
      })
      .catch((e) => live && setState(e instanceof ApiError && e.kind === 'offline' ? 'offline' : 'error'))
    return () => {
      live = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, nonce, forced])

  const reload = useCallback(() => setNonce((n) => n + 1), [])
  return { state, data, reload }
}
