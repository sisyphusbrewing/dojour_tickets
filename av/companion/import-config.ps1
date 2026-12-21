# Loads the Sisyphus Stream Deck config into Companion with no clicks.
#
#   powershell -ExecutionPolicy Bypass -File import-config.ps1          # back up, merge main, import, verify
#   powershell -ExecutionPolicy Bypass -File import-config.ps1 -DryRun  # same, but stop before importing
#
# It replaces only the buttons, and creates any custom variable the deck needs that is missing.
# Connections, surfaces, existing custom variables (govee_key) and
# user settings stay as they are, so the deck never disconnects and no secret is rewritten.
# Importing does not press any key. Roll back with -File <a companion-backup-*.companionconfig>.
param(
    [switch]$DryRun,
    [string]$File,
    [string]$Ref = 'main',
    [string]$Companion = 'http://192.168.86.42:8000'
)
$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

# Decks that are locked to their own pages. Sam, Dec 16 2026: "The front bar stream deck shouldn't be
# able to do stuff to the comedy show". Companion remembers a deck's pages by an internal page id, and
# every load gives pages 2 and up new ids, so after a load the front bar deck forgot its pages and sat
# on HOME, the comedy show's page (found Dec 21 2026). So after each load this script puts every deck
# listed here back on its page, by page NUMBER, and fails if it did not stick. Every other deck goes
# back to the page number it was on before the load.
$lockedSurfaces = @(
    @{ id = 'streamdeck:AB8JA6221J8WWJ'; name = 'Front bar Neo';  page = 10; allowed = @(10, 11) },
    @{ id = 'streamdeck:ABXIA624137F2L'; name = 'Front bar dock'; page = 10; allowed = @(10, 11) }
)

$node = Get-ChildItem "$env:ProgramFiles\Companion\resources\node-runtimes\*\node.exe" | Sort-Object FullName | Select-Object -Last 1
if (-not $node) { throw 'Companion node runtime not found' }

$stamp = Get-Date -Format 'yyyy-MM-dd_HHmm'
$dl = "$env:USERPROFILE\Downloads"
$backup = "$dl\companion-backup-$stamp.companionconfig"
$merged = "$dl\sisyphus-deck-merged-$stamp.companionconfig"
$work = Join-Path $env:TEMP "companion-import-$stamp"
New-Item -ItemType Directory -Force $work | Out-Null

$live = Invoke-WebRequest -UseBasicParsing "$Companion/int/export/full?format=json" -TimeoutSec 30
[IO.File]::WriteAllBytes($backup, $live.Content)
"Backup: $backup"

$deck = $File
if (-not $deck) {
    $deck = "$work\repo-deck.companionconfig"
    Invoke-WebRequest -UseBasicParsing "https://raw.githubusercontent.com/sisyphusbrewing/dojour_tickets/$Ref/av/companion/sisyphus-deck.companionconfig" -OutFile $deck -TimeoutSec 30
}

$js = @'
const fs = require('fs'), crypto = require('crypto')
const [backupPath, deckPath, mergedPath, url, dryRun, lockedPath] = process.argv.slice(2)
const read = (p) => JSON.parse(fs.readFileSync(p, 'utf8'))
const fail = (m) => { console.error('FAILED: ' + m); process.exit(1) }

// Merge: live config with the deck's pages, mapping deck connection labels to live ids.
function merge(current, deckText) {
	const idByLabel = {}
	for (const [id, inst] of Object.entries(current.instances)) idByLabel[inst.label] = id
	for (const [key, inst] of Object.entries(JSON.parse(deckText).instances || {})) {
		const liveId = idByLabel[inst.label]
		if (!liveId) fail(`no live connection labelled ${inst.label}`)
		deckText = deckText.replace(new RegExp(`"connectionId"(\\s*):(\\s*)"${key}"`, 'g'), `"connectionId":"${liveId}"`)
	}
	const deck = JSON.parse(deckText)
	const merged = { ...current, pages: deck.pages, custom_variables: { ...current.custom_variables } }
	for (const [name, v] of Object.entries(deck.custom_variables || {})) {
		if (!merged.custom_variables[name]) merged.custom_variables[name] = v
	}
	return merged
}

