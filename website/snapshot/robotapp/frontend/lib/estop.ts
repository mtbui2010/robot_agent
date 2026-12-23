


























const robotReport = (what: string) => (r: EstopResult): EstopReport =>
  (r.ok ? DONE : { ok: false, message: `${what}${named(r.code)}: ${r.msg ?? ''}` })

export function robotEstop(url: string): EstopSource {
  return {
    read: () => api.getEstopAt(url)
      .then((s): EstopStatus => (s === null ? 'absent' : s.estopped ? 'latched' : 'clear'))
      .catch((): EstopStatus => 'unknown'),
    press: () => api.pressEstopAt(url).then(robotReport('Stop NOT confirmed'), notSent('Stop')),
    clear: () => api.clearEstopAt(url).then(robotReport('Not cleared'), notSent('Clear')),
    clearQuestion: CLEAR_QUESTION,
  }
