






















const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..')
const FE = join(ROOT, 'frontend')
const BUNDLED_ALLOWED = new Set(['lib/skill_configs.json', 'lib/ros_templates.json'])
const HTTP_ALLOWED = new Set(['lib/api.ts', 'lib/fleet.ts'])
const errors = []
const err = (file, line, msg) => errors.push(`${relative(ROOT, file)}:${line}: ${msg}`)

function walk(dir, out = []) {
  for (const name of readdirSync(dir)) {
    if (name === 'node_modules' || name.startsWith('.') || name === 'out') continue
    const p = join(dir, name)
    if (statSync(p).isDirectory()) walk(p, out)
    else if (/\.(ts|tsx)$/.test(name)) out.push(p)
  }
  return out
}
const sources = ['app', 'components', 'lib'].flatMap(d => walk(join(FE, d)))
const lineOf = (text, idx) => text.slice(0, idx).split('\n').length


function checkEndpoints(client, specName, urlRe, owner) {
  const specPath = join(FE, 'lib/generated', specName)
  if (!existsSync(specPath)) {
    console.log(`lint: no frontend/lib/generated/${specName} — ${client} endpoint check skipped`)
    return
  }
  const spec = JSON.parse(readFileSync(specPath, 'utf8'))
  const toRe = p => new RegExp('^' + p.replace(/[.*+?^$()|[\]\\]/g, '\\$&')
    .replace(/\{(?:[^}]+:path|path|cid|connect_id)\}/g, '.+')   // FastAPI drops `:path` from OpenAPI
    .replace(/\{[^}]+\}/g, '[^/]+') + '$')
  const known = Object.keys(spec.paths).map(p => [p, toRe(p)])
  const apiFile = join(FE, client)
  const text = readFileSync(apiFile, 'utf8')
  let m, n = 0
  while ((m = urlRe.exec(text))) {
    n += 1
    // `${...}` segments → one placeholder segment; a `.join('/')` path → many
    const path = m[1].replace(/([^/])\$\{[^}]*\}$/, '$1')    // trailing `${q}`: a query string
      .replace(/\$\{[^}]*join\('\/'\)\}/g, 'x/y').replace(/\$\{[^}]*\}/g, 'x')
    if (path.startsWith('/ws/')) continue
    if (!known.some(([, r]) => r.test(path))) err(apiFile, lineOf(text, m.index), `${m[1]} is not in ${owner}'s OpenAPI`)
  }
  console.log(`lint: ${n} endpoint URLs in ${client} checked against ${known.length} OpenAPI paths`)
}
checkEndpoints('lib/api.ts', 'openapi.json', /\$\{get(?:AgentUrl|WsBase)\(\)\}(\/[^`?]*)/g, 'robot_agent')
checkEndpoints('lib/fleet.ts', 'fleet_openapi.json', /\$\{getFleet(?:Url|WsBase)\(\)\}(\/[^`?]*)/g, 'robot_fleet')

for (const file of sources) {
  const rel = relative(FE, file)
  const text = readFileSync(file, 'utf8')
  // 2. HTTP outside lib/api.ts and lib/fleet.ts
  if (!HTTP_ALLOWED.has(rel)) {
    const re = /\b(fetch|new WebSocket)\(\s*([^,)\s]*)/g
    let m
    while ((m = re.exec(text))) {
      if (!m[2].startsWith('api.')) err(file, lineOf(text, m.index), `${m[1]}() outside lib/api.ts / lib/fleet.ts — add a wrapper there`)
    }
  }
