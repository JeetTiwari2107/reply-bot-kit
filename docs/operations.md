# Operations

## Run a demo for your team

Use the same catalog and SQLite file for every staff account on the instance. Add accounts with `python server.py --db runtime/team.sqlite3 --add-staff NAME`. Set a unique password for each person. Staff sessions expire after eight hours. Customer sessions expire server-side after 24 hours; POST /api/customer/logout revokes the current token and clears its cookie. A renewed session cannot recover old tickets automatically.

For a demo across machines, put the loopback server behind an HTTPS reverse proxy. Set the public origin exactly, for example `--origin https://support.example.com`, and forward the original Host header. Keep direct traffic to the Python server blocked. Restrict the staff page and staff API routes to employees at the proxy before using customer data.

## Data and capacity

- Keep the working catalog, support database, and backups outside the public release. Review which company answers are suitable for a public FAQ.
- The database contains staff accounts, sessions and handed-off messages. Limit access to the person operating the service. Keep backups consistent with SQLite's WAL mode. Test recovery and decide when to delete old conversations.
- The benchmark measures an empty demo with one application process. Repeat it with a representative catalog and an aged database on the host you plan to use. Include the proxy, TLS, actual browser polling, expected staff activity, and your busiest traffic burst. Verify that the service still answers normally after the burst.
- Rate limit requests at the proxy and monitor errors, queue length and database growth. Estimate operating cost from the host and staff time. The current FAQ path uses no model API.

## Report issues

Record the steps, product configuration with fake data, and the expected and actual outcomes. Omit database files, passwords and private customer text. See [SECURITY.md](../SECURITY.md) for private reports.
