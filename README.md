# Financial Agent System

This project is an investment management system that uses an architecture of AI agents to perform financial calculations, data retrieval, and reporting.

## Architecture Overview
This project utilizes an AI-driven, tool-based agent architecture powered by LangChain. The core idea is to separate the agent's logic, configuration, and capabilities.

### Request Flow Diagram

```mermaid
graph TD
    UserQuery["User Query"] --> Orchestrator{Agent Orchestrator};

    subgraph "Reasoning and Tools Loop"
        Orchestrator -->LLM([LLM]);
        LLM -->|Decides which Tool and arguments| Orchestrator;
        Orchestrator -->Tools["Tools (tools.py)"];
        Tools -->DataSources[(Database)];
        DataSources -->|Returns Data| Tools;
        Tools -->|Returns 'Observation'| Orchestrator;
    end

    Orchestrator -->FinalAnswer["LLM's Answer"];
```

### Core Components
* **Orchestrator Agent (`orchestrator_agent.py`):** This is the generic "engine". It's responsible for loading an agent's configuration, interpreting the user's natural language query, and managing the execution flow.
* **Agent Configurations (`app/agents/configs/*.yaml`):** These YAML files define the "personality" and capabilities of each agent. They specify the prompt (the agent's instructions), the tools it's allowed to use, and the LLM model it should connect to.
* **Tools (`tools.py`):** These are the specific Python functions that the LLM can decide to call. They act as the agent's "hands and eyes," allowing it to interact with our API, databases, or external services.

### Execution Flow
1.  A user sends a query to the router endpoint (`/agent/query/router`).
2.  The router classifies intent with a deterministic classifier (`classify_agent_request`) and selects `registration_agent`, `management_agent`, or `analysis_agent`.
3.  The Orchestrator loads the selected agent's `.yaml` config file.
4.  It combines the user's query with the prompt and tool definitions and sends them to the LLM.
5.  The LLM analyzes the request and decides which tool(s) to call and with which arguments.
6.  The Orchestrator executes the chosen tools (e.g., calls our own API to save data).
7.  The LLM receives the results from the tools and formulates a final, natural language answer for the user.
8.  The action log records only the names of tools that completed execution.

## Tech Stack
- **Language:** Python 3.11.5+
- **Frameworks:** FastAPI (backend) + Next.js 15 (App Router frontend)
- **Database:** PostgreSQL
- **Containerization:** Docker
- **Dependency Management:** Poetry
- **Testing:** Pytest
- **AI:** LangChain, PyYAML
- **Data Fetching:** yfinance

## Getting Started

### Environment Variables
Before running the application, copy `.env.sample` to `.env` and fill in the values:
* `POSTGRES_...`: Your database credentials.
* `LLM_PROVIDER`: The AI provider to use (`groq`).
* `MAIN_MODEL`: Primary model to use (e.g., `openai/gpt-oss-120b`).
* `FALLBACK_MODEL`: Fallback model used after transient failures (e.g., `openai/gpt-oss-20b`).
* `GROQ_API_KEY`: Your Groq API key.
* `JWT_SECRET_KEY`: Random secret of at least 32 bytes used to sign API access tokens. Generate it with `python -c "import secrets; print(secrets.token_hex(32))"`. Replacing the secret invalidates existing sessions.
* `UI_BASE_URL`: Public base URL of the web app used to build magic-link callbacks (e.g., `http://localhost:3000`).
* `SMTP_SERVER`: SMTP relay host (Brevo: `smtp-relay.brevo.com`).
* `SMTP_PORT`: SMTP relay port (Brevo: `587`).
* `SMTP_LOGIN`: Brevo SMTP login (e.g., `seu_login@smtp-brevo.com`).
* `SMTP_KEY`: Brevo SMTP key used for SMTP authentication.
* `SMTP_FROM_EMAIL`: Verified sender email used in magic-link emails.
* `SMTP_FROM_NAME`: Sender display name shown in the inbox.
* `SMTP_TIMEOUT_SECONDS`: SMTP connection timeout in seconds.
* `MAGIC_LINK_EXPIRE_MINUTES`: Magic-link expiration window in minutes.
* `MAGIC_LINK_COOLDOWN_SECONDS`: Cooldown between link requests for the same email.
* `MAGIC_LINK_SETUP_EXPIRE_MINUTES`: Expiration window for first-time password setup token.
* `FASTAPI_BASE_URL`: (optional for standalone web deployments) Public URL where the FastAPI service can be reached.

### Setup and Running
1.  **Build and Run the Application:** Use `make up`. Docker Compose builds and starts the API (`http://localhost:8000`), the Web UI (`http://localhost:3000`), and PostgreSQL with one command.
2.  **Run Tests (Recommended):** Verify the setup with `make test`.

## Web UI & API Endpoints

### Web Interface
- `http://localhost:3000`: Next.js dashboard with authentication, chat box, and action log.
- Requires the backend to run at `http://localhost:8000` (automatically configured when using `make up`). When hosting separately, set `FASTAPI_BASE_URL` for the web app so it knows where to reach the API.

### API Endpoints & Agent Interaction

### Authentication
* `POST /auth/register/magic-link`: Request a magic link by email.
* `POST /auth/register/magic-link/consume`: Consume a magic link token.
* `POST /auth/register/magic-link/set-password`: Set first password after magic-link registration.
* `POST /auth/login`: Sign in with email/password (for users with password already configured).

### AI Agent
* `POST /agent/query/router`: Preferred endpoint. Uses deterministic intent classification to route requests to the correct agent (authenticated).
* `POST /agent/query/{agent_name}`: Transitional endpoint, authenticated, planned for removal after migration.
  * **Registration Agent (`registration_agent`):**
    `make agent-register q="Register: 100 ITSA4 at R$10.50"`
  * **Management Agent (`management_agent`):**
    `make agent-manage q="Correct my last transaction for ITSA4, the price was R$10.75"`
  * **Analysis Agent (`analysis_agent`):**
    `make agent-analyze q="Where should I invest R$1000 this month?"`

### Data Management
All endpoints below require authentication and are scoped to the authenticated user's portfolio.
* `POST /assets/`: Create a new financial asset.
* `GET /assets/`: List all assets (can filter by `ticker`).
* `GET /assets/{asset_id}`: Retrieve an asset by its ID.
* `PUT /assets/{asset_id}`: Update an asset's details.
* `DELETE /assets/{asset_id}`: Delete an asset.
* `GET /assets/{asset_id}/transactions`: List all transactions for a specific asset.
* `POST /transactions/`: Add a new transaction for an asset (requires `asset_id`).
* `GET /transactions/`: List all transactions in the system.
* `GET /transactions/{transaction_id}`: Get a specific transaction by its ID.
* `PUT /transactions/{transaction_id}`: Update a transaction.
* `DELETE /transactions/{transaction_id}`: Delete a transaction.
* `POST /dividends/`: Add a new dividend payment (requires `asset_id`).
* `GET /dividends/{dividend_id}`: Get a specific dividend payment.
* `PUT /dividends/{dividend_id}`: Update a dividend payment.
* `DELETE /dividends/{dividend_id}`: Delete a dividend payment.

### Analysis Endpoints
* `GET /assets/{ticker}/price`: Retrieve the current market price for an asset.
* `GET /assets/{ticker}/analysis`: Retrieve a complete financial analysis for an asset.
* `GET /assets/summary`: Retrieve summary analysis for all assets in the authenticated portfolio.

Ticker resolution notes:
- Brazilian B3 tickers without exchange suffix (for example, `PETR4`) are resolved by trying `.SA` first, then the raw ticker as fallback.
- Tickers that already include exchange suffixes continue to work as-is.

## Common Commands
- `make up`: Build and start the production-like stack (`api`, `web`, `db`) on `http://localhost:3000`.
- `make up-dev`: Build and start services plus `web-dev` profile (Next.js dev server on `http://localhost:3001` with hot reload).
- `make down`: Stop and remove the default production-like stack.
- `make down-dev`: Stop and remove the stack started with the `dev` profile.
- `make clean`: Stop services, remove containers, volumes, and images for this project.
- `make logs`: View the logs from all running services.
- `make shell`: Access the shell of the running application container.
- `make db-shell`: Connect to a PostgreSQL shell inside the database container.
- `make test`: Run the unit test suite.
- `make migrate-check`: Show current DB migration revision and Alembic head.
- `make migrate`: Apply Alembic migrations only when DB is behind head (no implicit schema stamping).
- `make migrate-stamp`: Explicitly stamp legacy schema to head when DB has tables but no Alembic version.
- `make lint`: Run web lint.
- `make audit`: Run security audits for both API and web.
- `make web-test`: Run web tests (Vitest).
- `make agent-register q="..."`: Send a query to the registration agent.
- `make agent-manage q="..."`: Send a query to the management agent.
- `make agent-analyze q="..."`: Send a query to the analysis agent.

For agent Makefile commands, pass a token: `make agent-register AUTH_TOKEN=<jwt> q="..."`.
