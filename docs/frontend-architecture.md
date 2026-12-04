# ClaimPilot Frontend Architecture

## Overview

The ClaimPilot frontend (`frontend/`) is built with **Next.js 16 (App Router)**, **React 19**, **TypeScript**, **Tailwind CSS v4**, **shadcn/ui**, **Recharts**, and **next-themes**.

## Feature Module Structure

All domain logic lives in vertical feature modules under `src/modules/`, with cross-module imports restricted to each module's public barrel (`index.ts`):

- `src/modules/auth/`: JWT session management (`sessionStorage` + in-memory token cache), `AuthProvider`, `RoleGuard`, and `LoginPage`.
- `src/modules/claims/`: Claim submission (`ClaimSubmitPage`), customer claim list (`MyClaimsPage`), manager ledger (`ClaimHistoryPage`), session detail (`ClaimDetailPage`), live SSE pipeline timeline (`useClaimStream` + `ClaimProcessingTimeline`), `FraudRiskPanel`, `PayoutLedgerCard`, and `HitlDecisionWorkbench`.
- `src/modules/dashboard/`: Manager KPI overview and Recharts visualizations (`ManagerDashboardPage`).
- `src/modules/notifications/`: Role-scoped notification bell drawer (`NotificationBell`) and mark-as-read actions.

Shared infrastructure lives in `src/shared/`:

- `src/shared/api-client/`: Single `fetch` boundary (`apiClient`) with `AbortController` support, request timeouts, exponential backoff for replay-safe `GET` requests, and normalized `ApiError`.
- `src/shared/types/id.ts`: Branded nominal IDs (`UserId`, `SessionId`, `ClaimId`, `NotificationId`).
- `src/shared/services/analytics/`: Typed observability taxonomy (`ANALYTICS_EVENTS`) and consent-gated fan-out (`track()`).
- `src/shared/mocks/claimpilot-mock-db.ts`: Stateful in-memory mock database for `NEXT_PUBLIC_USE_MOCKS=true`.

## Environment Modes

Configure `frontend/.env.local`:

```env
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
NEXT_PUBLIC_USE_MOCKS=true
```

Set `NEXT_PUBLIC_USE_MOCKS=false` to connect directly to the FastAPI backend.

