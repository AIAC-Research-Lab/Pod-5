# Insurance Claim Agent

An academic team project for processing insurance claims. The intended system brings together a customer/manager experience, claim handling and analysis modules, and a shared persistence layer. This README documents the project scope and the completed **Member 2 database contribution** based on the implementation report in the linked conversation.

> **Workspace note:** The current project mirror contains no application source files or dependency manifests. Database implementation details and verification results below come from the linked project conversation; the uploaded specification and application files are not present in this local mirror, so confirm project-wide details and setup commands against the integrated repository before use.

## Project scope

The wider team project is intended to support a claim workflow: identify a policy, record claim information, consult claim history, preserve a recommendation or decision, and make claim information available to customer- and manager-facing features. Other team members own the interface, API/authentication, and agent or fraud-analysis modules. Their implementation status is outside the database contribution documented here.

The database layer supplies persistence and query interfaces for those modules. It does **not** itself determine whether a claim is fraudulent, approve or reject claims, authenticate users, or deliver notifications.

## Architecture and ownership

```text
Customer / Manager interface                 Other team modules
             │                         API, authentication, claim/agent logic
             └───────────────────────────────┬───────────────────────────
                                             │ database tool calls
                                  Member 2: async database layer
                         SQLAlchemy models · sessions · query/tool functions
                                  Alembic migrations · demo seeding
                                             │
                             SQLite (local) / PostgreSQL (target)
```

The database contribution is the persistence boundary: it defines the schema, manages asynchronous database sessions, and exposes reusable operations for policy lookup, claim history, notifications, and dashboard data. The agent/API modules remain responsible for their own business rules and user-facing behavior.

## Technology stack

| Technology | Role |
| --- | --- |
| Python | Backend implementation language |
| SQLAlchemy 2.x async ORM | Models, query construction, and async database access |
| SQLite + `aiosqlite` | Local development and test database |
| PostgreSQL + `asyncpg` | Production database target; URL support is implemented, but live PostgreSQL execution was not verified |
| Alembic | Versioned schema migrations |
| pytest | Database test suite |

## Database implementation (Member 2)

### Models and tables

The schema contains five SQLAlchemy models/tables:

| Table | Purpose and representative fields |
| --- | --- |
| `users` | Customer and manager accounts: UUID user ID, unique email, password hash, full name, role, optional linked policy number, creation time. |
| `policies` | Policy records: policy number, holder name/email, policy type and status, validity dates, coverage limit, deductible, waiting period, covered damages and exclusions (JSON), creation time. |
| `claim_history` | Historical and processed claims: claim UUID, application session ID, optional customer user ID, policy number, incident/filing dates, damage type, claimed amount, net payable, supplied fraud score/risk level, recommendation, final decision, override flag, reviewer notes, resolution time. |
| `notifications` | Persisted notification records: recipient role and optional user, session ID, type, severity, title/message, read state, creation time. |
| `audit_logs` | Event records: UUID, session ID, event type, JSON payload, timestamp. |

Key relationships include policies to users and claims, users to claims and notifications. The policy reference on a claim restricts deletion while claims refer to it; configured user references use `SET NULL`. Audit entries carry a session ID and are not directly foreign-key-linked to a claim.

Role/status fields and the schema constraints are defined by the models and initial migration. SQLite foreign-key checks are enabled at runtime. PostgreSQL compatibility is configured but has not been confirmed against a running PostgreSQL service.

### Database interfaces

The database module provides **11 asynchronous database tools** for other modules to call. Their reported responsibilities cover:

- user and policy retrieval, including claim-history lookup;
- exact and near-duplicate claim checks;
- saving claim decisions and their audit event transactionally;
- creating, listing, and marking persisted notifications as read;
- customer/recent-claim retrieval and dashboard metrics/aggregations.

These functions read and write database records. Persisting a notification does not send email, SMS, or push messages. Fraud scores and recommendations are stored as supplied by upstream logic; the database layer does not calculate them.

### Configuration and sessions

The database URL is read from `DATABASE_URL`. The reported local default is:

```text
sqlite+aiosqlite:///./insurance_claims.db
```

PostgreSQL URLs are adapted to use the asynchronous `asyncpg` driver. The session module provides engine creation, configured engine/session access, a FastAPI-compatible database dependency, and engine disposal. SQLite connections enable foreign-key enforcement through a connection hook.

Keep credentials out of source control. For shared or deployed environments, set `DATABASE_URL` through the environment or the deployment's secret store. Do not use development seed credentials in a deployed environment; configure authentication secrets and password-hash verification through the Auth module's approved environment configuration.

### Migrations

Alembic is configured under `backend/alembic/` with an initial migration named `9692fdb6be3f_initial_schema.py`. It creates the five tables and their keys, constraints, and indexes. The prior implementation report says upgrade/downgrade and schema synchronization were checked against temporary SQLite databases.

From the repository root, the reported commands are:

