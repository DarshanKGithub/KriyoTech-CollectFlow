# Cookie Policy

**Effective Date:** January 1, 2024
**Last Updated:** November 26, 2024
**Version:** 1.0

---

## 1. What Are Cookies

Cookies are small text files stored on your device when you visit websites. They help websites function properly, remember preferences, and analyze usage.

---

## 2. Types of Cookies We Use

### 2.1 Strictly Necessary (Always Active)
| Cookie | Purpose | Duration |
|--------|---------|----------|
| `session_id` | Authentication session | Session |
| `refresh_token` | Token rotation | 14 days |
| `csrf_token` | CSRF protection | Session |
| `workspace_key` | Tenant context | Session |
| `branch_id` | Branch context | Session |

### 2.2 Functional (Optional)
| Cookie | Purpose | Duration |
|--------|---------|----------|
| `language` | Language preference | 1 year |
| `theme` | Light/dark mode | 1 year |
| `sidebar_state` | UI preference | 1 year |
| `recent_workspaces` | Quick switching | 30 days |

### 2.3 Analytics (Optional)
| Cookie | Purpose | Duration |
|--------|---------|----------|
| `_ga` | Google Analytics | 2 years |
| `_gid` | Google Analytics | 24 hours |
| `_gat` | Rate limiting | 1 minute |
| `ph_session` | PostHog | 1 year |

### 2.4 Marketing (Optional)
| Cookie | Purpose | Duration |
|--------|---------|----------|
| `_fbp` | Facebook Pixel | 3 months |
| `_gcl_au` | Google Ads | 3 months |

---

## 3. Cookie Consent

### 3.1 Consent Banner
On first visit, a banner allows you to:
- **Accept All**: All cookies
- **Reject Non-Essential**: Only strictly necessary
- **Customize**: Granular control per category

### 3.2 Withdrawing Consent
- Click "Cookie Settings" in footer
- Toggle categories on/off
- Changes apply immediately

### 3.3 Strictly Necessary
Cannot be disabled (required for Platform function).

---

## 4. Managing Cookies

### 4.1 Browser Controls
- **Chrome**: Settings → Privacy → Cookies
- **Firefox**: Options → Privacy → Cookies
- **Safari**: Preferences → Privacy → Cookies
- **Edge**: Settings → Cookies

### 4.2 Deleting Cookies
Clearing cookies logs you out and resets preferences.

### 4.3 Do Not Track
We respect DNT header for analytics cookies.

---

## 5. Third-Party Cookies

| Provider | Purpose | Policy |
|----------|---------|--------|
| Google Analytics | Usage analytics | [Google Privacy](https://policies.google.com/privacy) |
| PostHog | Product analytics | [PostHog Privacy](https://posthog.com/privacy) |
| Sentry | Error tracking | [Sentry Privacy](https://sentry.io/privacy/) |
| Razorpay | Payments | [Razorpay Privacy](https://razorpay.com/privacy/) |
| Google Maps | Maps/Geolocation | [Google Privacy](https://policies.google.com/privacy) |

---

## 6. Cookie Details

### 6.1 Session Cookie (`session_id`)
- **Type**: HTTP-only, Secure, SameSite=Strict
- **Content**: Encrypted JWT with user ID, roles, workspace
- **Expiry**: 30 minutes (sliding)

### 6.2 Refresh Token (`refresh_token`)
- **Type**: HTTP-only, Secure, SameSite=Strict
- **Content**: Rotated JWT
- **Expiry**: 14 days (sliding)

### 6.3 Workspace Context (`workspace_key`, `branch_id`)
- **Type**: HTTP-only, Secure, SameSite=Lax
- **Purpose**: Multi-tenant routing
- **Expiry**: Session

### 6.4 Analytics (`_ga`, `_gid`, `ph_session`)
- **Type**: First-party, Secure, SameSite=Lax
- **Anonymization**: IP anonymization enabled
- **Opt-out**: Via cookie banner or browser

---

## 7. Your Choices

| Action | How |
|--------|-----|
| Accept All | Click "Accept All" on banner |
| Reject Non-Essential | Click "Reject Non-Essential" |
| Customize | Click "Customize" → toggle categories |
| Withdraw | Footer → "Cookie Settings" |
| Delete | Browser settings → Clear cookies |

---

## 8. Changes to This Policy

- Material changes: 30 days notice via banner/email
- Updated policy posted on this page
- Continued use = acceptance

---

## 9. Contact

**Data Protection Officer**: privacy@kriyotechlabs.com
**Cookie Questions**: cookies@kriyotechlabs.com

---

*Last Updated: November 26, 2024*