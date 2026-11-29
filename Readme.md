# Azure Full Stack App

A Flask CRUD application backed by Azure Cosmos DB (NoSQL API), designed to run locally or on an Azure Virtual Machine.

This repository demonstrates practical cloud-security fundamentals: Managed Identity, secret handling, CSRF protection, secure HTTP headers, production serving, and least-privilege database access.

## Tech stack

- Python / Flask
- Azure Cosmos DB for NoSQL
- Azure Managed Identity (DefaultAzureCredential)
- Gunicorn (production WSGI server)
- Flask-WTF (CSRF protection)

## Run locally

1. Create and activate a virtual environment.
2. Install dependencies:

   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. Copy the example environment file and add your local Cosmos DB connection string:

   ```bash
   cp .env.example .env
   ```

4. Generate a Flask secret key and put it in .env:

   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

5. Start the local development server:

   ```bash
   python app.py
   ```

The application is available at http://127.0.0.1:5000.

## Cosmos DB configuration

The application supports these authentication modes, in priority order:

| Configuration | Intended use | Authentication |
|---|---|---|
| DB_URL | Local development | Cosmos DB connection string |
| COSMOS_ENDPOINT + COSMOS_KEY | Explicit-key fallback | Account key |
| COSMOS_ENDPOINT only | Azure deployment | DefaultAzureCredential / Managed Identity |

For Azure, prefer the endpoint-only configuration and assign the deployed app's managed identity an appropriate Cosmos DB data-plane role. Avoid storing account keys in source code, deployment scripts, or committed configuration.

Locally, the app creates the database and container if they do not exist. In production, resource provisioning is disabled by default: create the database and container before deployment, then grant the runtime identity only the required data-plane permissions. Set COSMOS_PROVISION_RESOURCES=true only for a deliberate provisioning workflow whose identity has the additional permissions.

## Production deployment on an Azure VM

1. Create an Azure VM and enable a system-assigned or user-assigned managed identity.
2. Assign that identity the minimum required Cosmos DB data-plane permissions. Do not grant subscription-wide Owner or Contributor access to the application.
3. Configure the app settings:

   ```bash
   export APP_ENV=production
   export COSMOS_ENDPOINT="https://<account>.documents.azure.com:443/"
   export SECRET_KEY="<a-long-random-secret>"
   ```

   Store SECRET_KEY in Azure Key Vault and load it through a Key Vault reference or a secure deployment mechanism. Do not put production secrets in a committed .env file.

4. Install dependencies and start Gunicorn:

   ```bash
   pip install -r requirements.txt
   gunicorn --workers 2 --bind 127.0.0.1:8000 --access-logfile - --error-logfile - app:app
   ```

5. Put a reverse proxy such as Nginx in front of Gunicorn and terminate HTTPS there. Configure the VM network security group to allow inbound traffic only on required ports (normally 22 from a trusted admin IP and 443 from users). Do not expose the Gunicorn port publicly.

For Azure App Service, enable Managed Identity, set COSMOS_ENDPOINT and APP_ENV=production in application settings, and use a Key Vault reference for SECRET_KEY. Configure the startup command to run Gunicorn.

## Cloud security baseline

See [CLOUD_SECURITY.md](CLOUD_SECURITY.md) for the deployment security checklist and the responsibility boundaries between application code and Azure configuration.

## Important notes

- .env is ignored by Git. Commit only .env.example with placeholders.
- If a real secret was ever committed, deleting the file is not enough: rotate/revoke the exposed credential and review repository history.
- Use HTTPS in production. Secure cookies and HSTS are enabled when APP_ENV=production.
- CSRF protection is enabled for POST requests; all HTML forms must include the CSRF token.
- The Flask development server is for local use only. Use Gunicorn in production.
