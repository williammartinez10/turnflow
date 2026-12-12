
# TurnFlow

TurnFlow is a web-based virtual queue management system developed as a Computer Science Capstone project. It allows Customers to join Queues remotely, monitor their position and estimated waiting time, and make better use of their time without having to remain in a physical waiting line.

Organizations can independently configure their Services and Queues, manage Staff access, and coordinate daily Queue operations through a centralized application.

TurnFlow is designed for service environments such as university offices, medical offices, government offices, barbershops, and other organizations that serve Customers by turns.

## Main Features

### Customer

- Join a Queue using a Queue code or QR code without creating a permanent account.
- View organization, Service, and Queue information.
- Register using a valid phone number and receive a virtual ticket.
- Retrieve an existing ticket.
- Monitor Queue position, people ahead, and estimated waiting time.
- Receive automatic Queue status updates.
- Return to a Queue using a valid return token after being skipped.
- Receive ticket completion, No Show, and administrative cancellation messages.

### Staff

- Register using an organization's invitation code.
- Access the Staff Dashboard and view assigned Queues.
- Set availability as Active or Inactive.
- View waiting Customers and estimated waiting times.
- Call the next Customer, start service, complete service, undo a call, skip a ticket, or mark a Customer as No Show.
- Operate the same Queue alongside other Staff members while independently managing assigned Customers.

### Administrator

- Register and manage an organization.
- Create and manage Services and Queues.
- Generate and regenerate Staff invitation codes.
- Manage Staff access to individual Queues.
- Monitor Staff availability and Queue statistics.
- Generate Queue codes and QR codes.
- View average estimated waiting times across available Queues within a Service.
- Activate, disable, edit, and delete Services and Queues according to their operational restrictions.

### Queue Management

- Maintain ticket order and prevent duplicate active tickets within the same Queue.
- Dynamically estimate waiting times using available Queue information, historical data, and Staff availability.
- Support simultaneous Queue operations by multiple Staff members.
- Allow existing eligible Customers to finish when a Queue enters Pending Disable.
- Prevent new registrations and new skipped tickets while a Queue is closing.
- Cancel existing skipped tickets when their Queue or Service is disabled.
- Automatically disable a closing Queue once its remaining eligible tickets have been resolved.
- Support SMS notifications through Twilio when properly configured.

## Technology Stack

| Component | Technology |
| --- | --- |
| Frontend | React, TypeScript, Vite |
| Backend | Python, FastAPI |
| Database | PostgreSQL, psycopg2 |
| Local database environment | Docker, Docker Compose |
| SMS integration | Twilio |

TurnFlow uses a three-tier architecture that separates the presentation, application, and data layers.

The frontend provides separate interfaces for Customers, Staff, and Administrators. The backend handles authentication, permissions, Queue operations, waiting-time estimation, and database communication.

---

## First-Time Setup

The following setup instructions apply to both WebStorm and Visual Studio Code (VS Code).

### 1. Frontend

1. Install Node.js `24.21.0`.

   - The expected version is also stored in `frontend/.nvmrc`.

2. From the project root, navigate to the frontend directory:

   ```bash
   cd frontend
   ```

3. Install the required dependencies:

   ```bash
   npm install
   ```

### 2. Backend

1. Make sure Python is installed.

2. Create or select the project's Python virtual environment (`.venv`).

   To create one from the project root:

   ```bash
   python -m venv .venv
   ```

3. Activate the virtual environment.

   Windows (PowerShell):

   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

   macOS / Linux:

   ```bash
   source .venv/bin/activate
   ```

4. Install the required dependencies from the project root:

   ```bash
   python -m pip install -r backend/requirements.txt
   ```

5. Create the backend environment file:

   ```text
   backend/.env
   ```

6. Add a session secret:

   ```dotenv
   SESSION_SECRET_KEY=<your-secret-key>
   ```

   A random session secret can be generated using:

   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

7. To enable SMS notifications, add these settings to `backend/.env`:

   ```dotenv
   SMS_ENABLED=true
   TWILIO_ACCOUNT_SID=<your-account-sid>
   TWILIO_AUTH_TOKEN=<your-auth-token>
   TWILIO_PHONE_NUMBER=<your-twilio-phone-number>
   ```

**Important:** Do not commit actual database credentials, session secrets, Twilio credentials, or private environment files to the repository.

### 3. Database

1. Install Docker Desktop.

2. Make sure Docker Desktop is running.

3. Start the PostgreSQL database using the project's `docker-compose.yml`.

   From the project root:

   ```bash
   docker compose up -d
   ```

   WebStorm users may also use the Docker Compose integration to run this file.

