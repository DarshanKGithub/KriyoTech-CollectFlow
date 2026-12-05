# Frontend Folder Structure Documentation

This document describes the industry-standard folder structure for the KriyoPay frontend application built with Next.js 14+, TypeScript, and React.

## Overview

The structure follows a **feature-based architecture** combined with **domain-driven design** principles, organized for scalability, maintainability, and team collaboration.

```
src/
├── app/                    # Next.js App Router pages and layouts
├── components/             # Shared/UI components (not feature-specific)
├── features/               # Feature-based modules (domain-driven)
├── hooks/                  # Shared custom hooks organized by domain
├── lib/                    # Core libraries, utilities, and configurations
├── types/                  # TypeScript type definitions organized by domain
├── contexts/               # React contexts organized by domain
├── services/               # Business logic and API services
├── utils/                  # Pure utility functions organized by category
├── styles/                 # Global styles, themes, and design tokens
├── constants/              # Application constants organized by domain
└── e2e/                    # End-to-end tests (Playwright)
```

## Detailed Structure

### 1. `app/` - Next.js App Router

Pages and layouts organized by route segments:

```
app/
├── layout.tsx              # Root layout
├── page.tsx                # Home page
├── globals.css             # Global styles
├── loading.tsx             # Global loading UI
├── error.tsx               # Global error UI
├── not-found.tsx           # 404 page
├── (auth)/                 # Auth route group
│   ├── login/
│   ├── signup/
│   └── reset-password/
├── (dashboard)/            # Dashboard route group
│   ├── layout.tsx
│   ├── page.tsx
│   ├── fleet/
│   ├── finance/
│   ├── reports/
│   └── settings/
└── api/                    # API routes
    └── ...
```

### 2. `components/` - Shared/UI Components

Reusable components not tied to specific features:

```
components/
├── ui/                     # Base UI components (buttons, inputs, etc.)
├── layout/                 # Layout components (header, sidebar, footer)
├── forms/                  # Form-related components
├── navigation/             # Navigation components (breadcrumbs, tabs)
├── feedback/               # Feedback components (toasts, alerts, modals)
├── data-display/           # Data display components (tables, cards, charts)
├── overlays/               # Overlay components (modals, drawers, tooltips)
└── providers/              # Context providers (theme, auth, locale)
```

### 3. `features/` - Feature Modules (Domain-Driven)

Each feature is a self-contained module with its own components, hooks, services, types, and utils:

```
features/
├── auth/
│   ├── components/         # Auth-specific components
│   ├── hooks/              # Auth-specific hooks
│   ├── services/           # Auth business logic
│   ├── types/              # Auth TypeScript types
│   └── utils/              # Auth utilities
├── fleet/
│   ├── components/
│   ├── hooks/
│   ├── services/
│   ├── types/
│   └── utils/
├── finance/
├── admin/
├── settings/
├── reports/
├── notifications/
├── onboarding/
├── billing/
└── documents/
```

### 4. `hooks/` - Shared Custom Hooks

Hooks organized by domain/functionality:

```
hooks/
├── auth/                   # Authentication hooks
├── fleet/                  # Fleet management hooks
├── finance/                # Finance hooks
├── admin/                  # Admin hooks
├── ui/                     # UI state hooks (modals, drawers, etc.)
├── forms/                  # Form handling hooks
└── api/                    # Data fetching hooks
```

### 5. `lib/` - Core Libraries & Configurations

Core utilities, configurations, and third-party integrations:

```
lib/
├── api/                    # API client configuration
├── auth/                   # Auth library setup (Clerk, NextAuth, etc.)
├── fleet/                  # Fleet-specific library code
├── finance/                # Finance-specific library code
├── admin/                  # Admin-specific library code
├── utils/                  # General utilities
├── constants/              # Library constants
├── validations/            # Validation schemas (Zod, Yup)
└── helpers/                # Helper functions
```

### 6. `types/` - TypeScript Definitions

Type definitions organized by domain:

