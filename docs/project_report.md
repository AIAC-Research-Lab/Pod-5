# ClaimPilot Frontend Project Report (Member 5)

## 1. Project Overview

**ClaimPilot** is an AI-assisted insurance claims intelligence platform that pairs automated multimodal document ingestion, deterministic policy rule checks, and fraud risk scoring with a Human-in-the-Loop (HITL) manager adjudication workbench.

## 2. Member 5 Responsibilities

Member 5 owns the complete **Frontend Application** (`frontend/`), **Architecture & Project Documentation** (`docs/`), and frontend setup instructions in `README.md`:

- Designing and implementing the Next.js 16 App Router application with strict TypeScript.
- Enforcing Role-Based Access Control (RBAC) across Customer (`/customer`, `/customer/claims/new`) and Manager (`/manager`, `/manager/claims/[sessionId]`) portals.
- Integrating all FastAPI REST endpoints and the Server-Sent Events (SSE) live pipeline stream, plus a stateful mock mode for offline evaluation.
- Supporting dark and light themes, responsive layouts, and accessibility best practices.

## 3. Implemented Features

- **Landing Page (`/`)**: Product overview, one-click Customer and Manager demo login buttons (mock mode), and direct portal navigation.
- **Authentication & RBAC (`/login`, `RoleGuard`)**: JWT login, session hydration via `/api/auth/me`, open-redirect-safe `?next=` handling, and role-isolated portals.
- **Customer Portal (`/customer`, `/customer/claims/new`)**: Drag-and-drop PDF/image claim upload with MIME/size validation, personal claim history table, and claim status inspection.
- **Manager Portal (`/manager`, `/claims/history`)**: Executive KPI cards, Recharts fraud-risk bar chart and adjudication-outcome donut chart, pending HITL review queue, and searchable claim ledger.
- **Claim Intelligence & HITL Workbench (`/manager/claims/[sessionId]`, `/claims/[sessionId]`)**:
  - 5-node LangGraph execution timeline with live SSE event feed (`useClaimStream`).
  - Extracted claim fields with OCR confidence and visual inspection summary.
  - Verified policy terms, payout breakdown ledger (claimed, deductible, limit, net payable), and rule pass/fail audit.
  - Fraud risk score gauge and triggered signal breakdown.
  - Manager-only HITL panel to override extracted fields (`/re-evaluate`) or finalize decisions (`APPROVED` / `REJECTED` via `/finalize`).
- **Notifications & Theme**: Role-scoped notification drawer (`NotificationBell`) with mark-as-read and `next-themes` dark/light mode toggle (`ThemeToggle`).

## 4. Technology Stack

| Layer | Technology |
| --- | --- |
| Framework | Next.js 16.5.0 (App Router, Turbopack) |
| UI Library | React 19.3.1, shadcn/ui (`@base-ui/react`), Lucide Icons |
| Styling & Theme | Tailwind CSS v4, `next-themes` |
| Charts | Recharts 3.11.3 |
| Language | TypeScript 5 (strict mode) |
| Linting | ESLint (`eslint-config-next` 16.5.0) |

## 5. Architecture Decisions

- **Vertical Feature Modules**: Code is organized into `auth`, `claims`, `dashboard`, and `notifications` modules with barrel-only (`index.ts`) cross-module imports.
- **Parse, Don't Validate**: Runtime boundary parsers (`*.schema.ts`) transform raw wire JSON into typed domain models with branded IDs (`UserId`, `SessionId`, `ClaimId`, `NotificationId`).
- **System Font Stack**: Replaced network-fetched Google Fonts with a deterministic system sans/mono font stack so production builds succeed cleanly in offline/sandboxed environments.
- **Dual-Mode Service Layer**: `NEXT_PUBLIC_USE_MOCKS=true` routes service calls to an in-memory `MockDatabase` (`claimpilot-mock-db.ts`), while `false` targets `NEXT_PUBLIC_API_BASE_URL` via `apiClient`.

## 6. API Integration

The frontend integrates the following FastAPI endpoints:

- `POST /api/auth/login` & `GET /api/auth/me`
- `POST /api/claims/analyze` (multipart file upload + `form_notes`)
- `GET /api/claims/my-claims`, `GET /api/claims/history`, `GET /api/claims/metrics`
- `GET /api/claims/{session_id}` & `GET /api/claims/{session_id}/stream` (SSE)
- `POST /api/claims/{session_id}/re-evaluate` & `POST /api/claims/{session_id}/finalize`
- `GET /api/notifications` & `PATCH /api/notifications/{id}/read`

## 7. Testing & Verification Results

All automated static and production build checks were executed in `frontend/`:

- `npm run lint` (ESLint): **Passed** (0 errors, 0 warnings).
- `npx tsc --noEmit` (TypeScript): **Passed** (exit code 0).
- `npm run build` (Next.js production build): **Passed** (all routes compiled and prerendered cleanly).

## 8. Limitations & Future Improvements

- **Live Backend Integration**: End-to-end browser verification was performed in mock mode (`NEXT_PUBLIC_USE_MOCKS=true`); live FastAPI + SQLite/PostgreSQL integration should be verified once the backend server is running alongside the frontend.
- **Automated E2E Tests**: Adding Playwright tests for Customer submission and Manager HITL finalization flows would further strengthen regression coverage.
- **Pagination**: Claim history and notifications currently use a fixed limit (`50`); cursor-based pagination can be added as claim volume grows.

