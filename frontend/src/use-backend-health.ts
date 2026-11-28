import { useEffect, useRef, useState } from 'react'

const STARTUP_TIMEOUT = 90_000
const FIRST_RETRY_DELAY = 1_000
const MAX_RETRY_DELAY = 8_000

type BackendHealth = 'connecting' | 'ready' | 'unavailable'

export function useBackendHealth(apiUrl: string | undefined) {
  const [health, setHealth] = useState<BackendHealth>('connecting')
  const startCheck = useRef<() => void>(null)

  useEffect(() => {
    if (!apiUrl) return
    let active: AbortController | undefined
    let retryTimer: number | undefined
    let deadlineTimer: number | undefined
    let ready = false

    function stop() {
      active?.abort()
      active = undefined
      window.clearTimeout(retryTimer)
      window.clearTimeout(deadlineTimer)
    }

    function start() {
      if (active || ready) return
      const controller = new AbortController()
      active = controller
      setHealth('connecting')
      const deadline = performance.now() + STARTUP_TIMEOUT
      let delay = FIRST_RETRY_DELAY

      function expire() {
        stop()
        setHealth('unavailable')
      }

      async function probe() {
        if (controller.signal.aborted) return
        if (performance.now() >= deadline) {
          expire()
          return
        }
        let healthy = false
        try {
          const response = await fetch(apiUrl + '/api/health', { cache: 'no-store', signal: controller.signal })
          healthy = response.ok && (await response.json())?.status === 'ok'
        } catch {
          // A waking host can refuse the connection or return an HTML page.
        }
        if (controller.signal.aborted) return
        if (performance.now() >= deadline) {
          expire()
        } else if (healthy) {
          ready = true
          stop()
          setHealth('ready')
        } else {
          retryTimer = window.setTimeout(() => void probe(), delay)
          delay = Math.min(delay * 2, MAX_RETRY_DELAY)
        }
      }

      deadlineTimer = window.setTimeout(expire, STARTUP_TIMEOUT)
      void probe()
    }

    function checkOnReturn() {
      if (document.visibilityState === 'visible') start()
    }

    startCheck.current = start
    // Let a discarded effect clean up before it opens a request.
    queueMicrotask(() => { if (startCheck.current === start) start() })
    window.addEventListener('online', start)
    document.addEventListener('visibilitychange', checkOnReturn)
    return () => {
      startCheck.current = null
      window.removeEventListener('online', start)
      document.removeEventListener('visibilitychange', checkOnReturn)
      stop()
    }
  }, [apiUrl])

  return { health: apiUrl ? health : 'unconfigured', retry: () => startCheck.current?.() } as const
}
