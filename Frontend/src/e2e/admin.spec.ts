import { expect, expectNoPageOverflow, signIn, staffEmail, submitLogin, test } from './fixtures';

test('requires a valid verification code before issuing a staff session', async ({ page }) => {
  await page.goto('/admin-login');
  await expect(page).toHaveURL(/\/login$/);
  await submitLogin(page, staffEmail);
  await expect(page).toHaveURL(/\/admin-mfa$/);
  await page.getByLabel('Six-digit code').fill('654321');
  await page.getByRole('button', { name: 'Verify and continue' }).click();
  await expect(page.getByText('Invalid two-factor authentication code.')).toBeVisible();
  await page.getByLabel('Six-digit code').fill('123456');
  await page.getByRole('button', { name: 'Verify and continue' }).click();
  await expect(page.getByRole('heading', { name: 'Your business, at a glance.' })).toBeVisible();
});

test('keeps the admin dashboard and company navigation usable', async ({ page, isMobile }) => {
  await signIn(page, 'staff');
  await expect(page.getByText('Total companies', { exact: true })).toBeVisible();
  await expectNoPageOverflow(page);
  if (isMobile) await page.getByRole('button', { name: 'Open navigation' }).click();
  await page.getByRole('navigation', { name: 'Admin navigation' }).getByRole('link', { name: 'Companies' }).click();
  await expect(page.getByRole('heading', { name: 'Companies', exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Example Logistics', exact: true })).toBeVisible();
  await expectNoPageOverflow(page);
});

test('opens staff billing, audit, and branding pages', async ({ page }) => {
  test.slow();
  await signIn(page, 'staff');
  for (const [path, title] of [
    ['/admin-console/plans', 'Plans & features'],
    ['/admin-console/subscriptions', 'Subscriptions'],
    ['/admin-console/payments', 'Payments'],
    ['/admin-console/audit-logs', 'Admin audit log'],
    ['/admin-console/white-label', 'White Label Configuration'],
  ]) {
    await page.goto(path);
    await expect(page.getByRole('heading', { name: title, exact: true }).first()).toBeVisible();
    if (path.endsWith('/payments')) await expect(page.getByRole('grid')).toHaveCount(3);
    await expectNoPageOverflow(page);
  }
  await page.getByLabel('Company', { exact: true }).selectOption('company-1');
  await expect(page.getByRole('tab', { name: 'Branding' })).toBeVisible();
  await expect(page.getByText('Company Name', { exact: true })).toBeVisible();
  await expectNoPageOverflow(page);
});
