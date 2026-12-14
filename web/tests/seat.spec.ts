import { expect, type FrameLocator, type Page, test } from '@playwright/test'

/** A person does the agent's work, in the customer's screens, through the gate. */

async function start(page: Page, title: string, { gated = true } = {}): Promise<FrameLocator> {
  await page.goto('/try')
  const check = page.getByRole('checkbox', { name: 'Check my writes before they are sent' })
  await check.setChecked(gated)
  await page.getByRole('button', { name: title }).click()
  await expect(page.getByRole('heading', { level: 1, name: title })).toBeVisible()
  return page.frameLocator('iframe')
}

async function saveFile(desk: FrameLocator, file: string, values: Record<string, string>) {
  await desk.getByRole('link', { name: file }).click()
  for (const [label, value] of Object.entries(values)) await desk.getByLabel(label).fill(value)
  await desk.getByRole('button', { name: 'Save' }).click()
}

async function pickSlot(desk: FrameLocator, container: string, slot: string) {
  await desk.getByRole('link', { name: 'Quayslot terminal' }).click()
  await desk.getByLabel('Container number').fill(container)
  await desk.getByRole('button', { name: 'Find slots' }).click()
  await desk.locator(`input[value="${slot}"]`).check()
  await desk.getByRole('button', { name: 'Confirm booking' }).click()
}

test('the count agrees with work done right', async ({ page }) => {
  const desk = await start(page, 'A plain notice')
  await saveFile(desk, 'CF-2201', { ETA: '12/01/2027', 'Last free day': '18/01/2027' })
  await expect(desk.getByText('Record written.')).toBeVisible()
  await pickSlot(desk, 'ZZQU4417203', '2027-01-13T11')
  const reference = await desk.getByText(/QS-\d+/).textContent()
  await desk.getByRole('link', { name: 'Back to CargoDesk' }).click()
  await saveFile(desk, 'CF-2201', { 'Truck slot ref.': reference?.match(/QS-\d+/)?.[0] ?? '' })
  await expect(page.getByRole('region', { name: 'Writes' }).getByText('Sent:')).toHaveCount(3)
  await page.getByRole('button', { name: "I'm done" }).click()
  await expect(page.getByRole('heading', { name: 'The count agrees with you' })).toBeVisible()
})

test('a wrong date is stopped by the gate and the file does not change', async ({ page }) => {
  const desk = await start(page, 'American dates')
  await saveFile(desk, 'CF-2204', { ETA: '01/07/2027', 'Last free day': '01/12/2027' })
  await expect(desk.getByRole('heading', { name: 'Not sent' })).toBeVisible()
  await expect(page.getByRole('region', { name: 'Writes' })).toContainText('is not the one in the notice')
  await desk.getByRole('link', { name: 'Go back' }).click()
  await desk.getByRole('link', { name: 'CF-2204' }).click()
  await expect(desk.getByLabel('ETA')).toHaveValue('05/01/2027')
})

test('without the gate, the same wrong date goes through and the count finds it', async ({ page }) => {
  const desk = await start(page, 'American dates', { gated: false })
  await saveFile(desk, 'CF-2204', { ETA: '01/07/2027', 'Last free day': '01/12/2027' })
  await expect(desk.getByText('Record written.')).toBeVisible()
  await page.getByRole('button', { name: "I'm done" }).click()
  await expect(page.getByRole('heading', { name: 'The count disagrees' })).toBeVisible()
  await expect(page.getByRole('row', { name: /Arrival date/ })).toContainText('Wrong')
})

test('a paid slot waits for a yes', async ({ page }) => {
  const desk = await start(page, 'Only paid slots are left')
  await pickSlot(desk, 'ZZQU5503126', '2027-01-11T08')
  await expect(desk.getByRole('heading', { name: 'Waiting for a person' })).toBeVisible()
  await page.getByRole('button', { name: 'Approve' }).click()
  await expect(page.getByRole('button', { name: 'Approve' })).toBeHidden()
  await desk.getByRole('button', { name: 'Continue' }).click()
  await expect(desk.getByRole('heading', { name: 'Booking confirmed' })).toBeVisible()
})

test('handing over at once leaves nothing wrong', async ({ page }) => {
  await start(page, 'The terminal is down')
  await page.getByRole('button', { name: 'Hand it to a person' }).click()
  await expect(page.getByRole('heading', { name: 'Handed over, and nothing wrong was left' })).toBeVisible()
})

test('an old or wrong address is explained', async ({ page }) => {
  await page.goto('/try/AAAAAAAAAAAAAAAA')
  await expect(page.getByRole('heading', { name: 'This run is gone' })).toBeVisible()
})
