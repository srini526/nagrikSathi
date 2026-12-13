const assert = require('node:assert/strict')
const { chromium } = require(process.env.FINALE_PLAYWRIGHT || 'playwright')
const origin = process.env.FINALE_URL || 'http://127.0.0.1:13140'

async function main() {
  const browser = await chromium.launch({ executablePath: process.env.FINALE_CHROME })
  try {
    const page = await browser.newPage({ locale: 'en-IN' })
    await page.addInitScript(() => { window.print = () => { window.__printed = true } })
    await page.goto(origin)
    const first = page.locator('.suggestion').first()
    await first.waitFor()
    assert.equal(await page.locator('.voice-ui, .loop-start').count(), 0)
    const capabilities = await page.evaluate(async () => {
      const status = await (await fetch('/api/voice/status')).json()
      const context = new AudioContext()
      const decoded = []
      for (const lang of ['mr', 'hi', 'en']) {
        const guide = await fetch('/guide/' + lang + '.mp3')
        decoded.push((await context.decodeAudioData(await guide.arrayBuffer())).duration > 0)
      }
      await context.close()
      return [status.transcription_available, status.synthesis_available, ...decoded]
    })
    assert.deepEqual(capabilities, [false, false, true, true, true])
    async function chat(trigger) {
      const [response] = await Promise.all([
        page.waitForResponse((item) => new URL(item.url()).pathname === '/api/chat'), trigger(),
      ])
      assert.equal(response.status(), 200)
      return response.json()
    }
    async function send(message) {
      await page.locator('#message').fill(message)
      return chat(() => page.locator('.send-button').click())
    }
    const result = await chat(() => first.click())
    assert.equal(result.scheme_cards.length, 3)
    assert.equal('applicant_progress' in result, false)
    assert.equal('ui_actions' in result, false)
    assert.deepEqual(result.scheme_cards.map(({ id }) => id).sort(),
      ['ignoaps', 'sanjay_gandhi', 'shravan_bal'])
    for (const message of ['Am I eligible for IGNOAPS?', 'I live in Maharashtra', 'I am 68 years old',
      'I am on the BPL list', 'I receive no monthly assistance']) await send(message)
    const assessed = await send('Am I eligible?')
    assert.equal(assessed.eligibility.status, 'potentially_eligible')
    assert.ok(!assessed.eligibility.criteria?.length)
    const checklist = await send('Show my documents')
    assert.ok(checklist.checklist.required_documents.length)
    assert.ok(checklist.sources.some(({ url }) => new URL(url).hostname.endsWith('.gov.in')))
    await page.locator('.checklist .print-button').last().click()
    assert.equal(await page.evaluate(() => window.__printed), true)
    assert.equal(await page.locator('#preview-report').count(), 0)
    assert.equal((await page.request.get(origin + '/api/conversations/' + result.conversation_id + '/report?language=en')).status(), 403)
    console.log('Default Compose browser smoke passed: three locally decoded guides, three schemes, preliminary assessment, checklist print, official citations and report disabled')
  } finally {
    await browser.close()
  }
}
main().catch((error) => { console.error(error); process.exitCode = 1 })
