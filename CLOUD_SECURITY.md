# Cloud Security Baseline

This checklist documents the security controls expected when deploying this Flask + Cosmos DB application to Azure. It is a practical baseline, not a certification or a substitute for a formal threat model.

## 1. Identity and access management

- Enable a system-assigned or user-assigned Managed Identity for the VM or App Service.
- Prefer Microsoft Entra ID authentication to Cosmos DB over account keys.
- Assign only the Cosmos DB data-plane role required by the application.
- Keep human administrator access separate from the application's runtime identity.
- Do not use subscription-wide Owner or Contributor permissions for the application.
- Review role assignments periodically and remove unused identities.

**Important:** Cosmos DB control-plane roles and data-plane roles are different. The application needs data access to its database/container. If it provisions database resources at startup, it also needs the corresponding create permissions. For stricter least privilege, provision infrastructure separately and remove runtime provisioning from the app.

## 2. Secrets and configuration

- Keep local credentials in an untracked .env file.
- Commit only .env.example with dummy placeholders.
- In Azure, use Managed Identity for service-to-service authentication.
- Store secrets that are still required (for example, Flask SECRET_KEY) in Azure Key Vault.
- Let the workload identity access only the required Key Vault secret.
- Never print credentials, access tokens, connection strings, or secret values in logs.
- Rotate any credential that may have been committed or exposed. Removing it from the latest commit does not remove it from Git history.

## 3. Network security

- Enable the Cosmos DB firewall and allow only required application networks.
- For stronger isolation, use a Cosmos DB private endpoint with private DNS and route the application through the associated VNet.
- Do not expose database endpoints or Gunicorn directly to the public internet.
- Restrict VM inbound rules: SSH (22) only from trusted administrator IPs; HTTPS (443) for application traffic.
- Prefer a reverse proxy or managed ingress with TLS termination. Redirect HTTP to HTTPS.
- Keep outbound network access limited where practical, without breaking required Azure identity and service endpoints.

## 4. Application security

- Run Gunicorn in production; never run Flask with debug mode enabled.
- Keep Flask's secret key outside source control.
- Use CSRF tokens on all state-changing forms.
- Use secure, HttpOnly, SameSite session cookies; enable Secure cookies in production.
- Keep dependencies patched and review dependency vulnerabilities.
- Validate input and impose request-size limits.
- Return generic error messages to users and avoid logging secret-bearing exception details.
- Use HTTPS and review security headers before exposing the application.

## 5. Monitoring and operations

- Send application and platform logs to Azure Monitor / Log Analytics.
- Enable relevant Cosmos DB diagnostic logs and monitor authentication failures, throttling, and unusual access patterns.
- Configure alerts for unexpected VM exposure, repeated failed requests, and database availability issues.
- Patch the VM operating system and Python dependencies.
- Back up data and periodically test restore procedures.
- Review Azure Activity Log and identity sign-in/audit events as appropriate.

## 6. Deployment verification

Before calling a deployment production-ready, verify:

- [ ] No real .env, connection string, key, or Flask secret is committed.
- [ ] Any previously exposed credentials have been rotated.
- [ ] Production uses Managed Identity where supported.
- [ ] The application identity has only the required data-plane permissions.
- [ ] Cosmos DB network access is restricted.
- [ ] Only HTTPS is publicly reachable; Gunicorn binds to localhost/private network.
- [ ] APP_ENV=production and a strong SECRET_KEY are configured.
- [ ] CSRF tokens are present in every POST form.
- [ ] Logs and alerts are enabled and do not contain secrets.

## Azure documentation

- [Managed identities for Azure resources](https://learn.microsoft.com/azure/active-directory/managed-identities-azure-resources/overview)
- [Authenticate to Azure Cosmos DB with Microsoft Entra ID](https://learn.microsoft.com/azure/cosmos-db/how-to-setup-rbac)
- [Azure Key Vault overview](https://learn.microsoft.com/azure/key-vault/general/overview)
- [Cosmos DB private endpoints](https://learn.microsoft.com/azure/cosmos-db/how-to-configure-private-endpoints)
- [Azure network security groups](https://learn.microsoft.com/azure/virtual-network/network-security-groups-overview)
