import { test, expect } from '@playwright/test';

test.describe('Admin Console', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/admin-login');
  });

  test('should display admin login page', async ({ page }) => {
    await expect(page.locator('text=Admin Sign In')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('input[type="email"]')).toBeVisible();
    await expect(page.locator('input[type="password"]')).toBeVisible();
    await expect(page.locator('button:has-text("Sign in")')).toBeVisible();
  });

  test('should show MFA setup for super admin', async ({ page }) => {
    // This would require a super admin account
    await page.fill('input[type="email"]', 'admin@example.com');
    await page.fill('input[type="password"]', 'password123');
    await page.click('button:has-text("Sign in")');
    
    // Should redirect to MFA setup if not configured
    await expect(page).toHaveURL(/.*admin-mfa/);
  });
});

test.describe('Admin Dashboard', () => {
  test('should display admin dashboard after login', async ({ page }) => {
    await page.goto('/admin-console');
    
    // Check for dashboard elements
    await expect(page.locator('text=Admin Dashboard')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Companies')).toBeVisible();
    await expect(page.locator('text=Active')).toBeVisible();
    await expect(page.locator('text=Trial')).toBeVisible();
  });

  test('should navigate to companies list', async ({ page }) => {
    await page.goto('/admin-console');
    await page.click('text=Companies');
    
    await expect(page).toHaveURL(/.*admin-console\/companies/);
    await expect(page.locator('text=Companies')).toBeVisible({ timeout: 10000 });
  });

  test('should navigate to plans', async ({ page }) => {
    await page.goto('/admin-console');
    await page.click('text=Plans');
    
    await expect(page).toHaveURL(/.*admin-console\/plans/);
    await expect(page.locator('text=Plans')).toBeVisible({ timeout: 10000 });
  });

  test('should navigate to subscriptions', async ({ page }) => {
    await page.goto('/admin-console');
    await page.click('text=Subscriptions');
    
    await expect(page).toHaveURL(/.*admin-console\/subscriptions/);
    await expect(page.locator('text=Subscriptions')).toBeVisible({ timeout: 10000 });
  });

  test('should navigate to payments', async ({ page }) => {
    await page.goto('/admin-console');
    await page.click('text=Payments');
    
    await expect(page).toHaveURL(/.*admin-console\/payments/);
    await expect(page.locator('text=Payments')).toBeVisible({ timeout: 10000 });
  });

  test('should navigate to audit logs', async ({ page }) => {
    await page.goto('/admin-console');
    await page.click('text=Audit Logs');
    
    await expect(page).toHaveURL(/.*admin-console\/audit-logs/);
    await expect(page.locator('text=Audit Logs')).toBeVisible({ timeout: 10000 });
  });
});

test.describe('White-label Configuration', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/admin-console');
    await page.click('text=White Label');
  });

  test('should display white-label configuration page', async ({ page }) => {
    await expect(page.locator('text=White Label Configuration')).toBeVisible({ timeout: 10000 });
  });

  test('should show branding fields', async ({ page }) => {
    await expect(page.locator('text=Primary Color')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Secondary Color')).toBeVisible();
    await expect(page.locator('text=Company Name')).toBeVisible();
    await expect(page.locator('text=Logo')).toBeVisible();
  });

  test('should show domain configuration', async ({ page }) => {
    await expect(page.locator('text=Custom Domain')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('button:has-text("Verify Domain")')).toBeVisible();
  });

  test('should show email configuration', async ({ page }) => {
    await expect(page.locator('text=Email From Name')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Email From Address')).toBeVisible();
    await expect(page.locator('text=SMTP Host')).toBeVisible();
  });

  test('should show legal links', async ({ page }) => {
    await expect(page.locator('text=Terms URL')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Privacy URL')).toBeVisible();
    await expect(page.locator('text=Support Email')).toBeVisible();
  });
});

test.describe('Partner Management', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/admin-console');
    await page.click('text=Partners');
  });

  test('should display partners list', async ({ page }) => {
    await expect(page.locator('text=Partners')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('button:has-text("Add Partner")')).toBeVisible();
  });

  test('should open add partner dialog', async ({ page }) => {
    await page.click('button:has-text("Add Partner")');
    
    await expect(page.locator('text=Add Partner')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('input[name="name"]')).toBeVisible();
    await expect(page.locator('input[name="slug"]')).toBeVisible();
    await expect(page.locator('input[name="productName"]')).toBeVisible();
    await expect(page.locator('input[name="primaryColor"]')).toBeVisible();
  });
});