import { expect, test, type Page } from '@playwright/test'

// The full agent flow against the seeded demo data. Tests that mutate
// data create their own ticket first, so the seed stays intact.
// Phase 3: the app is behind agent login (demo credentials, see README).

async function login(page: Page) {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Agent login' })).toBeVisible()
  await page.getByPlaceholder('sushil').fill('sushil')
  await page.getByPlaceholder('Your password').fill('resolvedesk-demo')
  await page.getByRole('button', { name: 'Log in' }).click()
  await expect(page.getByRole('heading', { name: 'Inbox' })).toBeVisible()
}

test('logged out: login page shows, API rejects, wrong password fails', async ({ page, request }) => {
  const api = await request.get('http://localhost:8000/api/tickets/')
  expect(api.status()).toBe(401)
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Agent login' })).toBeVisible()
  await page.getByPlaceholder('sushil').fill('sushil')
  await page.getByPlaceholder('Your password').fill('wrong-password')
  await page.getByRole('button', { name: 'Log in' }).click()
  await expect(page.getByText('Wrong username or password.')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Agent login' })).toBeVisible()
})

test('login shows current user and logout returns to login', async ({ page }) => {
  await login(page)
  await expect(page.getByText('@sushil · agent')).toBeVisible()
  await page.getByRole('button', { name: 'Log out' }).click()
  await expect(page.getByRole('heading', { name: 'Agent login' })).toBeVisible()
})

test('inbox loads tickets and opens a conversation', async ({ page }) => {
  await login(page)
  await expect(page.getByRole('heading', { name: 'Inbox' })).toBeVisible()
  await expect(page.getByText('Refund not received after 7 days').first()).toBeVisible()
  await page.getByText('Refund not received after 7 days').first().click()
  await expect(page.getByText('Priya Sharma · priya.sharma@gmail.com')).toBeVisible()
  // Similar tickets come from semantic search, and the UI says so.
  await expect(page.getByRole('heading', { name: 'Similar resolved tickets' })).toBeVisible()
  await expect(page.getByText(/embeddings \+ Qdrant/)).toBeVisible()
})

test('AI draft is generated with sources, used and sent', async ({ page }) => {
  await login(page)
  await page.getByRole('button', { name: 'Draft with AI' }).click()
  await expect(page.getByText('Suggested reply · grounded in your knowledge base'))
    .toBeVisible({ timeout: 30_000 })
  await expect(page.getByText(/Sources:/)).toBeVisible()
  await expect(page.getByText(/Semantic search \(embeddings \+ Qdrant\)/)).toBeVisible()
  await page.getByRole('button', { name: 'Use this reply' }).click()
  await expect(page.getByText('AI draft loaded')).toBeVisible()
  await page.getByRole('button', { name: 'Send reply' }).click()
  await expect(page.getByText('Reply sent')).toBeVisible()
})

test('new ticket shows classifier prediction, then resolves', async ({ page }) => {
  const stamp = Date.now()
  await login(page)
  await page.getByRole('button', { name: 'New ticket' }).click()
  await page.getByPlaceholder('Priya Sharma').fill('E2E Tester')
  await page.getByPlaceholder('priya@example.com').fill(`e2e-${stamp}@example.com`)
  await page.getByPlaceholder('Refund not received')
    .fill(`App crashes on checkout ${stamp}`)
  await page.getByPlaceholder(/Describe the problem/)
    .fill('The app closes every time I tap Pay on my Android phone.')
  await page.getByRole('button', { name: 'Create ticket' }).click()
  await expect(page.getByText(/predicted Bug \/ High/).first()).toBeVisible({ timeout: 15_000 })
  await expect(page.getByText(/Classifier predicted Bug/)).toBeVisible()
  await page.getByRole('button', { name: 'Resolve', exact: true }).click()
  await expect(page.getByText('Ticket resolved')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Reopen' })).toBeVisible()
})

test('analytics page renders Pandas numbers', async ({ page }) => {
  await login(page)
  await page.getByRole('button', { name: 'Analytics' }).click()
  await expect(page.getByRole('heading', { name: 'Analytics' })).toBeVisible()
  await expect(page.getByText('Tickets by category')).toBeVisible()
  await expect(page.getByText('Ticket volume, last 14 days')).toBeVisible()
  await expect(page.getByText('Avg. resolution', { exact: true })).toBeVisible()
})

test('knowledge base lists and opens articles', async ({ page }) => {
  await login(page)
  await page.getByRole('button', { name: 'Knowledge base' }).click()
  await expect(page.getByRole('heading', { name: 'Knowledge base' })).toBeVisible()
  await page.getByRole('button', { name: /Refund timelines/ }).click()
  await expect(page.getByText(/5 to 7 working days/)).toBeVisible()
})

test('AI quality page shows evaluation metrics', async ({ page }) => {
  await login(page)
  await page.getByRole('button', { name: 'AI quality' }).click()
  await expect(page.getByRole('heading', { name: 'AI quality' })).toBeVisible()
  // Either a previous run is shown, or we run one now.
  const runButton = page.getByRole('button', { name: /Run (again|evaluation)/ })
  await expect(runButton).toBeVisible()
  // Wait for the latest-run fetch to settle before deciding to run one.
  await expect(page.getByText(/Faithfulness|No evaluation has run yet/)).toBeVisible()
  if (await page.getByText('Faithfulness').count() === 0) {
    await runButton.click()
  }
  await expect(page.getByText('Faithfulness')).toBeVisible({ timeout: 60_000 })
  await expect(page.getByText('Context precision')).toBeVisible()
  await expect(page.getByText(/ragas-style-local/)).toBeVisible()
  await expect(page.getByText(/money back has not come/)).toBeVisible()
})

test('mobile viewport: list, open ticket, no horizontal overflow', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await login(page)
  await expect(page.getByRole('heading', { name: 'Inbox' })).toBeVisible()
  await page.getByText('Refund not received after 7 days').first().click()
  await expect(page.getByText('← Back to inbox')).toBeVisible()
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth)
  expect(overflow).toBeLessThanOrEqual(0)
})

