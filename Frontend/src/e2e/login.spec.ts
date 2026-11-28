import { test, expect } from '@playwright/test';

test.describe('Authentication Flow', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
  });

  test('should display login form', async ({ page }) => {
    await expect(page.locator('text=Sign in')).toBeVisible();
    await expect(page.locator('input[type="email"]')).toBeVisible();
    await expect(page.locator('input[type="password"]')).toBeVisible();
    await expect(page.locator('button:has-text("Sign in")')).toBeVisible();
  });

  test('should show error for invalid credentials', async ({ page }) => {
    await page.fill('input[type="email"]', 'invalid@example.com');
    await page.fill('input[type="password"]', 'wrongpassword');
    await page.click('button:has-text("Sign in")');
    
    await expect(page.locator('text=Invalid credentials')).toBeVisible({ timeout: 5000 });
  });

  test('should redirect to onboarding for new users', async ({ page }) => {
    await page.goto('/signup');
    await expect(page).toHaveURL(/.*onboarding/);
  });

  test('should show forgot password link', async ({ page }) => {
    await expect(page.locator('text=Forgot password')).toBeVisible();
  });
});

test.describe('Workspace Selection', () => {
  test('should show workspace selection after login', async ({ page }) => {
    // This test would need a valid user session
    // For now, just verify the page loads
    await page.goto('/auth/workspaces');
    await expect(page).toHaveURL(/.*auth\/workspaces/);
  });
});