// What a button does, ignoring style and ids, so layered and plain buttons compare equal.
const strip = (a) => ({ def: a.definitionId, conn: a.connectionId, opt: a.options, kids: Object.values(a.children || {}).map((l) => l.map(strip)) })
function behaviour(cfg) {
	const out = {}
	for (const [n, pg] of Object.entries(cfg.pages))
		for (const [r, row] of Object.entries(pg.controls || {}))
			for (const [c, b] of Object.entries(row || {})) {
				const sets = {}
				for (const [s, step] of Object.entries(b.steps || {}))
					for (const [k, acts] of Object.entries(step.action_sets || {})) if (acts && acts.length) sets[`${s}.${k}`] = acts.map(strip)
				out[`${n}/${r}/${c}`] = JSON.stringify(sets)
			}
	return out
}
const diffKeys = (a, b) => [...new Set([...Object.keys(a), ...Object.keys(b)])].filter((k) => (a[k] || '{}') !== (b[k] || '{}'))

// tRPC over websocket. pendingImport lives on the socket, so everything uses one connection.
function connect() {
	const ws = new WebSocket(url.replace(/^http/, 'ws') + '/trpc')
	let nextId = 1
	const waiting = new Map(), subs = new Map()
	ws.onmessage = (e) => {
		if (e.data === 'PING') return ws.send('PONG')
		const m = JSON.parse(e.data)
		if (m.error && waiting.has(m.id)) { waiting.get(m.id).reject(new Error(m.error.message)); waiting.delete(m.id); return }
		if (subs.has(m.id)) { if (m.result && m.result.type !== 'started' && m.result.type !== 'stopped') subs.get(m.id)(m.result.data); return }
		if (waiting.has(m.id)) { waiting.get(m.id).resolve(m.result ? m.result.data : undefined); waiting.delete(m.id) }
	}
	const call = (method, path, input) => new Promise((resolve, reject) => {
		const id = nextId++
		waiting.set(id, { resolve, reject })
		ws.send(JSON.stringify({ id, jsonrpc: '2.0', method, params: { path, input } }))
	})
	const subscribe = (path, input, fn) => {
		const id = nextId++
		subs.set(id, fn)
		ws.send(JSON.stringify({ id, jsonrpc: '2.0', method: 'subscription', params: { path, input } }))
		return () => { subs.delete(id); ws.send(JSON.stringify({ id, jsonrpc: '2.0', method: 'subscription.stop' })) }
	}
	return new Promise((resolve, reject) => {
		ws.onopen = () => resolve({ ws, mutate: (p, i) => call('mutation', p, i), query: (p, i) => call('query', p, i), subscribe })
		ws.onerror = () => reject(new Error('websocket failed'))
	})
}

const firstValue = (rpc, path) => new Promise((resolve, reject) => {
	const t = setTimeout(() => reject(new Error('no data from ' + path)), 5000)
	const stop = rpc.subscribe(path, undefined, (d) => { clearTimeout(t); stop(); resolve(d) })
})

async function deckStatus(rpc) {
	const data = await firstValue(rpc, 'surfaces.watchSurfaces')
	return Object.values(data[0].info).flatMap((g) => g.surfaces || []).map((s) => `${s.type} ${s.isConnected ? 'connected' : 'OFFLINE'}`)
}

// Surface pages. Companion stores a surface's pages by page id, and an import gives pages 2+ new ids,
// so everything here works in page NUMBERS: read them before the import, put them back after.
const locked = lockedPath ? [].concat(read(lockedPath)) : []
const numberById = (cfg) => Object.fromEntries(Object.entries(cfg.pages).map(([n, pg]) => [pg.id, Number(n)]))
// Each surface on its own (auto group) and each manual group: [id, groupConfig].
function pageHolders(cfg) {
	const out = []
	for (const [id, s] of Object.entries(cfg.surfaces || {})) if (s && s.groupConfig && !(s.config && s.config.groupId)) out.push([id, s.groupConfig])
	for (const [id, g] of Object.entries(cfg.surfaceGroups || {})) if (g) out.push([id, g])
	return out
}
function pagesBefore(live) {
	const num = numberById(live)
	const out = {}
	for (const [id, g] of pageHolders(live))
		out[id] = { last: num[g.last_page_id], startup: num[g.startup_page_id], allowed: (g.allowed_page_ids || []).map((p) => num[p]) }
	return out
}
const sameSet = (a, b) => a.length === b.length && [...a].sort().join() === [...b].sort().join()

