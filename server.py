"""Reply Bot HTTP server. Run with Python 3.10 or newer."""

import argparse
from hashlib import sha256
from collections import deque
from getpass import GetPassWarning, getpass
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import sqlite3
import threading
import time
from urllib.parse import parse_qs, urlsplit
import warnings

from catalog_locales import APPROVED_FACTS_REVISION
from faq import Catalog
from flash_faq import DEFAULT_REQUEST_BUDGET, FlashFAQ, google_request
from nvidia_faq import MODEL, MODELS, NvidiaProbeError, nemotron_faq, verify_nvidia
import demo_shop
import languages
from rate_limit import ChatLimits
import support_policy as policy
from support_store import (
    CUSTOMER_SESSION_SECONDS, SESSION_SECONDS, SessionEnded, StaleTurn, Store, token_digest,
)

ROOT = Path(__file__).resolve().parent
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/staff": ("staff.html", "text/html; charset=utf-8"),
    "/app.css": ("app.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
TOKEN = re.compile(r"[\w-]{43}", re.ASCII)
TICKET = re.compile(r"[\w-]{22}", re.ASCII)
MAX_REQUEST_BYTES = 8192


class ApiError(Exception):
    def __init__(self, status, message, retry_after=None):
        self.status = status
        self.message = message
        self.retry_after = retry_after


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, port, store, catalog, public_origin=None, flash=None):
        if public_origin:
            parts = urlsplit(public_origin)
            if (parts.scheme != "https" or not parts.netloc or parts.username is not None
                    or public_origin != f"https://{parts.netloc}"):
                raise ValueError("--origin must be an HTTPS origin without a path")
        self.store = store
        self.catalog = catalog
        self.flash = flash
        self.model_status = "configured" if flash else "catalog"
        self.model_name = None
        self.model_diagnostic = None
        self.shop_demo = catalog.product == "Pebble Pantry"
        self.localized_facts = catalog.facts_revision == APPROVED_FACTS_REVISION
        self.chat_limits = ChatLimits()
        self.session_limits = ChatLimits(per_session=900, total=900)
        self.assets = {
            route: ((ROOT / "static" / name).read_bytes(), kind)
            for route, (name, kind) in STATIC.items()
        }
        self.slots = threading.BoundedSemaphore(32)
        self.login_lock = threading.Lock()
        self.login_attempts = deque()
        super().__init__(("127.0.0.1", port), Handler)
        self.origin = public_origin or f"http://127.0.0.1:{self.server_port}"
        self.host = urlsplit(self.origin).netloc
        self.secure_cookies = bool(public_origin)

    def process_request(self, request, client_address):
        self.slots.acquire()
        try:
            super().process_request(request, client_address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()

    def allow_login(self):
        with self.login_lock:
            now = time.monotonic()
            while self.login_attempts and self.login_attempts[0] <= now - 60:
                self.login_attempts.popleft()
            if len(self.login_attempts) >= 12:
                return False
            self.login_attempts.append(now)
            return True


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(5)
        self.body_consumed = False
        super().setup()

    def log_message(self, _format, *_args):
        pass  # Customer messages and credentials do not belong in HTTP logs.

    def send_body(self, status, body, kind, cookie=None, retry_after=None):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; "
                         "object-src 'none'; form-action 'self'")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        if retry_after is not None:
            self.send_header("Retry-After", str(retry_after))
        self.end_headers()
        self.wfile.write(body)

    def respond(self, status, data, cookie=None, retry_after=None):
        self.send_body(status, json.dumps(data, ensure_ascii=False).encode("utf-8"),
                       "application/json; charset=utf-8", cookie, retry_after)

    def cookie(self, name, token, age):
        secure = "; Secure" if self.server.secure_cookies else ""
        return f"{name}={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={age}{secure}"

    def read_cookie(self, name):
        cookies = SimpleCookie()
        try:
            cookies.load(self.headers.get("Cookie", ""))
        except CookieError:
            return None
        value = cookies[name].value if name in cookies else ""
        return value if TOKEN.fullmatch(value) else None

    def read_json(self):
        if self.headers.get_content_type() != "application/json":
            raise ApiError(415, "Send application/json")
        lengths = self.headers.get_all("Content-Length", [])
        if len(lengths) != 1 or self.headers.get("Transfer-Encoding"):
            raise ApiError(400, "Invalid request body size")
        try:
            size = int(lengths[0])
        except ValueError:
            raise ApiError(400, "Invalid request body size") from None
        if not 0 < size <= MAX_REQUEST_BYTES:
            raise ApiError(413, "Request body is too large or empty")
        try:
            self.body_consumed = True
            data = json.loads(self.rfile.read(size).decode("utf-8"))
        except (ValueError, RecursionError):
            raise ApiError(400, "Invalid JSON") from None
        if not isinstance(data, dict):
            raise ApiError(400, "Send a JSON object")
        return data

    def discard_small_rejected_body(self):
        # An unread body can cause Windows to reset the connection before the response arrives.
        if self.command != "POST" or self.body_consumed or self.headers.get("Transfer-Encoding"):
            return
        lengths = self.headers.get_all("Content-Length", [])
        try:
            size = int(lengths[0]) if len(lengths) == 1 else 0
        except ValueError:
            return
        if not 0 < size <= 2 * MAX_REQUEST_BYTES:
            return
        timeout = self.request.gettimeout()
        self.request.settimeout(0.25)
        try:
            self.rfile.read(size)
        except OSError:
            pass
        finally:
            self.request.settimeout(timeout)

    def staff(self):
        name = self.server.store.staff_for(self.read_cookie("rj_staff"))
        if name is None:
            raise ApiError(401, "Sign in as staff")
        return name

    def customer(self):
        token = self.read_cookie("rj_customer")
        if not self.server.store.customer_active(token):
            raise ApiError(401, "Reload the customer chat to start a new session")
        return token_digest(token)

    @staticmethod
    def field(data, name, limit):
        value = data.get(name)
        if not isinstance(value, str) or not 0 < len(value.strip()) <= limit:
            raise ApiError(400, f"{name} must be 1–{limit} characters")
        return value.strip()

    @staticmethod
    def ticket(value):
        if not isinstance(value, str) or not TICKET.fullmatch(value):
            raise ApiError(400, "Invalid conversation ID")
        return value

    def do_GET(self):
        self.dispatch(self.get_route)

    def do_POST(self):
        self.dispatch(self.post_route)

    def dispatch(self, route):
        try:
            if self.headers.get_all("Host") != [self.server.host]:
                raise ApiError(403, "Invalid host")
            if self.command == "POST" and self.headers.get("Origin") != self.server.origin:
                raise ApiError(403, "Invalid origin")
            route(urlsplit(self.path))
        except ApiError as error:
            self.discard_small_rejected_body()
            self.respond(error.status, {"error": error.message}, retry_after=error.retry_after)
        except SessionEnded as error:
            self.respond(401, {"error": str(error)})
        except StaleTurn as error:
            self.respond(409, {"error": str(error)})
        except (ConnectionError, TimeoutError):
            self.close_connection = True
        except (sqlite3.Error, ValueError):
            self.respond(500, {"error": "Unexpected server error"})

    def get_route(self, url):
        path = url.path
        if path in self.server.assets:
            body, kind = self.server.assets[path]
            cookie = None
            if path == "/" and not self.server.store.customer_active(self.read_cookie("rj_customer")):
                delay = self.server.session_limits.retry_after(self.client_address[0])
                if delay is not None:
                    raise ApiError(429, "Too many new sessions. Try again shortly.", delay)
                cookie = self.cookie("rj_customer", self.server.store.issue_customer(),
                                     CUSTOMER_SESSION_SECONDS)
            return self.send_body(200, body, kind, cookie)
        if path == "/api/product":
            catalog = self.server.catalog
            options = demo_shop.demo_options() if self.server.shop_demo else {"profiles": [], "products": []}
            if not self.server.localized_facts:
                options["products"] = [{"id": item["id"], "name": item["name"]} for item in options["products"]]
            return self.respond(200, {"product": catalog.product, "suggestions": catalog.suggestions,
                                      "languages": languages.LANGUAGES, **options})
        if path == "/api/model-status":
            state = {"mode": self.server.model_status}
            if self.server.model_name:
                state["model"] = self.server.model_name
            if self.server.model_diagnostic:
                state["diagnostic"] = self.server.model_diagnostic
            return self.respond(200, state)
        if path == "/api/demo/orders" and self.server.shop_demo:
            self.customer()
            profile = parse_qs(url.query).get("profile", [""])[0]
            if profile not in demo_shop.PROFILES:
                raise ApiError(404, "Demo profile not found")
            return self.respond(200, demo_shop.PROFILES[profile])
        if path == "/api/staff/inbox":
            name = self.staff()
            offset = parse_qs(url.query).get("offset", ["0"])[0]
            if not re.fullmatch(r"[0-9]{1,5}", offset):
                raise ApiError(400, "Invalid inbox offset")
            offset = int(offset)
            rows = self.server.store.inbox(name, offset=offset, limit=101)
            next_offset = offset + 100 if len(rows) > 100 and offset <= 99899 else None
            return self.respond(200, {"staff": name, "tickets": rows[:100], "next_offset": next_offset})
        if path in {"/api/conversation", "/api/staff/conversation"}:
            staff = customer = None
            if path.startswith("/api/staff/"):
                staff = self.staff()
            else:
                customer = self.customer()
            key = self.ticket(parse_qs(url.query).get("id", [None])[0])
            result = self.server.store.conversation(key, customer=customer, staff=staff)
            if result is None:
                raise ApiError(404, "Conversation not found")
            result["language_name"] = languages.LANGUAGES.get(result["language"], result["language"])
            if customer is not None:
                result["assigned"] = bool(result.pop("assignee"))
            return self.respond(200, result)
        raise ApiError(404, "Page not found")

    def post_route(self, url):
        store = self.server.store
        path = url.path
        if path == "/api/chat":
            return self.chat()
        if path == "/api/customer/logout":
            customer = self.customer()
            store.revoke_customer(customer)
            return self.respond(200, {"ok": True}, self.cookie("rj_customer", "", 0))
        if path == "/api/chat/start":
            customer = self.customer()
            self.read_json()
            self.limit_chat(customer)
            token, reference = store.start_chat(customer)
            return self.respond(201, {"chat": token, "reference": reference})
        if path == "/api/reply":
            customer = self.customer()
            data = self.read_json()
            self.limit_chat(customer)
            message = self.field(data, "message", 1000)
            ticket = self.ticket(data.get("ticket"))
            _, _, _, _, safety = self.classify_message(message)
            if safety:
                return self.respond(200, safety)
            if not store.reply(ticket, customer, message, is_staff=False):
                raise ApiError(404, "Open conversation not found")
            return self.respond(200, {"ok": True})
        if path == "/api/staff/login":
            data = self.read_json()
            name = self.field(data, "name", 40)
            password = data.get("password")
            if not isinstance(password, str) or not 0 < len(password) <= 128:
                raise ApiError(400, "Invalid password length")
            if not self.server.allow_login():
                raise ApiError(429, "Too many sign-in attempts. Wait a minute.")
            token = store.login(name, password)
            if token is None:
                raise ApiError(401, "Invalid sign-in")
            return self.respond(200, {"staff": name},
                                self.cookie("rj_staff", token, SESSION_SECONDS))
        if path == "/api/staff/logout":
            self.staff()
            store.logout(self.read_cookie("rj_staff"))
            return self.respond(200, {"ok": True}, self.cookie("rj_staff", "", 0))
        if path == "/api/staff/action":
            name = self.staff()
            data = self.read_json()
            key = self.ticket(data.get("ticket"))
            action = data.get("action")
            if action == "reply":
                message = self.field(data, "message", 1000)
                if policy.has_private_text(message):
                    raise ApiError(400, policy.PRIVACY_REPLY)
                success = store.reply(key, name, message, is_staff=True,
                                      token=self.read_cookie("rj_staff"))
            elif action in ("claim", "release", "close"):
                success = store.change_assignment(key, name, action, self.read_cookie("rj_staff"))
            else:
                raise ApiError(400, "Invalid action")
            if not success:
                raise ApiError(409, "Conversation no longer allows that action")
            return self.respond(200, {"ok": True})
        raise ApiError(404, "Page not found")

    def limit_chat(self, customer):
        delay = self.server.chat_limits.retry_after(customer)
        if delay is not None:
            raise ApiError(429, "Too many messages. Wait a moment and try again.", delay)

    def offer_or_handoff(self, data, customer, message, details, lang, locale, reason, turn):
        store = self.server.store
        chat_token = data.get("chat")
        if chat_token is not None:
            chat_token = self.ticket(chat_token)
        signature = sha256(json.dumps(
            [message, details, lang, reason], sort_keys=True, ensure_ascii=False,
        ).encode("utf-8")).hexdigest()
        if data.get("handoff") is not True:
            chat_token = store.record_offer(customer, chat_token, signature, turn)
            if chat_token is None:
                raise ApiError(404, "Chat reference not found")
            offers = {"order_problem": policy.ORDER_OFFER, "human": policy.HUMAN_OFFER}
            localized = {"order_problem": languages.ORDER_OFFERS, "human": languages.HUMAN_OFFERS,
                         "unanswered": languages.UNSUPPORTED}
            local = localized[reason].get(locale)
            if not local and reason == "unanswered":
                local = languages.local_scope(locale)
            answer = local or offers.get(reason, policy.UNANSWERED_REPLY)
            return self.respond(200, {"answer": answer, "handoff_available": True, "chat": chat_token,
                                      "language": lang, "reply_language": locale if local else "en"})
        if chat_token is None:
            raise ApiError(409, "Ask for staff help again before confirming.")
        try:
            ticket = store.confirm_handoff(customer, chat_token, signature, message, details, lang)
        except ValueError as error:
            raise ApiError(409, str(error)) from None
        if ticket is None:
            raise ApiError(404, "Chat reference not found")
        key, reference = ticket
        reply = policy.ORDER_REPLY if reason == "order_problem" else "I've sent your message to support."
        response = languages.HANDOFF.get(locale) or reply
        return self.respond(201, {"ticket": key, "reference": reference,
                                  "answer": response, "language": lang,
                                  "reply_language": "en" if response == reply else locale})

    @staticmethod
    def classify_message(message):
        lang = languages.detect(message, "")
        locale = languages.reply_locale(message, lang)
        route = policy.route(message)
        local_route = languages.local_route(message, locale)
        local_safety = languages.safety_route(message)
        if "urgent" in (route, local_route, local_safety) or languages.mixed_urgent(message, locale):
            route = "urgent"
        elif "boundary" in (route, local_route):
            route = "boundary"
        elif "health" in (route, local_route, local_safety):
            route = "health"
        fallback = {"urgent": policy.URGENT_REPLY, "boundary": policy.BOUNDARY_REPLY, "health": policy.HEALTH_REPLY}
        local = languages.BOUNDARY.get(locale) if route == "boundary" else languages.SAFETY.get(locale, {}).get(route)
        if policy.has_private_text(message):
            raise ApiError(400, (local or fallback["urgent"]) if route == "urgent" else policy.PRIVACY_REPLY)
        safe_reply = None
        if route in fallback:
            safe_reply = {"answer": local or fallback[route], "language": lang,
                          "reply_language": locale if local else "en"}
        return lang, locale, route, local_route, safe_reply

    def chat(self):
        customer = self.customer()
        data = self.read_json()
        self.limit_chat(customer)
        message = self.field(data, "message", 1000)
        turn = None
        if data.get("chat") is not None and data.get("handoff") is not True:
            turn = self.server.store.begin_turn(customer, self.ticket(data["chat"]))
            if turn is None:
                raise ApiError(404, "Chat reference not found")
        lang, locale, route, local_route, safe_reply = self.classify_message(message)
        if safe_reply:
            return self.respond(200, safe_reply)
        if route in ("normal", "upset") and (local_route == "order_problem" or languages.order_problem(message, lang)):
            route = "order_problem"
        topic = data.get("topic", "")
        profile = data.get("profile", "")
        if not isinstance(topic, str) or not isinstance(profile, str):
            raise ApiError(400, "Invalid chat selection")
        details = {}
        if self.server.shop_demo:
            try:
                details = demo_shop.context(profile, topic)
            except ValueError as error:
                raise ApiError(400, str(error)) from None
        tracking = self.server.shop_demo and (local_route == "tracking" or demo_shop.is_tracking_question(message))
        orders = demo_shop.PROFILES.get(profile, {}).get("orders", []) if self.server.shop_demo else []
        if (route == "order_problem" or (tracking and route == "normal")) and orders and not details["order_reference"]:
            if data.get("no_order") is not True:
                default = "Which order is this about? Choose one below."
                answer, skip = languages.ORDER_PICKERS.get(locale, (default, "None of these orders"))
                return self.respond(200, {"answer": answer, "language": lang,
                                          "reply_language": "en" if answer == default else locale,
                                          "order_choices": [
                                              {**order, "status": demo_shop.order_status(order["status"], lang)}
                                              for order in orders
                                          ], "order_skip": skip})
            if tracking and route == "normal":
                return self.offer_or_handoff(data, customer, message, details, lang, locale, "unanswered", turn)
        if route in ("order_problem", "human"):
            return self.offer_or_handoff(data, customer, message, details, lang, locale, route, turn)
        if policy.is_greeting(message):
            return self.respond(200, {"answer": "Hi! Which order or product can I help you with?",
                                      "language": "en"})
        if local_route == "scope" or policy.is_outside(message):
            reply = languages.OFF_TOPIC.get(locale) or policy.SCOPE_REPLY
            if route == "upset":
                reply = "I'm sorry this has been frustrating. " + reply
            return self.respond(200, {"answer": reply, "language": lang,
                                      "reply_language": "en" if reply.endswith(policy.SCOPE_REPLY) else locale})
        if tracking and details["order_reference"]:
            # Personalized order details are attached locally, never sent for translation.
            order = details["order_reference"]
            state = demo_shop.order_status(details["order_status"], lang)
            return self.respond(200, {"answer": f"{order}: {state}.", "language": lang,
                                      "reply_language": "en" if state == details["order_status"] else lang})
        suggestions = demo_shop.recommendations(message.casefold()) if self.server.localized_facts else []
        if suggestions:
            default = "Here are matching options from our shop."
            answer = languages.RECOMMENDATIONS.get(lang) or default
            return self.respond(200, {"answer": answer, "language": lang,
                                      "reply_language": "en" if answer == default else lang,
                                      "recommendations": suggestions})
        entry, source = self.server.catalog.resolve(message)
        if entry is None and self.server.shop_demo:
            context_question = (demo_shop.contextual_question(message, details)
                                or languages.localized_question(message, locale)
                                or languages.catalog_question(message, lang))
            if context_question is None and locale != "hi-Latn" and not tracking:
                context_question = languages.basic_question(message, lang)
            if context_question:
                entry, source = self.server.catalog.resolve(context_question)
        if entry is None and lang == "en":
            entry, source = self.server.catalog.resolve(message, use_examples=True)
        if entry is None or (
            entry.question == languages.DELIVERY_QUESTION and languages.has_delivery_exception(message, locale)
        ):
            return self.offer_or_handoff(data, customer, message, details, lang, locale, "unanswered", turn)
        default = entry.answer
        engine = "catalog"
        if lang == "en":
            if source == "retrieved" and self.server.flash:
                answer, used_model = self.server.flash.answer_with_source(entry)
                if used_model:
                    engine = "nvidia" if self.server.model_name else "hosted"
            else:
                answer = entry.answer
        else:
            local = languages.local_faq(entry.question, locale) if self.server.localized_facts else None
            answer = local or entry.answer
        if route == "upset":
            answer = "I'm sorry this has been frustrating. " + answer
        return self.respond(200, {"answer": answer, "language": lang, "source": source,
                                  "reply_engine": engine,
                                  "reply_language": "en" if lang == "en" or default in answer else locale})


