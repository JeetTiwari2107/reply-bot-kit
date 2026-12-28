"""Store staff accounts and support conversations in SQLite."""

from contextlib import contextmanager
from hashlib import pbkdf2_hmac, sha256
from hmac import compare_digest
import re
import secrets
import sqlite3
import time

ROUNDS = 600_000
SESSION_SECONDS = 8 * 60 * 60
CUSTOMER_SESSION_SECONDS = 24 * 60 * 60
HANDOFF_OFFER_SECONDS = 15 * 60



def token_digest(token):
    return sha256(token.encode("ascii")).hexdigest()


class SessionEnded(Exception):
    pass


class StaleTurn(Exception):
    pass


class Store:
    def __init__(self, path):
        self.path = path
        with self.db() as db:
            db.executescript("""
                PRAGMA journal_mode = WAL;
                CREATE TABLE IF NOT EXISTS staff (
                    name TEXT PRIMARY KEY, salt BLOB NOT NULL, digest BLOB NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    token TEXT PRIMARY KEY, name TEXT REFERENCES staff(name),
                    expires INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS customer_sessions (
                    token TEXT PRIMARY KEY, expires INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS customer_session_expiry ON customer_sessions(expires);
                CREATE TABLE IF NOT EXISTS tickets (
                    id TEXT PRIMARY KEY, customer TEXT NOT NULL,
                    assignee TEXT REFERENCES staff(name), closed INTEGER NOT NULL DEFAULT 0,
                    updated INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS inbox ON tickets(closed, updated DESC);
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY, ticket TEXT REFERENCES tickets(id),
                    sender TEXT NOT NULL, text TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS thread ON messages(ticket, id);
                CREATE TABLE IF NOT EXISTS chat_details (
                    number INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket TEXT NOT NULL UNIQUE REFERENCES tickets(id),
                    customer_name TEXT NOT NULL DEFAULT 'Guest',
                    order_reference TEXT NOT NULL DEFAULT '',
                    product TEXT NOT NULL DEFAULT '',
                    order_status TEXT NOT NULL DEFAULT '',
                    language TEXT NOT NULL DEFAULT 'en'
                );
                CREATE TABLE IF NOT EXISTS chat_sessions (
                    token TEXT PRIMARY KEY, customer TEXT NOT NULL,
                    reference TEXT NOT NULL UNIQUE, ticket TEXT UNIQUE REFERENCES tickets(id)
                );
                CREATE TABLE IF NOT EXISTS chat_turns (
                    chat TEXT PRIMARY KEY REFERENCES chat_sessions(token),
                    turn INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS handoff_offers (
                    chat TEXT PRIMARY KEY REFERENCES chat_sessions(token),
                    signature TEXT NOT NULL, expires INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS handoff_expiry ON handoff_offers(expires);
                INSERT INTO chat_details (ticket)
                SELECT id FROM tickets
                WHERE NOT EXISTS (SELECT 1 FROM chat_details WHERE ticket = tickets.id)
                ORDER BY updated, id;
            """)
            self.migrate_session_digests(db)

    @staticmethod
    def migrate_session_digests(db):
        # Preserve current browser cookies and ownership while replacing legacy values.
        db.execute("BEGIN IMMEDIATE")
        if db.execute("PRAGMA user_version").fetchone()[0] != 0:
            return
        db.create_function("session_digest", 1, token_digest)
        for statement in (
            "UPDATE sessions SET token = session_digest(token) WHERE length(token) = 43",
            "UPDATE customer_sessions SET token = session_digest(token) WHERE length(token) = 43",
            "UPDATE tickets SET customer = session_digest(customer) WHERE length(customer) = 43",
            "UPDATE chat_sessions SET customer = session_digest(customer) WHERE length(customer) = 43",
        ):
            db.execute(statement)
        db.execute("PRAGMA user_version = 1")

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.path, timeout=3)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def add_staff(self, name, password):
        if not re.fullmatch(r"[a-zA-Z0-9_.-]{1,40}", name):
            raise ValueError("Use a name with 1–40 ASCII letters, digits, dots, underscores or hyphens")
        if not 12 <= len(password) <= 128:
            raise ValueError("Use a password of 12–128 characters")
        salt = secrets.token_bytes(16)
        digest = self.password_hash(password, salt)
        with self.db() as db:
            db.execute("INSERT INTO staff VALUES (?, ?, ?)", (name, salt, digest))

    @staticmethod
    def password_hash(password, salt):
        return pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ROUNDS)

    def login(self, name, password):
        with self.db() as db:
            row = db.execute("SELECT salt, digest FROM staff WHERE name = ?", (name,)).fetchone()
        salt, expected = row if row else (bytes(16), bytes(32))
        if not compare_digest(self.password_hash(password, salt), expected) or row is None:
            return None
        token = secrets.token_urlsafe(32)
        now = int(time.time())
        with self.db() as db:
            db.execute("DELETE FROM sessions WHERE expires <= ?", (now,))
            db.execute("INSERT INTO sessions VALUES (?, ?, ?)",
                       (token_digest(token), name, now + SESSION_SECONDS))
        return token

    def staff_for(self, token):
        if not token:
            return None
        with self.db() as db:
            row = db.execute("SELECT name FROM sessions WHERE token = ? AND expires > ?",
                             (token_digest(token), int(time.time()))).fetchone()
        return row["name"] if row else None

    def logout(self, token):
        with self.db() as db:
            db.execute("DELETE FROM sessions WHERE token = ?", (token_digest(token),))

    def issue_customer(self):
        token = secrets.token_urlsafe(32)
        now = int(time.time())
        with self.db() as db:
            db.execute("DELETE FROM customer_sessions WHERE expires <= ?", (now,))
            db.execute("INSERT INTO customer_sessions VALUES (?, ?)",
                       (token_digest(token), now + CUSTOMER_SESSION_SECONDS))
        return token

    def customer_active(self, token):
        if not token:
            return False
        with self.db() as db:
            row = db.execute("SELECT 1 FROM customer_sessions WHERE token = ? AND expires > ?",
                             (token_digest(token), int(time.time()))).fetchone()
            return row is not None

    def revoke_customer(self, token):
        with self.db() as db:
            db.execute("DELETE FROM customer_sessions WHERE token = ?", (token,))

    @staticmethod
    def require_customer(db, customer):
        current = db.execute("SELECT 1 FROM customer_sessions WHERE token = ? AND expires > ?",
                             (customer, int(time.time()))).fetchone()
        if current is None:
            raise SessionEnded("Reload the customer chat to start a new session")

    @staticmethod
    def require_staff(db, staff, token):
        current = db.execute("SELECT 1 FROM sessions WHERE token = ? AND name = ? AND expires > ?",
                             (token_digest(token), staff, int(time.time()))).fetchone()
        if current is None:
            raise SessionEnded("Sign in as staff")

    def start_chat(self, customer):
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            self.require_customer(db, customer)
            return self.new_chat(db, customer)

    @staticmethod
    def new_chat(db, customer):
        token = secrets.token_urlsafe(16)
        reference = "RJ-" + secrets.token_hex(6).upper()
        db.execute("INSERT INTO chat_sessions (token, customer, reference) VALUES (?, ?, ?)",
                   (token, customer, reference))
        return token, reference

    def begin_turn(self, customer, chat):
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            self.require_customer(db, customer)
            if not db.execute("SELECT 1 FROM chat_sessions WHERE token = ? AND customer = ?",
                              (chat, customer)).fetchone():
                return None
            db.execute("""
                INSERT INTO chat_turns (chat, turn) VALUES (?, 1)
                ON CONFLICT(chat) DO UPDATE SET turn = turn + 1
            """, (chat,))
            db.execute("DELETE FROM handoff_offers WHERE chat = ?", (chat,))
            return db.execute("SELECT turn FROM chat_turns WHERE chat = ?", (chat,)).fetchone()[0]

    def record_offer(self, customer, chat_token, signature, turn=None):
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            now = int(time.time())
            self.require_customer(db, customer)
            db.execute("DELETE FROM handoff_offers WHERE expires <= ?", (now,))
            if chat_token is None:
                chat_token, _ = self.new_chat(db, customer)
            else:
                chat = db.execute("""
                    SELECT ticket FROM chat_sessions WHERE token = ? AND customer = ?
                """, (chat_token, customer)).fetchone()
                if chat is None or chat["ticket"]:
                    return None
                latest = db.execute("SELECT turn FROM chat_turns WHERE chat = ?", (chat_token,)).fetchone()
                if latest is None or latest["turn"] != turn:
                    raise StaleTurn("A newer message replaced this turn. Ask for help again.")
            db.execute("""
                INSERT OR REPLACE INTO handoff_offers (chat, signature, expires) VALUES (?, ?, ?)
            """, (chat_token, signature, now + HANDOFF_OFFER_SECONDS))
        return chat_token

    def confirm_handoff(self, customer, chat_token, signature, message, details, language):
        if chat_token is None:
            return None
        ticket = secrets.token_urlsafe(16)
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            now = int(time.time())
            self.require_customer(db, customer)
            chat = db.execute("""
                SELECT reference, ticket, signature, expires
                FROM chat_sessions LEFT JOIN handoff_offers ON chat = token
                WHERE token = ? AND customer = ?
            """, (chat_token, customer)).fetchone()
            if chat is None:
                return None
            if chat["signature"] != signature or chat["expires"] <= now:
                raise ValueError("Ask for staff help again before confirming.")
            reference = chat["reference"]
            if chat["ticket"]:
                return chat["ticket"], reference
            db.execute("INSERT INTO tickets (id, customer, updated) VALUES (?, ?, ?)",
                       (ticket, customer, int(time.time())))
            db.execute("INSERT INTO messages (ticket, sender, text) VALUES (?, ?, ?)",
                       (ticket, "customer", message))
            db.execute("""
                INSERT INTO chat_details
                    (ticket, customer_name, order_reference, product, order_status, language)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (ticket, details.get("customer_name", "Guest"), details.get("order_reference", ""),
                  details.get("product", ""), details.get("order_status", ""), language))
            db.execute("UPDATE chat_sessions SET ticket = ? WHERE token = ?", (ticket, chat_token))
        return ticket, reference

    def inbox(self, staff, offset=0, limit=100):
        with self.db() as db:
            rows = db.execute("""
                SELECT id, assignee, COALESCE(s.reference, printf('RJ-%06d', number)) AS reference,
                       customer_name, order_reference, product, order_status, language
                FROM tickets JOIN chat_details AS d ON d.ticket = id
                LEFT JOIN chat_sessions AS s ON s.ticket = id
                WHERE closed = 0 AND (assignee IS NULL OR assignee = ?)
                ORDER BY updated DESC, id LIMIT ? OFFSET ?
            """, (staff, limit, offset)).fetchall()
        return [dict(row) for row in rows]

    def conversation(self, ticket, *, customer=None, staff=None):
        with self.db() as db:
            # Keep the access decision and transcript in the same SQLite snapshot.
            db.execute("BEGIN")
            row = db.execute("""
                SELECT id, assignee, closed, COALESCE(s.reference, printf('RJ-%06d', number)) AS reference,
                       customer_name, order_reference, product, order_status, language
                FROM tickets JOIN chat_details AS d ON d.ticket = id
                LEFT JOIN chat_sessions AS s ON s.ticket = id
                WHERE id = ? AND (
                    tickets.customer = ? OR (? IS NOT NULL AND (assignee IS NULL OR assignee = ?))
                )
            """, (ticket, customer, staff, staff)).fetchone()
            if row is None:
                return None
            messages = db.execute("""
                SELECT sender, text FROM (
                    SELECT id, sender, text FROM messages WHERE ticket = ?
                    ORDER BY id DESC LIMIT 100
                ) ORDER BY id
            """, (ticket,)).fetchall()
        return {**dict(row), "messages": [dict(message) for message in messages]}

    def change_assignment(self, ticket, staff, action, token):
        queries = {
            "claim": "UPDATE tickets SET assignee = ? WHERE id = ? AND closed = 0 AND assignee IS NULL",
            "release": "UPDATE tickets SET assignee = NULL WHERE assignee = ? AND id = ? AND closed = 0",
            "close": "UPDATE tickets SET closed = 1 WHERE assignee = ? AND id = ? AND closed = 0",
        }
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            self.require_staff(db, staff, token)
            return db.execute(queries[action], (staff, ticket)).rowcount == 1

    def reply(self, ticket, actor, message, is_staff, token=None):
        owner = "assignee" if is_staff else "customer"
        sender = "staff" if is_staff else "customer"
        # The first write checks both ownership and open status in the same transaction.
        query = (
            "UPDATE tickets SET updated = ? WHERE id = ? AND closed = 0 AND "
            + owner + " = ?"
        )
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            if is_staff:
                self.require_staff(db, actor, token)
            else:
                self.require_customer(db, actor)
            updated = db.execute(query, (int(time.time()), ticket, actor)).rowcount
            if updated:
                db.execute("INSERT INTO messages (ticket, sender, text) VALUES (?, ?, ?)",
                           (ticket, sender, message))
        return updated == 1
