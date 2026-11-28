import { test, expect } from '@playwright/test';

test.describe('Invoice Workflow', () => {
  test.beforeEach(async ({ page }) => {
    // Navigate to invoices page (will redirect to login if not authenticated)
    await page.goto('/invoices');
  });

  test('should display invoices list page', async ({ page }) => {
    // Check for key elements on the invoices page
    await expect(page.locator('text=Invoices')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('button:has-text("Upload")')).toBeVisible();
    await expect(page.locator('input[placeholder*="Search"]')).toBeVisible();
  });

  test('should open upload dialog', async ({ page }) => {
    await page.goto('/invoices');
    await page.click('button:has-text("Upload")');
    
    await expect(page.locator('text=Upload Invoice')).toBeVisible();
    await expect(page.locator('input[type="file"]')).toBeVisible();
    await expect(page.locator('text=Select a PDF, JPG, PNG, or HEIC file')).toBeVisible();
  });

  test('should show invoice filters', async ({ page }) => {
    await page.goto('/invoices');
    
    // Check for status filter
    await expect(page.locator('text=Status')).toBeVisible();
    // Check for vendor filter
    await expect(page.locator('text=Vendor')).toBeVisible();
    // Check for date range
    await expect(page.locator('text=Date range')).toBeVisible();
  });

  test('should navigate to invoice detail', async ({ page }) => {
    await page.goto('/invoices');
    
    // Wait for invoices to load
    await page.waitForTimeout(2000);
    
    // Click on first invoice row if exists
    const firstRow = page.locator('[data-row-index="0"]').first();
    if (await firstRow.isVisible({ timeout: 5000 })) {
      await firstRow.click();
      await expect(page).toHaveURL(/.*invoices\/[a-f0-9-]+/);
    }
  });
});

test.describe('Invoice Upload', () => {
  test('should validate file type', async ({ page }) => {
    await page.goto('/invoices');
    await page.click('button:has-text("Upload")');
    
    // Try to upload a text file (should be rejected)
    await page.setInputFiles('input[type="file"]', {
      name: 'test.txt',
      mimeType: 'text/plain',
      buffer: Buffer.from('test content')
    });
    
    // Should show error for unsupported file type
    await expect(page.locator('text=Upload a PDF, JPG, PNG, or HEIC invoice')).toBeVisible({ timeout: 5000 });
  });

  test('should validate file size', async ({ page }) => {
    await page.goto('/invoices');
    await page.click('button:has-text("Upload")');
    
    // Create a large file (over 25MB)
    const largeBuffer = Buffer.alloc(26 * 1024 * 1024);
    await page.setInputFiles('input[type="file"]', {
      name: 'large.pdf',
      mimeType: 'application/pdf',
      buffer: largeBuffer
    });
    
    // Should show error for file size
    await expect(page.locator('text=File exceeds 25 MB')).toBeVisible({ timeout: 5000 });
  });
});

test.describe('Invoice Actions', () => {
  test('should show invoice actions menu', async ({ page }) => {
    await page.goto('/invoices');
    await page.waitForTimeout(2000);
    
    // Check for action buttons
    await expect(page.locator('button[aria-label*="Actions"]').first()).toBeVisible({ timeout: 5000 });
  });
});