async function restoreSurfacePages(rpc, before) {
	const now = await (await fetch(url + '/int/export/full?format=json')).json()
	const idOf = (n) => (now.pages[String(n)] || {}).id
	const holders = Object.fromEntries(pageHolders(now))
	const connected = new Set(Object.values((await firstValue(rpc, 'surfaces.watchSurfaces'))[0].info).flatMap((g) => g.surfaces || []).filter((s) => s.isConnected).map((s) => s.id))
	const set = async (id, key, value) => {
		const why = await rpc.mutate('surfaces.groupSetConfigKey', { groupId: id, key, value })
		if (why) throw new Error(`${key}: ${why}`)
	}
	for (const s of locked) {
		if (!holders[s.id]) { console.log(`WARNING: ${s.name} (${s.id}) is not known to Companion; its pages were not set`); continue }
		if (!connected.has(s.id)) console.log(`WARNING: ${s.name} is offline; setting its pages anyway`)
		const pages = [s.page, ...s.allowed]
		if (pages.some((n) => !idOf(n))) fail(`${s.name} needs page ${pages.find((n) => !idOf(n))}, which does not exist`)
		try {
			await set(s.id, 'allowed_page_ids', s.allowed.map(idOf))
			await set(s.id, 'restrict_pages', true)
			await set(s.id, 'startup_page_id', idOf(s.page))
			await set(s.id, 'use_last_page', false)
			await set(s.id, 'last_page_id', idOf(s.page))
		} catch (e) { console.log(`WARNING: could not set pages for ${s.name}: ${e.message}`) }
	}
	const lockedIds = new Set(locked.map((s) => s.id))
	for (const [id, was] of Object.entries(before)) {
		if (lockedIds.has(id) || !holders[id]) continue
		try {
			const allowed = was.allowed.filter((n) => idOf(n)).map(idOf)
			if (allowed.length) await set(id, 'allowed_page_ids', allowed)
			if (idOf(was.startup)) await set(id, 'startup_page_id', idOf(was.startup))
			if (idOf(was.last)) await set(id, 'last_page_id', idOf(was.last))
		} catch (e) { console.log(`WARNING: could not put ${id} back on page ${was.last}: ${e.message}`) }
	}
	await new Promise((r) => setTimeout(r, 1000))
}

// Fails if a locked surface that Companion knows is not on its page and limited to its pages.
function checkSurfacePages(after, before) {
	const num = numberById(after)
	const holders = Object.fromEntries(pageHolders(after))
	for (const s of locked) {
		const g = holders[s.id]
		if (!g) continue
		const allowed = (g.allowed_page_ids || []).map((p) => num[p])
		if (num[g.last_page_id] !== s.page || num[g.startup_page_id] !== s.page || g.restrict_pages !== true || !sameSet(allowed, s.allowed))
			fail(`${s.name} is NOT locked to its pages: on page ${num[g.last_page_id]}, start-up ${num[g.startup_page_id]}, restricted ${g.restrict_pages}, allowed [${allowed}]; wanted page ${s.page}, allowed [${s.allowed}]`)
		console.log(`${s.name}: on page ${s.page}, start-up ${s.page}, limited to pages ${s.allowed.join(' and ')}`)
	}
	const lockedIds = new Set(locked.map((s) => s.id))
	for (const [id, was] of Object.entries(before)) {
		if (lockedIds.has(id) || !holders[id]) continue
		const nowOn = num[holders[id].last_page_id]
		if (was.last && nowOn !== was.last) console.log(`WARNING: ${id} was on page ${was.last}, is now on page ${nowOn}`)
		else console.log(`${id}: back on page ${nowOn}`)
	}
}

