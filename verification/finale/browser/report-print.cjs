const { mkdirSync } = require('node:fs')
const assert = require('node:assert/strict')
const { chromium } = require(process.env.FINALE_PLAYWRIGHT || 'playwright')
const axe = process.env.FINALE_AXE || require.resolve('axe-core/axe.min.js')
const origin = process.env.FINALE_URL || 'http://127.0.0.1:13139'

async function main() {
  mkdirSync('.release-check', { recursive: true })
  const browser = await chromium.launch({ executablePath: process.env.FINALE_CHROME })
  try {
    for (const language of ['mr', 'hi', 'en']) {
      const page = await browser.newPage({ viewport: { width: 1366, height: 900 } })
      const errors = []
      page.on('pageerror', (error) => errors.push(error.message))
      await page.addInitScript((lang) => {
        localStorage.setItem('nagriksaathi.language', lang)
        window.print = () => { window.__printCalls = (window.__printCalls || 0) + 1 }
      }, language)
      await page.goto(origin)
      async function chat(trigger) {
        const [response] = await Promise.all([page.waitForResponse(
          (item) => new URL(item.url()).pathname === '/api/chat'), trigger()])
        assert.equal(response.status(), 200)
        return response.json()
      }
      async function send(message) {
        await page.locator('#message').fill(message)
        return chat(() => page.locator('.send-button').click())
      }
      const discovered = await chat(() => page.locator('.suggestion').first().click())
      assert.equal(discovered.candidate_assessments.length, 3)
      const noScheme = page.waitForResponse((item) => item.url().includes('/report?') && item.status() === 409)
      await page.locator('#preview-report').click()
      await noScheme
      await page.waitForFunction(() => /योजना|scheme/.test(document.querySelector('.report-sheet [role=status]')?.textContent))
      assert.equal(await page.locator('.report-export').count(), 0)
      await page.locator('.report-toolbar button').first().click()
      await send('Am I eligible for IGNOAPS?')
      if (language === 'mr') {
        for (const message of ['Maharashtra', 'I am 68 years old', 'I am on the BPL list', 'I receive no monthly assistance']) await send(message)
        const checklist = await send('Show my documents')
        assert.equal(checklist.checklist.scheme_id, 'ignoaps')
        await page.locator('.checklist input').first().check()
      }
      const fetchReport = page.waitForResponse((item) => item.url().includes('/report?') && item.status() === 200)
      await page.locator('#preview-report').click()
      const response = await fetchReport
      const data = await response.json()
      assert.deepEqual(data.assessment.status, language === 'mr' ? 'potentially_eligible' : 'insufficient_information')
      assert.equal(data.age, language === 'mr' ? 68 : null)
      assert.equal(await page.locator('main.report-page').getAttribute('lang'), language)
      await page.locator('.report-sources a').first().waitFor()
      assert.ok(await page.locator('.report-application a').count())
      if (language === 'mr') assert.match(await page.locator('.report-sheet').innerText(), /तयार म्हणून नोंदले/)
      for (const width of [1366, 320]) {
        await page.setViewportSize({ width, height: 900 })
        const fits = await page.evaluate(() => document.documentElement.scrollWidth === innerWidth)
        assert.equal(fits, true)
        await page.addScriptTag({ path: axe })
        const violations = await page.evaluate(async () => (await axe.run({
          runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] },
        })).violations.map(({ id }) => id))
        assert.deepEqual(violations, [], language + ' ' + width)
        await page.evaluate(() => window.scrollTo(0, 0))
        if (language === 'mr') await page.screenshot({ path: '.release-check/report-' + width + '.png' })
      }
      await page.emulateMedia({ media: 'print' })
      assert.equal(await page.locator('.report-sheet').isVisible(), false)
      await page.emulateMedia({ media: 'screen' })
      await page.locator('.report-export button').click()
      assert.equal(await page.evaluate(() => window.__printCalls), undefined)
      await page.locator('.report-buttons button').last().click()
      assert.equal(await page.evaluate(() => window.__printCalls), undefined)
      await page.locator('.report-export button').click()
      await page.locator('.report-buttons button').first().click()
      await page.waitForFunction(() => window.__printCalls === 1)
      await page.evaluate(() => document.fonts.ready)
      await page.emulateMedia({ media: 'print' })
      assert.equal(await page.locator('.report-toolbar').first().isVisible(), false)
      await page.pdf({ path: '.release-check/sample-' + language + '.pdf', preferCSSPageSize: true, printBackground: true })
      await page.emulateMedia({ media: 'screen' })
      await page.evaluate(() => dispatchEvent(new Event('afterprint')))
      await page.locator('.report-close').click()
      assert.equal(await page.locator('.report-sheet').count(), 0)
      if (language === 'mr') {
        assert.ok(await page.locator('.checklist').count())
        await send('My age is 61')
        await page.locator('#preview-report').click()
        await page.locator('.report-sources a').first().waitFor()
        assert.match(await page.locator('.report-facts').innerText(), /६१|61/)
        await page.evaluate(() => {
          const actual = Date.now
          Date.now = () => actual() + 2_000_000
          dispatchEvent(new Event('focus'))
        })
        await page.locator('.welcome').waitFor()
        assert.equal(await page.locator('.report-sheet').count(), 0)
      }
      assert.deepEqual(errors, [])
      await page.close()
    }
    console.log('F7 browser report checks passed: three languages, six viewport and axe checks, three A4 exports')
  } finally {
    await browser.close()
  }
}
main().catch((error) => { console.error(error); process.exitCode = 1 })