```powershell
alembic -c backend/alembic/alembic.ini upgrade head
alembic -c backend/alembic/alembic.ini current
alembic -c backend/alembic/alembic.ini check
```

`downgrade base` was used only for migration verification on a temporary database. A downgrade can remove application tables and data; do not use it on a database with data you need.

### Development/demo data

The idempotent seed implementation is reported to create **22 policies, 4 users, and 18 historical claims**, covering examples such as active/expired/cancelled policies and varied claim histories. Seeded password hashes are for development/demo use only. Use environment-managed credentials and the Auth module's compatible password-hash verification for any shared environment.

The seed file is `backend/src/database/seed.py`. The current mirror does not include it, so the seed function's exact invocation and any demo login values cannot be confirmed here. Avoid publishing or reusing demo passwords; check the integrated repository's seed entry point when it is available.

## Setup and verification

The following commands were reported for the database implementation. Run them from the repository root after the database files and `backend/requirements_m2.txt` are present:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements_m2.txt
```

Set `DATABASE_URL` if the default local SQLite path is not appropriate. Apply the migration with the Alembic command above.

Reported database checks:

```powershell
python -m pytest backend/tests/test_database.py -v
python -m compileall -q backend/src/database backend/tests/test_database.py
```

The final implementation report recorded **28 database tests passed**, compilation passed, and `git diff --check` was clean. These are prior reported results, not a fresh run in this workspace. The test suite used SQLite; live PostgreSQL behavior remains unverified.

## Integration notes and known limits

- **Authentication:** Coordinate the expected password-hash algorithm and verification behavior with the Auth module. Seed hashes were reported as PBKDF2-HMAC-SHA256 in the implementation handoff; confirm the integrated source before relying on that detail.
- **Notifications:** When a specific `user_id` is supplied to notification retrieval, role-wide broadcast rows with a `NULL` recipient user ID are excluded. The API/UI integration should account for this filter.
- **Delivery:** Notification records are stored in the database. No email, SMS, or push delivery is implemented by this layer.
- **Fraud and decisions:** Fraud scoring, policy interpretation, and decision logic belong to upstream agent/business modules. The database validates and stores supplied values; it is not the decision engine.
- **Audit log:** The code writes audit events alongside claim decisions transactionally, but append-only behavior is a convention. Database triggers or permissions do not enforce immutability.
- **PostgreSQL:** Connection URL support is implemented, but no live PostgreSQL integration run was reported.
- **Integration paths:** Confirm the Alembic location and database interface contracts with the team before merging into the shared application.

## Branch and pull request workflow

The prior handoff used `feature/policy-database` for the Member 2 work and recommended a pull request into the team's agreed base branch. Confirm the current repository's default branch and that your feature branch is based on it before opening a PR.

Typical workflow:

```powershell
git status
git switch <your-database-branch>
git add <reviewed-database-files>
git diff --cached --check
git commit -m "feat(database): implement async persistence layer"
git push -u origin <your-database-branch>
```

Open a pull request from that branch to the team-approved base branch. Review the staged file list and exclude generated files, local database files, secrets, and teammate-owned changes. The prior conversation reported the work as not yet staged, committed, or pushed at that time; check the current repository before acting on that status.

## Reported Member 2 files

The implementation handoff identified these owned paths:

```text
backend/src/database/
backend/alembic/
backend/tests/test_database.py
backend/requirements_m2.txt
```

The mirror available for this README task does not include those application files. This README describes their reported scope and should be reconciled with the integrated repository before release.

---

## Frontend Application (`frontend/`)

The ClaimPilot Next.js frontend provides role-based workspaces for **Policyholders (`CUSTOMER`)** and **Claims Managers (`MANAGER`)**, supporting both an offline mock mode (`NEXT_PUBLIC_USE_MOCKS=true`) and live FastAPI integration (`NEXT_PUBLIC_API_BASE_URL=http://localhost:8000`).

### Key Capabilities

- **Role-Based Access Control (RBAC)**: JWT authentication with `RoleGuard` separating Customer (`/customer`, `/customer/claims/new`, own `/claims/[sessionId]`) and Manager (`/manager`, `/manager/claims/[sessionId]`, `/claims/history`) routes.
- **Live LangGraph Pipeline & SSE**: Real-time 5-node execution timeline (`useClaimStream`) handling `step_started`, `tool_completed`, `agent_thought`, `awaiting_approval`, and `error` events.
- **Human-in-the-Loop (HITL) Workbench**: Managers can override extracted claim fields and trigger `/re-evaluate`, or finalize claims (`APPROVED` / `REJECTED`) with reviewer notes.
- **Dark & Light Themes**: Built-in theme switching (`next-themes`) with semantic design tokens.

### Running the Frontend

```powershell
cd frontend
npm install
npm run dev
```

For full architecture and project documentation, see [docs/architecture.md](docs/architecture.md), [docs/project_report.md](docs/project_report.md), and [docs/frontend-architecture.md](docs/frontend-architecture.md).