4. Verify that `dbconfig.py` is using the intended local PostgreSQL configuration.

   | Setting | Local value |
   | --- | --- |
   | Host | localhost |
   | Port | 8982 |
   | Database | TurnFlow_Database |
   | User | dbuser |
   | Password | Match the Docker database configuration |

5. Locate and run the backend's `Initialize_Tables.py` script using the configured Python virtual environment.

   This creates the required TurnFlow database tables.

   - WebStorm: Open the script and run it using the configured Python interpreter or run configuration.
   - VS Code: Open the script, select the project's Python interpreter, and use Run Python File or run the script from the terminal.

   Verify that the initialization script is connected to the intended database before running it.

**Important:** `Initialize_Tables.py` drops and recreates the database tables. Do not run it during normal startup unless you intentionally want to reset the database.

---

## Running TurnFlow

After completing the first-time setup, use the instructions corresponding to your development environment.

### Option 1: WebStorm

#### 1. Start the Database

1. Open Docker Desktop.
2. Make sure Docker is running.
3. Run the project's `docker-compose.yml` through WebStorm's Docker Compose integration.

Alternatively, run from the project root:

```bash
docker compose up -d
```

#### 2. Start the Backend

Run the existing WebStorm configuration:

```text
FastAPI
```

If the configuration needs to be created manually, use the following settings in an environment with Python run support:

| Setting | Value |
| --- | --- |
| Python interpreter | Project .venv |
| Module | uvicorn |
| Parameters | backend.REST_API.main:app --reload --env-file backend/.env |
| Working directory | TurnFlow project root |

If Python run support is unavailable, use the terminal-based backend instructions provided in the VS Code section.

#### 3. Start the Frontend

Open the terminal and run from the project root:

```bash
cd frontend
npm run dev
```

---

### Option 2: Visual Studio Code (VS Code)

#### 1. Start the Database

1. Open the TurnFlow project folder in VS Code.
2. Open Docker Desktop and make sure Docker is running.
3. Open a terminal from the project root and run:

   ```bash
   docker compose up -d
   ```

#### 2. Start the Backend

1. Make sure the Python extension is installed.
2. Select the project's `.venv` as the Python interpreter.
3. Open another terminal from the project root.
4. Activate the virtual environment if it is not already active.

   Windows (PowerShell):

   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

   macOS / Linux:

   ```bash
   source .venv/bin/activate
   ```

5. Start the FastAPI backend:

   ```bash
   python -m uvicorn backend.REST_API.main:app --reload --env-file backend/.env
   ```

#### 3. Start the Frontend

Open another terminal from the project root and run:

```bash
cd frontend
npm run dev
```

Keep the backend and frontend terminals running while using the application.

---

## Running Services

Regardless of the development environment used, the following components should be running:

| Component | Local address |
| --- | --- |
| Frontend | http://localhost:5173 |
| FastAPI | http://127.0.0.1:8000 |
| PostgreSQL | localhost:8982 |

The recommended startup order is:

```text
Docker / PostgreSQL
        ↓
FastAPI backend
        ↓
Frontend
```

The frontend uses `VITE_API_BASE_URL` when provided. The default backend address is `http://localhost:8000`.

When using a different backend address, make sure the frontend configuration and backend CORS settings are compatible.

## Normal Startup Reminder

You do **not** need to reinstall dependencies, recreate the virtual environment, or initialize the database every time the project is started.

For normal development, only start:

1. Docker / PostgreSQL
2. FastAPI
3. Frontend

Run `Initialize_Tables.py` only when setting up the database tables for the first time or when intentionally resetting the database.

---

## Basic Operational Workflow

1. Register an Admin account and log in.
2. Create a Service.
3. Create an active Queue under that Service.
4. Generate a Staff invitation code.
5. Register a Staff account using the invitation code.
6. Assign the Staff member to the Queue through the Admin's Staff Access page.
7. Log in as Staff and set availability to Active.
8. Access the Queue as a Customer using its Queue code or QR code.
9. Join the Queue and receive a virtual ticket.
10. Open the assigned Queue as Staff.
11. Call the next Customer, start service, and complete the ticket.
12. Verify the corresponding status changes on the Customer interface.

### Testing Multiple User Roles

When testing Admin and Staff accounts simultaneously, use separate browser profiles, different browsers, or a regular and private browsing session to prevent login sessions from interfering with one another.

Multiple tabs within the same browser session may share authentication cookies.

---

## Additional Notes and Limitations

- Customers require internet access and a compatible device to use TurnFlow.
- Estimated waiting times are approximate and depend on available historical data, Queue conditions, and Staff availability.
- SMS notifications depend on Twilio configuration and service availability.
- QR codes generated using `localhost` are intended for local testing. Accessing the application from another device requires a reachable frontend and backend address.
- TurnFlow focuses on virtual Queue management and is not intended to replace appointment scheduling or complete business management systems.
