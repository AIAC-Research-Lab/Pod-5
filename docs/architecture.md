# ClaimPilot System & Frontend Architecture

## 1. Frontend & Backend Architecture

ClaimPilot separates a **Next.js 16 App Router** frontend (`frontend/`) from a **FastAPI + LangGraph + SQLAlchemy** backend (`backend/`).

```text
+-------------------------------------------------------------------+
|                     Next.js 16 Frontend (App Router)              |
|  / (Landing) · /login · /customer · /manager · /claims/[sessionId]|
|                                                                   |
|  Feature Modules: auth | claims | dashboard | notifications       |
|  Shared Boundary: apiClient (fetch + AbortController + ApiError)  |
|                   MockDB (NEXT_PUBLIC_USE_MOCKS=true)             |
+---------------------------------+---------------------------------+
                                  | REST (JSON / Multipart) + SSE
                                  v
+-------------------------------------------------------------------+
|                     FastAPI Service Layer (backend/src/api)       |
|  JWT RBAC (/api/auth/login, /api/auth/me)                         |
|  Claims (/api/claims/analyze, /re-evaluate, /finalize, /stream)   |
|  Metrics & History (/api/claims/metrics, /history, /my-claims)    |
+---------------------------------+---------------------------------+
                                  |
                                  v
+-------------------------------------------------------------------+
|          LangGraph Orchestrator + Rules/Fraud + Async DB          |
|  ingest_node -> verify_policy_node -> adjudicate_node ->          |
|  synthesize_node (HITL pause) -> finalize_node                    |
+-------------------------------------------------------------------+
```

---

## 2. Component & Module Structure

The frontend follows a vertical feature-module architecture under `frontend/src/`:

```text
frontend/src/
├── app/                              # Thin Next.js App Router entrypoints
│   ├── page.tsx                      # Landing page with product intro & demo logins
│   ├── login/page.tsx                # Dedicated login route
│   └── (protected)/                  # Authenticated layout (RoleGuard + AppShell)
│       ├── customer/page.tsx         # Customer portal (/customer)
│       ├── customer/claims/new/      # Customer claim submission (/customer/claims/new)
│       ├── manager/page.tsx          # Manager portal (/manager)
│       ├── manager/claims/[sessionId]/ # Manager HITL workbench (/manager/claims/[sessionId])
│       ├── dashboard/page.tsx        # Alias manager dashboard (/dashboard)
│       └── claims/                   # Shared/alias claim routes
├── modules/                          # Self-contained vertical feature modules
│   ├── auth/                         # AuthProvider, RoleGuard, LoginPage, authService
│   ├── claims/                       # ClaimSubmitPage, MyClaimsPage, ClaimHistoryPage,
│   │                                 # ClaimDetailPage, useClaimStream, HITL workbench
│   ├── dashboard/                    # ManagerDashboardPage, Recharts visualizations
│   └── notifications/                # NotificationBell drawer, useNotifications
└── shared/                           # Cross-module infrastructure
    ├── api-client/                   # Single fetch boundary, ApiError, token storage
    ├── components/                   # AppShell, ThemeToggle, StatusBadge, Empty/ErrorState
    ├── constants/                    # APP_ROUTES, sanitizeRedirectPath, ANALYTICS_EVENTS
    ├── mocks/                        # Stateful ClaimPilot mock database
    ├── services/analytics/           # Consent-gated observability fan-out
    ├── types/                        # Branded nominal IDs (UserId, SessionId, etc.)
    └── utils/                        # Currency, date, damage-type, latency formatters
```

Cross-module imports are restricted to each module's public barrel (`index.ts`).

---

## 3. Authentication & RBAC Flow

1. **Authentication**: Users sign in via `POST /api/auth/login` (or one-click demo login on `/` or `/login` when `NEXT_PUBLIC_USE_MOCKS=true`). The JWT access token is stored in `sessionStorage` with an in-memory cache (`token-storage.ts`) and decoded client-side only for expiration checks.
2. **Session Hydration**: On mount, `AuthProvider` calls `GET /api/auth/me` with an `AbortController`. Invalid or expired tokens are cleared immediately.
3. **Route Protection (`RoleGuard`)**:
   - Unauthenticated visitors to protected routes are redirected to `/login?next=<encoded_path>`, validated via `sanitizeRedirectPath()` to prevent open redirects.
   - `CUSTOMER` accounts can access `/customer`, `/customer/claims/new`, `/claims/my-claims`, `/claims/submit`, and their own `/claims/[sessionId]`.
   - `MANAGER` accounts can access `/manager`, `/manager/claims/[sessionId]`, `/dashboard`, and `/claims/history`.
   - Attempting to access another role's portal renders an explicit **Access Restricted** screen with a redirect button to the user's authorized portal.

---

## 4. Claim-Processing State Machine

```mermaid
stateDiagram-v2
    [*] --> PROCESSING: "POST /api/claims/analyze"
    PROCESSING --> AWAITING_HUMAN_APPROVAL: "ingest -> verify_policy -> adjudicate -> synthesize"
    AWAITING_HUMAN_APPROVAL --> AWAITING_HUMAN_APPROVAL: "Manager POST /re-evaluate (field overrides)"
    AWAITING_HUMAN_APPROVAL --> COMPLETED: "Manager POST /finalize (APPROVED or REJECTED)"
    COMPLETED --> [*]
```

---

## 5. SSE Event Flow

When a Manager opens `/manager/claims/[sessionId]` (or `/claims/[sessionId]`), `useClaimStream` subscribes to `GET /api/claims/{session_id}/stream?token={jwt}` via `EventSource`:

| SSE Event | Payload / Purpose | Frontend Behavior |
| --- | --- | --- |
| `step_started` | `{ node, message, timestamp }` | Appends live step to event feed |
| `tool_completed` | `{ node, summary, latency_ms }` | Updates node status and latency |
| `agent_thought` | `{ node, message }` | Displays synthesis reasoning update |
| `awaiting_approval` | `{ node, recommendation }` | Marks stream `completed` and closes `EventSource` |
| `error` | `{ node, error }` | Displays stream error state and closes `EventSource` |

In mock mode (`NEXT_PUBLIC_USE_MOCKS=true`), `useClaimStream` hydrates the trace events from the mock session's `executionTrace` without opening a network socket.

---

## 6. API Integration & Mock-Mode Architecture

- **Single Network Boundary**: All HTTP requests pass through `apiClient` (`src/shared/api-client/client.ts`), which attaches `Authorization: Bearer <token>`, enforces timeouts, retries replay-safe `GET` requests with exponential backoff, and normalizes failures into `ApiError`.
- **Runtime Boundary Parsing**: Every response is parsed at the module service boundary (`*.schema.ts`) to catch backend contract drift before data reaches UI components.
- **Mock Mode**: Controlled by `NEXT_PUBLIC_USE_MOCKS=true` in `frontend/.env.local`. All service methods (`authService`, `claimsService`, `dashboardService`, `notificationsService`) delegate to `mockDb` (`src/shared/mocks/claimpilot-mock-db.ts`), supporting full end-to-end flows (submit, re-evaluate, finalize, notifications) offline.

