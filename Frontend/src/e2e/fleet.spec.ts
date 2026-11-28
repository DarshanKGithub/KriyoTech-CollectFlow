import { test, expect } from '@playwright/test';

test.describe('Fleet Dashboard', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/fleet');
  });

  test('should display fleet dashboard', async ({ page }) => {
    await expect(page.locator('text=Fleet')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Dashboard')).toBeVisible();
  });

  test('should show fleet summary cards', async ({ page }) => {
    await page.goto('/fleet');
    
    // Check for summary metrics
    await expect(page.locator('text=Active Vehicles')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Active Drivers')).toBeVisible();
    await expect(page.locator('text=Trips in Progress')).toBeVisible();
    await expect(page.locator('text=Trips Awaiting Review')).toBeVisible();
  });

  test('should navigate to vehicles page', async ({ page }) => {
    await page.goto('/fleet');
    await page.click('text=Fleet Assets');
    await page.click('text=Vehicles');
    
    await expect(page).toHaveURL(/.*fleet\/vehicles/);
    await expect(page.locator('text=Vehicles')).toBeVisible({ timeout: 10000 });
  });

  test('should navigate to drivers page', async ({ page }) => {
    await page.goto('/fleet');
    await page.click('text=Fleet Assets');
    await page.click('text=Drivers');
    
    await expect(page).toHaveURL(/.*fleet\/drivers/);
    await expect(page.locator('text=Drivers')).toBeVisible({ timeout: 10000 });
  });

  test('should navigate to trips page', async ({ page }) => {
    await page.goto('/fleet');
    await page.click('text=Dispatch & Trips');
    await page.click('text=Trip Register');
    
    await expect(page).toHaveURL(/.*fleet\/trips/);
    await expect(page.locator('text=Trip Register')).toBeVisible({ timeout: 10000 });
  });

  test('should show fleet alerts', async ({ page }) => {
    await page.goto('/fleet');
    
    // Check for alerts section
    await expect(page.locator('text=Alerts')).toBeVisible({ timeout: 10000 });
  });
});

test.describe('Vehicle Management', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/fleet/truck-documents');
  });

  test('should display vehicle documents page', async ({ page }) => {
    await expect(page.locator('text=Vehicle Documents')).toBeVisible({ timeout: 10000 });
  });

  test('should show add document button', async ({ page }) => {
    await expect(page.locator('button:has-text("Add Document")')).toBeVisible({ timeout: 10000 });
  });
});

test.describe('Trip Management', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/fleet/trips');
  });

  test('should display trip register', async ({ page }) => {
    await expect(page.locator('text=Trip Register')).toBeVisible({ timeout: 10000 });
  });

  test('should show trip filters', async ({ page }) => {
    await expect(page.locator('text=Search')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Status')).toBeVisible();
    await expect(page.locator('text=Vehicle')).toBeVisible();
    await expect(page.locator('text=Driver')).toBeVisible();
  });
});

test.describe('LR Management', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/fleet/lrs');
  });

  test('should display LR management page', async ({ page }) => {
    await expect(page.locator('text=LR Management')).toBeVisible({ timeout: 10000 });
  });

  test('should show create LR button', async ({ page }) => {
    await expect(page.locator('button:has-text("Create LR")')).toBeVisible({ timeout: 10000 });
  });
});