async function main() {
	const live = read(backupPath)
	const surfacePagesBefore = pagesBefore(live)
	console.log('Surface pages before: ' + Object.entries(surfacePagesBefore).map(([id, p]) => `${id} on ${p.last ?? 'unknown'}`).join(', '))
	const merged = merge(live, fs.readFileSync(deckPath, 'utf8'))
	const text = JSON.stringify(merged)
	fs.writeFileSync(mergedPath, text)

	const before = behaviour(live), wanted = behaviour(merged)
	const changes = diffKeys(before, wanted)
	console.log('Buttons changing: ' + (changes.join(' ') || 'none'))

	const rpc = await connect()
	console.log('Surfaces: ' + (await deckStatus(rpc)).join(', '))

	const bytes = Buffer.from(text)
	const sessionId = await rpc.mutate('importExport.prepareImport.start', { name: 'deck.companionconfig', size: bytes.length })
	for (let offset = 0; offset < bytes.length; offset += 512 * 1024) {
		const data = bytes.subarray(offset, offset + 512 * 1024).toString('base64')
		await rpc.mutate('importExport.prepareImport.uploadChunk', { sessionId, offset, data })
	}
	const sha1 = crypto.createHash('sha1').update(bytes).digest('hex')
	const res = await rpc.mutate('importExport.prepareImport.complete', { sessionId, expectedChecksum: sha1, userData: null })
	const [err, info] = Array.isArray(res) ? res : [null, res]
	if (err) fail('Companion rejected the file: ' + err)
	console.log(`Companion parsed it: type ${info.type}, ${Object.keys(info.pages || {}).length} pages`)

	if (dryRun === 'true') {
		await rpc.mutate('importExport.abort')
		console.log('Dry run: nothing imported.')
		rpc.ws.close()
		return
	}

	// New custom variables the deck needs (e.g. stage_look, Nov 5 2026). The import leaves custom
	// variables alone so govee_key is never touched, so create only the missing ones here.
	const deckVars = JSON.parse(fs.readFileSync(deckPath, 'utf8')).custom_variables || {}
	for (const [name, v] of Object.entries(deckVars)) {
		if (live.custom_variables[name]) continue
		const why = await rpc.mutate('customVariables.create', { name, defaultVal: String(v.defaultValue ?? '') })
		if (why) fail(`could not create custom variable ${name}: ${why}`)
		if (v.description) await rpc.mutate('customVariables.setDescription', { name, description: v.description })
		console.log(`Created custom variable ${name}`)
	}

	let task
	const stop = rpc.subscribe('importExport.importExportTaskStatus', undefined, (d) => { task = d })
	const { runId } = await rpc.mutate('importExport.importFull', { config: {
		buttons: 'reset-and-import',
		surfaces: { known: 'unchanged', instances: 'unchanged', remote: 'unchanged' },
		triggers: 'unchanged', customVariables: 'unchanged', expressionVariables: 'unchanged',
		connections: 'unchanged', userconfig: 'unchanged', imageLibrary: 'unchanged',
	} })
	const start = Date.now()
	while (!(task && task.runId === runId && task.status === 'completed')) {
		if (Date.now() - start > 60000) fail('import did not finish within 60s')
		await new Promise((r) => setTimeout(r, 250))
	}
	stop()
	if (task.error) fail('import error: ' + task.error)
	await new Promise((r) => setTimeout(r, 3000))

	// The import gave pages 2+ new ids, so put every surface back on its page number.
	await restoreSurfacePages(rpc, surfacePagesBefore)

	// Verify against a fresh export.
	const after = await (await fetch(url + '/int/export/full?format=json')).json()
	checkSurfacePages(after, surfacePagesBefore)
	const off = diffKeys(behaviour(after), wanted)
	if (off.length) fail('buttons do not match after import: ' + off.join(' '))
	if (Object.keys(after.pages).length !== Object.keys(merged.pages).length) fail('page count changed')
	for (const name of Object.keys(live.custom_variables)) {
		if (JSON.stringify(after.custom_variables[name]) !== JSON.stringify(live.custom_variables[name])) fail(`custom variable ${name} changed`)
	}
	const conns = (j) => Object.keys(j.instances).sort().join()
	if (conns(after) !== conns(live)) fail('connections changed')
	console.log(`Verified: ${Object.keys(wanted).length} buttons match, custom variables and connections unchanged`)
	console.log('Surfaces: ' + (await deckStatus(rpc)).join(', '))
	const health = (await firstValue(rpc, 'instances.statuses.watch')).statuses
	const bad = Object.keys(live.instances).filter((id) => live.instances[id].enabled !== false && health[id] && health[id].category !== 'good')
	console.log('Connections not healthy: ' + (bad.map((id) => live.instances[id].label).join(', ') || 'none'))
	rpc.ws.close()
}
main().then(() => process.exit(0), (e) => fail(e.stack || e.message))
'@
$jsPath = "$work\import.js"
[IO.File]::WriteAllText($jsPath, $js, (New-Object Text.UTF8Encoding($false)))

$lockedPath = "$work\locked-surfaces.json"
[IO.File]::WriteAllText($lockedPath, (ConvertTo-Json -InputObject $lockedSurfaces -Depth 5), (New-Object Text.UTF8Encoding($false)))

& $node.FullName $jsPath $backup $deck $merged $Companion ([string][bool]$DryRun).ToLower() $lockedPath
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
"Merged file: $merged"