test('customer page: instant answer deflects, no ticket created', async ({ page }) => {
  await page.goto('/help')
  await expect(page.getByRole('heading', { name: 'How can we help?' })).toBeVisible()
  await page.getByPlaceholder('Priya Sharma').fill('Demo Visitor')
  await page.getByPlaceholder('priya@example.com').fill(`visitor-${Date.now()}@example.com`)
  await page.getByPlaceholder(/How long does a refund/)
    .fill('How long does a refund take to come back to my bank account?')
  await page.getByRole('button', { name: 'Ask', exact: true }).click()
  await expect(page.getByText('Instant answer from our help articles'))
    .toBeVisible({ timeout: 30_000 })
  await expect(page.getByText(/working days/).first()).toBeVisible()
  await page.getByRole('button', { name: 'Yes, solved' }).click()
  await expect(page.getByText('No ticket was created')).toBeVisible()
})

test('customer page: unsolved question becomes a ticket in the inbox', async ({ page }) => {
  const stamp = Date.now()
  await page.goto('/help')
  await page.getByPlaceholder('Priya Sharma').fill('Demo Visitor')
  await page.getByPlaceholder('priya@example.com').fill(`visitor-${stamp}@example.com`)
  await page.getByPlaceholder(/How long does a refund/)
    .fill(`Can I exchange the size of my kurta for free? Case ${stamp}`)
  await page.getByRole('button', { name: 'Ask', exact: true }).click()
  await expect(page.getByText('Did this solve it?')).toBeVisible({ timeout: 30_000 })
  await page.getByRole('button', { name: 'No, I still need help' }).click()
  await expect(page.getByText(/support ticket has been created/)).toBeVisible({ timeout: 30_000 })
  // The agent sees it in the inbox.
  await login(page)
  await page.getByPlaceholder('Search tickets').fill(String(stamp))
  await expect(page.getByText(/exchange the size of my kurta/).first()).toBeVisible()
})

test('internal note and macro insert in the reply box', async ({ page }) => {
  const stamp = Date.now()
  await login(page)
  await page.getByText('Refund not received after 7 days').first().click()
  // Macro picker inserts editable text.
  await page.getByLabel('Insert a macro').selectOption({ label: 'Refund timeline' })
  await expect(page.getByPlaceholder(/Reply to/)).toHaveValue(/UPI and wallet refunds/)
  // Internal note is saved and labelled as agent-only.
  await page.getByRole('button', { name: 'Internal note', exact: true }).click()
  await page.getByPlaceholder(/Note for your team/)
    .fill(`Payments team confirmed the RRN, note ${stamp}`)
  await page.getByRole('button', { name: 'Save note' }).click()
  await expect(page.getByText('Internal note saved')).toBeVisible()
  await expect(page.getByText(/Internal note — the customer can't see this/).first()).toBeVisible()
  await expect(page.getByText(new RegExp(`note ${stamp}`))).toBeVisible()
})

test('knowledge base editor creates an indexed article', async ({ page }) => {
  const stamp = Date.now()
  await login(page)
  await page.getByRole('button', { name: 'Knowledge base' }).click()
  await page.getByRole('button', { name: 'New article' }).click()
  await page.getByPlaceholder(/Refund timelines/)
    .fill(`Festival delivery cut-off ${stamp}`)
  await page.getByPlaceholder(/Write the answer/)
    .fill('Orders placed after 6pm during the festival week ship the next '
      + 'morning. Express delivery pauses for two days around Diwali.')
  await page.getByRole('button', { name: 'Save article' }).click()
  await expect(page.getByText(/Saved and indexed/)).toBeVisible({ timeout: 30_000 })
  await expect(page.getByRole('button', { name: new RegExp(`Festival delivery cut-off ${stamp}`) }))
    .toBeVisible()
  // Clean up so the seed stays at 8 articles for other runs.
  page.on('dialog', (d) => d.accept())
  await page.getByRole('button', { name: 'Delete', exact: true }).click()
  await expect(page.getByText(/removed from search/)).toBeVisible()
})

test('analytics shows deflection, SLA and CSAT', async ({ page }) => {
  await login(page)
  await page.getByRole('button', { name: 'Analytics' }).click()
  await expect(page.getByText('AI deflection rate')).toBeVisible()
  await expect(page.getByText('First-response SLA')).toBeVisible()
  await expect(page.getByText('Customer rating (CSAT)')).toBeVisible()
  await expect(page.getByText(/solved without a ticket/)).toBeVisible()
})