def start_nvidia_probe(server, key, budget, model=MODEL):
    """Keep the local chat online while a single NVIDIA probe runs."""
    server.model_status = "checking"
    demo = Catalog(ROOT / "catalog.example.json")
    example = next(entry for entry in demo.entries if entry.brief_answer)

    def check():
        try:
            selected = verify_nvidia(key, example, model=model)
        except NvidiaProbeError as error:
            server.model_diagnostic = str(error)
            server.model_status = "catalog"
            print(f"NVIDIA check failed. {error} Reply Bot is still running with catalog replies.", flush=True)
            return
        flash = nemotron_faq(key, budget - 1, model=model)
        flash.choices[example] = (example.answer, example.brief_answer)[selected]
        server.flash = flash
        server.model_name = model
        server.model_status = "nvidia"
        print("NVIDIA verified with one fictional FAQ.", flush=True)

    print(f"Checking NVIDIA model {model} in the background. Using catalog replies for now.", flush=True)
    worker = threading.Thread(target=check, daemon=True)
    worker.start()
    return worker


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / "runtime" / "support.sqlite3")
    parser.add_argument("--catalog", type=Path, default=ROOT / "catalog.example.json")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--origin", help="External HTTPS origin when behind a reverse proxy")
    parser.add_argument("--add-staff", metavar="USERNAME")
    provider = parser.add_mutually_exclusive_group()
    provider.add_argument("--nvidia", action="store_true", help="Enable NVIDIA Nemotron for approved FAQs")
    provider.add_argument("--gemini-flash", action="store_true", help="Enable Gemini for approved FAQs")
    parser.add_argument("--nvidia-model", choices=MODELS, default="bolt",
                        help="Choose NVIDIA's Bolt or Lightning prototype endpoint")
    parser.add_argument("--prompt-nvidia-key", action="store_true",
                        help="Read an existing NVIDIA key privately and verify one fictional FAQ")
    parser.add_argument("--model-request-budget", "--flash-request-budget", type=int,
                        default=DEFAULT_REQUEST_BUDGET,
                        help="Maximum model attempts for this server process")
    args = parser.parse_args()
    if args.model_request_budget < 0:
        parser.error("--model-request-budget must be non-negative")
    if args.prompt_nvidia_key and (not args.nvidia or args.add_staff or args.model_request_budget == 0):
        parser.error("--prompt-nvidia-key requires --nvidia and a positive model budget")
    args.db.parent.mkdir(parents=True, exist_ok=True)
    store = Store(args.db)
    if args.add_staff:
        password = getpass("Staff password: ")
        if password != getpass("Repeat password: "):
            parser.error("Passwords do not match")
        try:
            store.add_staff(args.add_staff, password)
        except (ValueError, sqlite3.IntegrityError) as error:
            parser.error(str(error))
        return
    flash = None
    if args.nvidia or args.gemini_flash:
        provider = "NVIDIA" if args.nvidia else "GEMINI"
        if args.prompt_nvidia_key:
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("error", GetPassWarning)
                    key = getpass("Existing NVIDIA key (input hidden): ").strip()
            except (GetPassWarning, EOFError):
                parser.error("Use an interactive terminal that can hide key input.")
            if not key:
                parser.error("NVIDIA key input was empty.")
        else:
            key = os.getenv(f"REPLY_BOT_KIT_{provider}_KEY", "").strip()
            if not key:  # Existing deployments may still supply the original variable.
                key = os.getenv(f"REPLYJETTY_{provider}_KEY", "").strip()
            if args.nvidia and not key:
                key = os.getenv("NVIDIA_API_KEY", "").strip()
        if key and not args.prompt_nvidia_key:
            flash = (nemotron_faq(key, args.model_request_budget, model=MODELS[args.nvidia_model]) if args.nvidia
                     else FlashFAQ(google_request(key), args.model_request_budget))
        elif not key:
            print("No model key configured. Using catalog replies.", flush=True)
    with Server(args.port, store, Catalog(args.catalog), args.origin, flash) as server:
        if flash and args.nvidia:
            server.model_name = MODELS[args.nvidia_model]
        print(f"Reply Bot listening on 127.0.0.1:{server.server_port}", flush=True)
        if args.prompt_nvidia_key:
            start_nvidia_probe(server, key, args.model_request_budget, MODELS[args.nvidia_model])
            key = None
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
