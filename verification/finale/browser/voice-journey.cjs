const { mkdirSync } = require('node:fs')
const assert = require('node:assert/strict')
const { chromium } = require(process.env.FINALE_PLAYWRIGHT || 'playwright')
const origin = process.env.FINALE_URL || 'http://127.0.0.1:13139'
const mode = process.argv[2]

function wav(seconds) {
  const sampleRate = 16000
  const samples = Math.floor(sampleRate * seconds)
  const data = Buffer.alloc(44 + samples * 2)
  data.write('RIFF', 0)
  data.writeUInt32LE(data.length - 8, 4)
  data.write('WAVEfmt ', 8)
  data.writeUInt32LE(16, 16)
  data.writeUInt16LE(1, 20)
  data.writeUInt16LE(1, 22)
  data.writeUInt32LE(sampleRate, 24)
  data.writeUInt32LE(sampleRate * 2, 28)
  data.writeUInt16LE(2, 32)
  data.writeUInt16LE(16, 34)
  data.write('data', 36)
  data.writeUInt32LE(samples * 2, 40)
  for (let index = 0; index < samples; index++) data.writeInt16LE(Math.sin(index / 10) * 1700, 44 + index * 2)
  return data
}

async function main() {
  mkdirSync('.release-check', { recursive: true })
  const browser = await chromium.launch({ executablePath: process.env.FINALE_CHROME, args: ['--mute-audio'] })
  const page = await browser.newPage({ viewport: { width: 1280, height: 860 }, locale: 'en-IN' })
  const probe = { stt: 0, tts: 0 }
  const errors = []
  let transcript
  let key
  try {
    page.on('pageerror', (cause) => errors.push(cause.message))
    await page.addInitScript(() => {
      window.__voice = { opens: 0, active: 0, overlap: 0, releases: 0, prints: 0 }
      window.print = () => { window.__voice.prints++ }
      navigator.mediaDevices.getUserMedia = async () => {
        const counts = window.__voice
        counts.opens++
        counts.overlap += counts.active
        counts.active++
        const context = new AudioContext()
        await context.resume()
        const destination = context.createMediaStreamDestination()
        const oscillator = context.createOscillator()
        const gain = context.createGain()
        gain.gain.value = .08
        oscillator.connect(gain).connect(destination)
        oscillator.start(context.currentTime + .4)
        oscillator.stop(context.currentTime + 1.05)
        const track = destination.stream.getAudioTracks()[0]
        const stop = track.stop.bind(track)
        track.stop = () => {
          if (track.readyState === 'ended') return
          stop()
          counts.active--
          counts.releases++
          void context.close()
        }
        return destination.stream
      }
    })
    await page.route('**/api/voice/status', (route) => route.fulfill({ json: {
      transcription_available: true, synthesis_available: true,
      max_audio_seconds: 25, max_audio_bytes: 2097152, audio_types: ['audio/webm'],
    } }))
    await page.route((url) => url.pathname === '/api/voice/transcribe', (route) => {
      assert.ok(route.request().postDataBuffer()?.length)
      assert.ok(transcript)
      probe.stt++
      return route.fulfill({ json: { transcript, language: 'mr' } })
    })
    const speak = wav(1.15)
    await page.route((url) => url.pathname === '/api/voice/synthesize', async (route) => {
      assert.equal(await page.evaluate(() => window.__voice.active), 0)
      assert.ok(route.request().postDataJSON().conversation_id)
      probe.tts++
      return route.fulfill({ body: speak, contentType: 'audio/wav' })
    })
    await page.goto(origin)
    await page.locator('.suggestion').first().waitFor()
    await page.getByRole('button', { name: /^Language:/ }).click()
    await page.getByRole('menuitemradio', { name: 'मराठी' }).click()
    assert.equal(await page.locator('html').getAttribute('lang'), 'mr')

    async function chat(trigger) {
      const [response] = await Promise.all([
        page.waitForResponse((item) => new URL(item.url()).pathname === '/api/chat'),
        trigger(),
      ])
      assert.equal(response.status(), 200)
      const body = await response.json()
      key ??= body.conversation_id
      assert.equal(body.conversation_id, key)
      return body
    }
    async function send(text) {
      await page.locator('#message').fill(text)
      return chat(() => page.locator('.send-button').click())
    }
    if (mode === 'f7') {
      await chat(() => page.locator('.suggestion').first().click())
      await send('Am I eligible for IGNOAPS?')
      await page.locator('.open-voice').click()
      transcript = 'माझ्या पात्रतेचा रिपोर्ट दाखवा'
    } else {
      transcript = 'मला कोणती पेन्शन योजना मिळू शकते?'
      await page.screenshot({ path: '.release-check/finale-welcome.png' })
    }

    assert.equal(await page.evaluate(() => window.__voice.opens), 0)
    assert.equal(await page.locator('.loop-start').isDisabled(), true)
    await page.locator('.voice-panel .consent input').check()
    await page.locator('.loop-start').click()
    async function voice(expectedAction, expectPlayback = true, next) {
      const review = page.locator('.review button[type=submit]')
      await review.waitFor({ timeout: 12000 })
      assert.equal(await page.evaluate(() => window.__voice.active), 0)
      const stt = probe.stt
      const response = await chat(() => review.click())
      assert.equal(response.language, 'mr')
      if (expectedAction) assert.equal(response.ui_actions?.[0]?.type, expectedAction)
      if (next) transcript = next
      if (expectPlayback) {
        await page.locator('.voice-panel[data-phase=speaking]').waitFor()
        assert.equal(await page.evaluate(() => window.__voice.active), 0)
        assert.equal(probe.stt, stt)
      }
      return response
    }

    if (mode !== 'f7') {
      const initial = await voice('open_recommendations', true, 'माझं वय ६८ वर्षं आहे.')
      assert.equal(initial.candidate_assessments.length, 3)
      assert.match(initial.suggested_next_question, /वय/)
      await page.locator('.loop-interrupt').click()
      for (const next of ['मी महाराष्ट्रात राहतो.', 'हो', 'नाही', '२०', 'दुसरी योजना दाखवा']) {
        await voice('open_recommendations', true, next)
      }
      await page.screenshot({ path: '.release-check/finale-recommendations.png' })
      const selected = await voice('open_assessment', true, 'कारण सांगा')
      assert.equal(selected.active_scheme_id, 'ignoaps')
      assert.equal(selected.eligibility.status, 'potentially_eligible')
      const why = await voice('open_assessment', true, 'माझी पात्रता दाखवा')
      assert.equal(why.eligibility.status, selected.eligibility.status)
      const explained = await voice('open_assessment', true, 'कागदपत्रे दाखवा')
      assert.ok(explained.eligibility.criteria.some((item) => item.status === 'satisfied'))
      const direct = await page.request.post(origin + '/api/eligibility/check', { data: {
        scheme_id: selected.active_scheme_id, applicant: { state: 'Maharashtra', age: 68, is_bpl: true,
          has_other_monthly_government_benefit: false, maharashtra_residency_years: 20 },
      } })
      assert.equal(direct.status(), 200)
      assert.deepEqual(explained.eligibility, await direct.json())
      const docs = await voice('open_checklist', true, 'माझा अहवाल तयार करा')
      assert.equal(docs.checklist.scheme_id, selected.active_scheme_id)
      assert.ok(docs.sources.length)
      await page.screenshot({ path: '.release-check/finale-checklist.png' })
    }
    const action = await voice('open_report', false)
    assert.equal(action.intent, 'prepare_report')
    await page.locator('.report-sources a').first().waitFor()
    assert.equal(await page.evaluate(() => window.__voice.active), 0)
    const before = await page.evaluate(() => window.__voice.opens)
    await page.locator('.report-export button').click()
    assert.equal(await page.evaluate(() => window.__voice.prints), 0)
    await page.locator('.report-buttons button').first().click()
    await page.waitForFunction(() => window.__voice.prints === 1)
    await page.evaluate(() => dispatchEvent(new Event('afterprint')))
    await page.locator('.report-close').click()
    assert.equal(await page.evaluate(() => window.__voice.opens), before)
    if (mode !== 'f7') {
      transcript = 'नवीन संवाद सुरू करा'
      await page.locator('.loop-start').click()
      await voice('request_reset_confirmation', false)
      await page.locator('dialog[open]').waitFor()
      assert.equal((await page.request.get(origin + '/api/conversations/' + key)).status(), 204)
      const removed = page.waitForResponse((item) => item.request().method() === 'DELETE')
      await page.locator('dialog[open] .primary-button').click()
      await page.locator('.welcome').waitFor()
      assert.equal((await removed).status(), 204)
      assert.equal((await page.request.get(origin + '/api/conversations/' + key)).status(), 404)
    }
    const counts = await page.evaluate(() => window.__voice)
    assert.equal(counts.overlap, 0)
    assert.equal(counts.active, 0)
    assert.equal(counts.opens, counts.releases)
    assert.deepEqual(errors, [])
    console.log(JSON.stringify({ mode, ...probe, ...counts }))
  } finally {
    await browser.close()
  }
}

main().catch((error) => { console.error(error); process.exitCode = 1 })
