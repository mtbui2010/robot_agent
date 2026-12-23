














































  const press = () => {
    sourceRef.current.press().then(r => { setFailures(old => keepFailures(old, r)); read() })
    onPressed()                            // after the stop was sent: end this tab's own run and its repeat loop
  }
  const clear = () => {
    const { clear: release, clearQuestion } = sourceRef.current
    if (!release || !window.confirm(clearQuestion)) return
    release().then(r => { setFailures(old => keepFailures(old, r)); read() })
  }

  if (status === 'absent') return null      // this backend has no emergency stop route
  const latched = status === 'latched'
  return (
    <span data-testid="estop" className="flex items-center gap-1 shrink-0 max-sm:shrink max-sm:flex-wrap max-sm:justify-end">
      <button data-testid="estop-button" onClick={press}
        title={title}
        className="px-3 py-1 rounded-full border-2 border-yellow-400 bg-red-700 hover:bg-red-600 text-white text-xs font-bold">
        E-STOP
      </button>
      {latched && (
