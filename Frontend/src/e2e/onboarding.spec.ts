import { test, expect } from '@playwright/test';

test.describe('Onboarding Flow', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/onboarding');
  });

  test('should display onboarding stepper with 4 steps', async ({ page }) => {
    await expect(page.locator('text=Company')).toBeVisible();
    await expect(page.locator('text=Plan')).toBeVisible();
    await expect(page.locator('text=Branches')).toBeVisible();
    await expect(page.locator('text=Finish')).toBeVisible();
  });

  test('should complete workspace creation step', async ({ page }) => {
    // Fill workspace form
    await page.fill('input[placeholder*="Acme"]', 'Test Company Pvt Ltd');
    await page.fill('input[placeholder*="Rajesh"]', 'Test User');
    await page.fill('input[type="email"]', 'test@example.com');
    await page.fill('input[type="password"]', 'TestPassword123!');

    // Submit
    await page.click('button:has-text("Create workspace")');

    // Should advance to plan selection
    await expect(page.locator('text=Select your plan')).toBeVisible({ timeout: 10000 });
  });

  test('should select a plan and continue', async ({ page }) => {
    // First complete workspace creation
    await page.fill('input[placeholder*="Acme"]', 'Test Company Pvt Ltd');
    await page.fill('input[placeholder*="Rajesh"]', 'Test User');
    await page.fill('input[type="email"]', 'test@example.com');
    await page.fill('input[type="password"]', 'TestPassword123!');
    await page.click('button:has-text("Create workspace")');

    // Wait for plan selection
    await expect(page.locator('text=Select your plan')).toBeVisible({ timeout: 10000 });

    // Select first plan
    await page.locator('[role="tabpanel"] >> text=Select your plan').first().click();

    // Click continue
    await page.click('button:has-text("Select plan")');

    // Should advance to branches
    await expect(page.locator('text=Configure branches')).toBeVisible({ timeout: 10000 });
  });
});

test.describe('Authentication', () => {
  test('should redirect to login from signup', async ({ page }) => {
    await page.goto('/signup');
    await expect(page).toHaveURL(/.*onboarding/);
  });

  test('should display login page', async ({ page }) => {
    await page.goto('/login');
    await expect(page.locator('text=Sign in')).toBeVisible();
  });
});

test.describe('Health Checks', () => {
  test('liveness endpoint should return 200', async ({ request }) => {
    const response = await request.get('/api/v1/health/live');
    expect(response.status()).toBe(200);
    const body = await response.json();
    expect(body.alive).toBe(true);
  });

  test('readiness endpoint should return 200', async ({ request }) => {
    const response = await request.get('/api/v1/health/ready');
    expect(response.status()).toBe(200);
    const body = await response.json();
    expect(body.ready).toBe(true);
  });
});