```
types/
├── api/                    # API response/request types
├── auth/                   # Authentication types
├── fleet/                  # Fleet management types
├── finance/                # Finance types
├── admin/                  # Admin types
├── ui/                     # UI component types
└── common/                 # Shared/common types
```

### 7. `contexts/` - React Contexts

Global state management organized by domain:

```
contexts/
├── auth/                   # Authentication context
├── fleet/                  # Fleet state context
├── finance/                # Finance state context
├── admin/                  # Admin state context
├── ui/                     # UI state context (modals, sidebars)
├── theme/                  # Theme context
└── locale/                 # Localization context
```

### 8. `services/` - Business Logic Services

Business logic separated from components:

```
services/
├── api/                    # Base API service
├── auth/                   # Authentication services
├── fleet/                  # Fleet management services
├── finance/                # Finance services
├── admin/                  # Admin services
├── storage/                # Local storage/IndexedDB services
├── notifications/          # Notification services
└── analytics/              # Analytics/tracking services
```

### 9. `utils/` - Pure Utility Functions

Categorized utility functions:

```
utils/
├── date/                   # Date manipulation utilities
├── string/                 # String manipulation utilities
├── number/                 # Number formatting/calculation utilities
├── array/                  # Array manipulation utilities
├── object/                 # Object manipulation utilities
├── validation/             # Validation utilities
├── formatting/             # Formatting utilities (currency, phone, etc.)
├── dom/                    # DOM manipulation utilities
└── storage/                # Storage utilities (localStorage, sessionStorage)
```

### 10. `styles/` - Styling System

```
styles/
├── globals/                # Global styles, resets, CSS variables
├── components/             # Component-specific styles
├── themes/                 # Theme definitions (light, dark, brand)
└── utilities/              # Utility classes, mixins
```

### 11. `constants/` - Application Constants

```
constants/
├── app/                    # Application-wide constants
├── api/                    # API endpoints, headers
├── routes/                 # Route paths, navigation constants
├── ui/                     # UI constants (breakpoints, z-indices)
├── validation/             # Validation rules, regex patterns
└── features/               # Feature flags, feature-specific constants
```

## Migration Guidelines

### Moving Existing Code

1. **Components**: Move feature-specific components to their respective `features/*/components/` directories
2. **Hooks**: Move domain-specific hooks to `hooks/<domain>/` or `features/*/hooks/`
3. **Types**: Organize types by domain in `types/<domain>/`
4. **Services**: Move business logic to `services/<domain>/`
5. **Utils**: Categorize utilities in `utils/<category>/`

### Import Conventions

```typescript
// Feature imports (preferred)
import { FleetVehicleCard } from "@/features/fleet/components/FleetVehicleCard";
import { useFleetVehicles } from "@/features/fleet/hooks/useFleetVehicles";

// Shared component imports
import { Button } from "@/components/ui/Button";
import { useAuth } from "@/hooks/auth/useAuth";

// Utility imports
import { formatCurrency } from "@/utils/formatting/currency";
import { validateEmail } from "@/utils/validation/email";

// Type imports
import type { FleetVehicle } from "@/types/fleet/vehicle";
import type { ApiResponse } from "@/types/api/response";
```

## Best Practices

1. **Colocation**: Keep related files close together (component + styles + tests)
2. **Barrel Exports**: Use `index.ts` files for clean imports
3. **Feature Isolation**: Features should be loosely coupled
4. **Shared Code**: Only put truly shared code in top-level directories
5. **Type Safety**: Define types close to where they're used
6. **Testing**: Co-locate tests with source files (`*.test.tsx`)

## Directory Naming Conventions

- Use **kebab-case** for directories: `fleet-management`, `user-profile`
- Use **PascalCase** for component files: `FleetVehicleCard.tsx`
- Use **camelCase** for hooks: `useFleetVehicles.ts`
- Use **UPPER_SNAKE_CASE** for constants: `API_ENDPOINTS.ts`

## Next Steps

1. Migrate existing components to the new structure
2. Update import paths throughout the codebase
3. Configure TypeScript path aliases for new directories
4. Update ESLint/Prettier configurations
5. Document feature-specific guidelines
