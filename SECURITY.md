# Security

Report potential vulnerabilities privately to the repository owner. Use GitHub's private vulnerability reporting if it is available. Use fictional data in reports and omit credentials.

Reply Bot listens on loopback. The staff inbox requires individual staff sign-ins. For an internet-facing deployment, use an HTTPS reverse proxy, set the matching `--origin`, restrict staff routes at the proxy, and set request rate and body limits there. The included application server is intended for local evaluation. Run security and load checks against your deployed configuration before exposing it.

Customer messages and staff replies are checked for common sensitive patterns before storage. This is a best-effort demo filter, not a comprehensive DLP system. Customer tokens are issued, expiry-checked, and revocable on the server; staff sessions expire after eight hours.

Support conversations are stored in SQLite without application-level encryption. Restrict access to the database and backups. Establish retention and deletion rules before collecting customer data.
