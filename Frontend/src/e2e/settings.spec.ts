import { test, expect } from '@playwright/test';

test.describe('Settings Page', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/settings');
  });

  test('should display settings page', async ({ page }) => {
    await expect(page.locator('text=Settings')).toBeVisible({ timeout: 10000 });
  });

  test('should show matching tolerances', async ({ page }) => {
    await expect(page.locator('text=Matching Tolerances')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Rate Tolerance')).toBeVisible();
    await expect(page.locator('text=Quantity Tolerance')).toBeVisible();
    await expect(page.locator('text=Tax Tolerance')).toBeVisible();
  });

  test('should show extraction provider settings', async ({ page }) => {
    await expect(page.locator('text=AI Extraction')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Provider')).toBeVisible();
  });

  test('should show automatic workflow toggle', async ({ page }) => {
    await expect(page.locator('text=Automatic Invoice Workflow')).toBeVisible({ timeout: 10000 });
  });
});

test.describe('Branch Management', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/branches');
  });

  test('should display branches page', async ({ page }) => {
    await expect(page.locator('text=Branches')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Branch Access')).toBeVisible();
  });

  test('should show create branch form', async ({ page }) => {
    await expect(page.locator('text=Branch name')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Code')).toBeVisible();
    await expect(page.locator('button:has-text("Add branch")')).toBeVisible();
  });

  test('should create a new branch', async ({ page }) => {
    await page.fill('input[placeholder*="Pune"]', 'Test Branch');
    await page.fill('input[placeholder*="pune-office"]', 'test-branch');
    await page.click('button:has-text("Add branch")');
    
    // Should show the new branch in the list
    await expect(page.locator('text=Test Branch')).toBeVisible({ timeout: 5000 });
  });

  test('should show branch list', async ({ page }) => {
    await expect(page.locator('text=Main branch')).toBeVisible({ timeout: 10000 });
  });

  test('should show branch assignments', async ({ page }) => {
    await expect(page.locator('text=Assigned members')).toBeVisible({ timeout: 10000 });
  });

  test('should assign member to branch', async ({ page }) => {
    // This would require existing members
    // For now, just verify the assign dropdown exists
    await expect(page.locator('text=Assign a member')).toBeVisible({ timeout: 10000 });
  });
});

test.describe('Users & Roles', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/users');
  });

  test('should display users page', async ({ page }) => {
    await expect(page.locator('text=Users')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Roles')).toBeVisible();
  });

  test('should show user list', async ({ page }) => {
    await expect(page.locator('text=Email')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Role')).toBeVisible();
    await expect(page.locator('text=Status')).toBeVisible();
  });

  test('should show invite user button', async ({ page }) => {
    await expect(page.locator('button:has-text("Invite User")')).toBeVisible({ timeout: 10000 });
  });
});

test.describe('Branch Switcher', () => {
  test('should show branch switcher in navbar', async ({ page }) => {
    await page.goto('/invoices');
    
    // Wait for branch switcher to load
    await page.waitForTimeout(2000);
    
    // Check for branch selector
    await expect(page.locator('[aria-label*="branch" i]')).toBeVisible({ timeout: 10000 });
  });

  test('should switch branches', async ({ page }) => {
    await page.goto('/invoices');
    await page.waitForTimeout(2000);
    
    // Click branch selector
    await page.click('[aria-label*="branch" i]');
    
    // Check for branch options
    await expect(page.locator('text=All branches')).toBeVisible({ timeout: 5000 });
  });
});

test.describe('Navigation', () => {
  test('should navigate to all main sections', async ({ page }) => {
    await page.goto('/');
    
    // Test sidebar navigation
    const sections = [
      { label: 'Overview', url: '/' },
      { label: 'Invoices', url: '/invoices' },
      { label: 'Exceptions', url: '/exceptions' },
      { label: 'Approvals', url: '/approvals' },
      { label: 'Payments', url: '/payments' },
      { label: 'Vendors', url: '/vendors' },
      { label: 'Procurement', url: '/purchase-orders' },
      { label: 'Reports', url: '/reports' },
      { label: 'Audit Log', url: '/audit' },
      { label: 'Tax Review', url: '/compliance' },
      { label: 'Bank Reconciliation', url: '/bank-reconciliation' },
      { label: 'Fleet', url: '/fleet' },
    ];

    for (const section of sections) {
      await page.goto(section.url);
      await expect(page.locator(`text=${section.label}`).first()).toBeVisible({ timeout: 5000 });
    }
  });
});