# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Serwer MCP (Model Context Protocol) dla Plane - dostep "na zywo" do zadan.

W odroznieniu od konektora Graph (sync_service.py), ktory KOPIUJE zadania do
Microsoft 365, ten serwer niczego nie kopiuje: Copilot (albo inny klient MCP)
wywoluje narzedzia, a serwer w tej samej chwili pyta REST API Plane.

Bez PLANE_WRITE_TOKEN serwer jest TYLKO DO ODCZYTU. Z drugim bot tokenem z God Mode ("Acts for the person
(MCP)") i logowaniem Entra dochodza zmiany zadan, zawsze dwuetapowo: narzedzie prepare_... (nic nie zmienia,
zwraca pytanie do uzytkownika i jednorazowy kod potwierdzenia) -> uzytkownik potwierdza -> confirm_... (dopiero
tu zmiana w Plane):
  - status:                                 prepare_work_item_state_change -> confirm_work_item_state_change
  - nazwa, opis, priorytet, osoby, daty:    prepare_work_item_update       -> confirm_work_item_change
  - komentarz:                              prepare_work_item_comment      -> confirm_work_item_change
  - nowe zadanie (lider projektu):          prepare_work_item_create       -> confirm_work_item_change
  - usuniecie zadania (lider projektu):     prepare_work_item_delete       -> confirm_work_item_change
Kazde zapytanie idzie w imieniu zalogowanej osoby (naglowek X-Plane-Act-As): Plane pokazuje jej tylko jej
zadania (liderowi projektu takze nieprzypisane) i w historii zadania widac te osobe, nie bota.

Uruchamianie:
  python plane_mcp_server.py                      # stdio (VS Code, Claude Desktop, MCP Inspector)
  python plane_mcp_server.py --transport http     # Streamable HTTP pod /mcp (Copilot, Copilot Studio)
  python plane_mcp_server.py --http               # to samo; albo MCP_TRANSPORT=http (domyslnie stdio)

Zmienne srodowiskowe (plik .env):
  PLANE_BASE_URL, PLANE_WORKSPACE_SLUG, PLANE_API_TOKEN   - te same co dla synchronizacji
  PLANE_SSL_CERT_PATH   - plik .pem z pelnym lancuchem certyfikatow serwera Plane (zalecane)
  PLANE_SSL_VERIFY      - "false" wylacza weryfikacje certyfikatu (tylko do testow!)
  PLANE_MCP_CACHE_TTL   - ile sekund trzymac pobrane zadania w pamieci (domyslnie 120)
  PLANE_WRITE_TOKEN     - drugi bot token z God Mode, "Acts for the person (MCP)"; wlacza zmiany z potwierdzeniem
                          (tylko z MCP_AUTH_MODE=entra) i czytanie w imieniu osoby
  MCP_CONFIRM_SECRET    - klucz do podpisywania kodow potwierdzenia; wymagany przy kilku instancjach
                          serwera (bez niego kazdy proces losuje wlasny klucz). Kod dziala raz - w obrebie
                          jednej instancji serwera.
  MCP_DEV_ACT_AS        - TYLKO TESTY LOKALNE: e-mail osoby, w imieniu ktorej serwer dziala bez logowania
                          (MCP_AUTH_MODE=none, stdio albo localhost), np. w MCP Inspectorze; albo z
                          MCP_AUTH_MODE=apikey za tunelem (np. Copilot Studio) - nasluch nadal tylko na localhost

  MCP_TRANSPORT         - stdio | http   (domyslnie stdio; to samo co --transport)
  MCP_AUTH_MODE         - none | apikey | entra   (domyslnie none)
  MCP_API_KEY           - dla apikey: klient wysyla naglowek "x-api-key: <klucz>" albo "Authorization: Bearer <klucz>"
  MCP_ENTRA_AUDIENCE    - dla entra: dozwolone wartosci 'aud' tokena, po przecinku
                          (np. "api://<client-id>,<client-id>")
  MCP_ENTRA_TENANT_ID   - dla entra: tenant (domyslnie AZURE_TENANT_ID)
  MCP_ENTRA_REQUIRED_SCOPES - dla entra: wymagane scope'y, po przecinku (opcjonalnie)
  MCP_PUBLIC_URL        - publiczny adres serwera, np. https://plane-mcp.firma.pl
  MCP_HOST, MCP_PORT    - adres nasluchu dla HTTP (domyslnie 127.0.0.1:8000)
  MCP_ALLOWED_HOSTS     - dodatkowe dozwolone wartosci naglowka Host, po przecinku
  MCP_ALLOWED_ORIGINS   - dodatkowe dozwolone wartosci naglowka Origin (klienci przegladarkowi)
  MCP_ALLOW_ANONYMOUS   - "true" pozwala wystawic HTTP bez uwierzytelniania poza localhost

Uprawnienia:
  - none / apikey: kazdy, kto ma dostep do serwera, widzi wszystko, co widzi token API Plane.
  - entra: serwer weryfikuje token Entra ID uzytkownika i pokazuje mu dane wedlug
    DEFAULT_ACL_TYPE (ta sama zasada co w synchronizacji):
      precise  - projekty, w ktorych jest czlonkiem, i tylko zadania do niego przypisane
                 (wprost albo przez przypisana grupe),
      project  - wszystkie zadania projektow, w ktorych jest czlonkiem (jak w Plane),
      everyone - wszystko, co widzi token API Plane.
"""
import argparse
import base64
import contextvars
import functools
import hashlib
import inspect
import hmac
import html
import json
import logging
import os
import re
import sys
import threading
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import anyio.to_thread
import requests
from dotenv import load_dotenv
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.server.mcpserver.utilities.func_metadata import _convert_to_content
from mcp.types import CallToolResult, ResourceLink, ToolAnnotations
from starlette.requests import Request
from starlette.responses import JSONResponse

from graph_users import resolve_user_emails
from html_text import html_to_text
import plane_labels
from plane_labels import priority_labels, state_labels

load_dotenv(Path(__file__).with_name(".env"))

# W trybie stdio standardowe wyjscie nalezy do protokolu - logi ida wylacznie na stderr.
logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("plane-mcp")


def _env(name, default=""):
    return (os.getenv(name) or default).strip()


def _env_list(name):
    return [v.strip() for v in _env(name).split(",") if v.strip()]


def _require(name):
    value = _env(name)
    if not value:
        sys.exit("Brakuje zmiennej srodowiskowej '" + name + "' (plik .env).")
    return value


PLANE_BASE_URL = _require("PLANE_BASE_URL").rstrip("/")
PLANE_WORKSPACE_SLUG = _require("PLANE_WORKSPACE_SLUG")
PLANE_API_TOKEN = _require("PLANE_API_TOKEN")
# PLANE_API_URL: adres, pod ktorym wolamy API (np. wewnetrzny http://api:8000); linki do zadan
# zawsze z publicznego PLANE_BASE_URL.
API_ROOT = (_env("PLANE_API_URL") or PLANE_BASE_URL).rstrip("/") + "/api/v1/workspaces/" + PLANE_WORKSPACE_SLUG

CACHE_TTL = int(_env("PLANE_MCP_CACHE_TTL", "120"))
STRUCTURE_TTL = 300          # projekty, czlonkowie, stany zmieniaja sie rzadko
MAX_ITEMS_PER_PROJECT = 5000
MAX_DESCRIPTION_CHARS = 12000

AUTH_MODE = _env("MCP_AUTH_MODE", "none").lower()
if AUTH_MODE not in ("none", "apikey", "entra"):
    sys.exit("MCP_AUTH_MODE musi miec wartosc: none, apikey albo entra.")

# W trybie entra: ta sama zasada co ACL synchronizacji (DEFAULT_ACL_TYPE).
VISIBILITY = _env("DEFAULT_ACL_TYPE", "precise").lower()
if VISIBILITY not in ("precise", "project", "everyone"):
    sys.exit("DEFAULT_ACL_TYPE musi miec wartosc: precise, project albo everyone.")

# Zmiany zadan (zawsze z potwierdzeniem uzytkownika) ida drugim bot tokenem z God Mode, "Acts for the person
# (MCP)": kazde zapytanie w imieniu osoby z naglowka X-Plane-Act-As, a Plane pokazuje i pozwala zmieniac tylko
# jej zadania (lider projektu: tez nieprzypisane). Bez logowania Entra serwer nie wie, kto pyta - wtedy tylko czyta.
PLANE_WRITE_TOKEN = _env("PLANE_WRITE_TOKEN")
ACT_AS_HEADER = "X-Plane-Act-As"
# Tylko do testow na wlasnym komputerze (MCP Inspector): e-mail osoby, w imieniu ktorej serwer dziala bez
# logowania. Z MCP_AUTH_MODE=none (stdio albo localhost) albo z MCP_AUTH_MODE=apikey (jedna osoba testuje
# serwer za tunelem, np. z Copilot Studio; nasluch nadal tylko na localhost) - patrz main().
DEV_ACT_AS = _env("MCP_DEV_ACT_AS").lower()
if DEV_ACT_AS and AUTH_MODE == "entra":
    sys.exit("MCP_DEV_ACT_AS dziala tylko z MCP_AUTH_MODE=none albo apikey (testy). Usun go przy logowaniu Entra.")
ALLOW_WRITE = bool(PLANE_WRITE_TOKEN) and (AUTH_MODE == "entra" or bool(DEV_ACT_AS))
if PLANE_WRITE_TOKEN and not ALLOW_WRITE:
    log.warning("PLANE_WRITE_TOKEN jest ustawiony, ale zmiany dzialaja tylko z MCP_AUTH_MODE=entra - serwer tylko czyta.")
if _env("PLANE_MCP_ALLOW_WRITE"):
    log.warning("PLANE_MCP_ALLOW_WRITE nie jest juz uzywany: zmiany wlacza PLANE_WRITE_TOKEN (bot token dla MCP).")
if DEV_ACT_AS:
    log.warning("MCP_DEV_ACT_AS=%s - TRYB TESTOWY: kazde wywolanie idzie w imieniu tej osoby, bez logowania.",
                DEV_ACT_AS)


# --------------------------------------------------------------------------- #
# Klient REST API Plane
# --------------------------------------------------------------------------- #

class PlaneError(ToolError):
    """Przewidziany blad: jego tresc trafia do modelu jako czytelny komunikat (ToolError).
    Komunikaty sa po polsku, wiec dopisujemy polecenie po angielsku, w jakim jezyku odpowiedziec: bez niego
    asystent odpowiadal po polsku takze komus, kto pisze po angielsku. Bez nazwy jezyka male modele rozumialy
    "the language they wrote in" jako jezyk danych w Plane (polski)."""

    LANGUAGE_HINT = (" [Note for the assistant: reply in the language of the user's own question, not in Polish just "
                     "because Plane data and this message are in Polish.]")
    NAMED_HINT = " [Note for the assistant: reply to the user in {name}.]"

    def __init__(self, message="", language=None):
        message = str(message)
        if language is None:
            language = _REPLY_LANGUAGE.get()  # 'language' podany narzedziu, ktore wlasnie dziala
        if "[Note for the assistant:" not in message:
            code = _note_language(language) if language else None
            if code == "en" and not str(language).strip().lower().startswith("en"):
                code = None  # nieznany kod: nie zgadujemy angielskiego
            message += self.NAMED_HINT.format(name=LANGUAGE_NAMES[code]) if code else self.LANGUAGE_HINT
        super().__init__(message)


# Nazwy jezykow interfejsu Plane po angielsku, do polecenia dla asystenta
LANGUAGE_NAMES = {
    "be": "Belarusian", "bg": "Bulgarian", "cs": "Czech", "de": "German", "en": "English", "es": "Spanish",
    "fr": "French", "id": "Indonesian", "it": "Italian", "ja": "Japanese", "ka-ge": "Georgian", "ko": "Korean",
    "nl": "Dutch", "pl": "Polish", "pl-x-podlaski": "Polish", "pt-BR": "Brazilian Portuguese",
    "pt-PT": "European Portuguese", "ro": "Romanian", "ru": "Russian", "sk": "Slovak", "tr-TR": "Turkish",
    "ua": "Ukrainian", "vi-VN": "Vietnamese", "zh-CN": "Simplified Chinese", "zh-TW": "Traditional Chinese",
}
# Kody jezykow spoza Plane, ktore asystent moze podac zamiast kodu Plane
_LANGUAGE_ALIASES = {"uk": "ua", "ka": "ka-ge", "pt": "pt-BR", "tr": "tr-TR", "vi": "vi-VN", "zh": "zh-CN",
                     "zh-hans": "zh-CN", "zh-hant": "zh-TW", "zh-hk": "zh-TW"}


def _note_language(language):
    """Kod jezyka Plane dla 'language' ('pl', 'PL', 'pt_BR', 'de-AT', 'uk'); nieznany -> angielski."""
    code = (language or "").strip().replace("_", "-")
    by_lower = {lang.lower(): lang for lang in LANGUAGE_NAMES}
    for candidate in (code.lower(), code.lower().split("-")[0]):
        if candidate in by_lower:
            return by_lower[candidate]
        if candidate in _LANGUAGE_ALIASES:
            return _LANGUAGE_ALIASES[candidate]
    return "en"


# Jezyk uzytkownika podany wywolanemu narzedziu ('language'); PlaneError nazywa go w poleceniu dla asystenta
_REPLY_LANGUAGE = contextvars.ContextVar("reply_language", default=None)
LANGUAGE_DOC = ("\n        language - the language the user writes in (e.g. 'en', 'de', 'pl'); errors then say which "
                "language to answer in.")


# Tryb HTTP (main) wlacza log kazdego wywolania narzedzia: nazwa, wynik, czas. Bez argumentow i tresci
# (tytuly, opisy, komentarze zadan) i bez tokenow - tylko typ bledu, nie jego komunikat.
_LOG_TOOL_CALLS = False


def _log_tool_call(name, outcome, seconds):
    if _LOG_TOOL_CALLS:
        log.info("narzedzie %s: %s (%.2f s)", name, outcome, seconds)


MAX_LINKS = 20


def _with_links(result):
    """Wynik narzedzia z zadaniami: ten sam JSON dla modelu, a do tego link do kazdego zadania w Plane (blok
    'resource_link': tytul "KLUCZ - tytul" i adres zadania). Klient MCP (np. Copilot) moze pokazac je jako zrodla
    zamiast fragmentu JSON-a. Wynik bez zadan - bez zmian."""
    if not isinstance(result, dict):
        return result
    rows = result.get("items") or result.get("results") or ([result] if result.get("url") else [])
    links = []
    for row in rows:
        if isinstance(row, dict) and str(row.get("url") or "").startswith("http") and row.get("key"):
            title = str(row["key"]) + (" — " + str(row["title"]) if row.get("title") else "")
            links.append(ResourceLink(uri=row["url"], name=str(row["key"]), title=title,
                                      description=str(row.get("project") or "") or None, mimeType="text/html"))
    if not links:
        return result
    return CallToolResult(content=[*_convert_to_content(result), *links[:MAX_LINKS]], structured_content=result)


def _with_language(fn):
    """Daje narzedziu parametr 'language' (o ile go nie ma) i ustawia go na czas wywolania, zeby kazdy PlaneError
    mowil asystentowi, w jakim jezyku odpowiedziec. Bez tego odmowy z prepare_* mialy tylko ogolna wskazowke,
    a male modele odpowiadaly wtedy po polsku."""
    signature = inspect.signature(fn)
    has_language = "language" in signature.parameters

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        language = kwargs.get("language") if has_language else kwargs.pop("language", None)
        token = _REPLY_LANGUAGE.set(language)
        started = time.monotonic()
        outcome = "ok"
        try:
            return _with_links(fn(*args, **kwargs))
        except Exception as e:
            outcome = "blad (" + type(e).__name__ + ")"
            raise
        finally:
            _REPLY_LANGUAGE.reset(token)
            _log_tool_call(fn.__name__, outcome, time.monotonic() - started)

    if not has_language:
        parameter = inspect.Parameter("language", inspect.Parameter.KEYWORD_ONLY, default=None,
                                      annotation=str | None)
        wrapper.__signature__ = signature.replace(parameters=[*signature.parameters.values(), parameter])
        wrapper.__annotations__ = {**fn.__annotations__, "language": str | None}
        wrapper.__doc__ = (fn.__doc__ or "").rstrip() + LANGUAGE_DOC
    return wrapper


def _tool_with_language(mcp, **options):
    """mcp.tool, a kazde narzedzie przyjmuje 'language' (patrz _with_language)."""
    return lambda fn: mcp.tool(**options)(_with_language(fn))


def _ssl_verify():
    cert = _env("PLANE_SSL_CERT_PATH")
    if cert:
        path = Path(cert)
        if not path.is_absolute():
            path = Path(__file__).parent / path
        return str(path)
    if _env("PLANE_SSL_VERIFY", "true").lower() in ("0", "false", "no"):
        import urllib3
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        log.warning("PLANE_SSL_VERIFY=false - certyfikat serwera Plane NIE jest weryfikowany.")
        return False
    return True


_session = requests.Session()
_session.headers["X-Api-Key"] = PLANE_API_TOKEN
_session.verify = _ssl_verify()


def _act_as_headers(email):
    return {"X-Api-Key": PLANE_WRITE_TOKEN, ACT_AS_HEADER: email}


def _get(path, params=None):
    """GET do API Plane; ponawia przy limicie zapytan (429) i tlumaczy bledy na czytelne komunikaty.
    Gdy wiadomo, kto pyta - bot tokenem dla MCP w imieniu tej osoby (Plane pokazuje wtedy tylko jej zadania)."""
    url = API_ROOT + path
    reader = _reader_email()
    headers = _act_as_headers(reader) if reader else None
    for attempt in range(4):
        try:
            response = _session.get(url, params=params, headers=headers, timeout=30)
        except requests.exceptions.SSLError:
            raise PlaneError(
                "Nie mozna zweryfikowac certyfikatu SSL serwera Plane. Ustaw PLANE_SSL_CERT_PATH "
                "na plik .pem z pelnym lancuchem certyfikatow (albo, tylko do testow, PLANE_SSL_VERIFY=false)."
            )
        except requests.exceptions.RequestException as e:
            raise PlaneError("Brak polaczenia z Plane (" + type(e).__name__ + ").")

        if response.status_code == 429 and attempt < 3:
            try:
                wait = float(response.headers.get("Retry-After", "2"))
            except ValueError:
                wait = 2.0
            time.sleep(min(max(wait, 1.0), 10.0))
            continue
        break

    if "html" in response.headers.get("content-type", ""):
        raise PlaneError(
            "Adres " + API_ROOT.split("/api/v1/")[0] + " odpowiedzial strona HTML (HTTP " + str(response.status_code)
            + ") zamiast API Plane. Sprawdz PLANE_API_URL / PLANE_BASE_URL (sam adres serwera, bez sciezki - "
            "przestrzen robocza idzie do PLANE_WORKSPACE_SLUG) oraz czy serwer jest osiagalny z tej sieci "
            "(VPN, reverse proxy)."
        )
    if response.status_code == 200:
        try:
            return response.json()
        except ValueError:
            raise PlaneError("Plane zwrocil odpowiedz, ktora nie jest JSON-em (" + path + ").")
    hints = {
        401: "token API Plane jest nieprawidlowy albo wygasl",
        403: "token API Plane nie ma dostepu do tego zasobu",
        404: "nie znaleziono zasobu w Plane",
        429: "przekroczono limit zapytan do API Plane - sprobuj za chwile",
    }
    if reader:
        hints[403] = "Plane nie pokazuje tego osobie " + reader
        hints[404] = "nie ma takiego zadania albo nie jest przypisane do osoby " + reader
    raise PlaneError("Plane: HTTP " + str(response.status_code) + " - " + hints.get(response.status_code, "blad serwera"))


def _get_all(path, params=None, cap=MAX_ITEMS_PER_PROJECT):
    """Pobiera wszystkie strony wyniku (Plane stronicuje kursorem, max 100 na strone)."""
    params = dict(params or {}, per_page=100)
    results = []
    while True:
        page = _get(path, params)
        if isinstance(page, list):
            return page
        results.extend(page.get("results", []))
        if not page.get("next_page_results") or not page.get("next_cursor") or len(results) >= cap:
            return results[:cap]
        params["cursor"] = page["next_cursor"]


_cache = {}
_cache_lock = threading.Lock()


def _cache_key(key):
    """Dane czytane w imieniu osoby trzymamy osobno dla kazdej osoby."""
    reader = _reader_email()
    return reader + "|" + key if reader else key


def _cached(key, ttl, loader):
    key = _cache_key(key)
    now = time.monotonic()
    with _cache_lock:
        hit = _cache.get(key)
        if hit and hit[0] > now:
            return hit[1]
    value = loader()
    with _cache_lock:
        _cache[key] = (now + ttl, value)
    return value


def _all_projects():
    return _cached("projects", STRUCTURE_TTL, lambda: _get_all("/projects/"))


GUEST_ROLE = 5


def _member_rows(project_id):
    """Surowa lista czlonkow. 'project-members-lite' podaje tez role, is_active i is_bot; starsze
    wersje Plane go nie maja - wtedy zwykle 'members/' (bez rol: nikt nie jest traktowany jak gosc)."""
    try:
        return _get_all("/projects/" + project_id + "/project-members-lite/")
    except PlaneError as e:
        if "HTTP 404" not in str(e):
            raise
        return _get_all("/projects/" + project_id + "/members/")


def _members(project_id):
    """Aktywni czlonkowie projektu (bez kont botow) jako lista {id, name, email, role}."""
    def load():
        members = []
        for raw in _member_rows(project_id):
            user = raw.get("member") if isinstance(raw.get("member"), dict) else raw
            if raw.get("is_active") is False or raw.get("is_bot") or user.get("is_bot"):
                continue
            full_name = " ".join(p for p in (user.get("first_name"), user.get("last_name")) if p)
            members.append({
                "id": user.get("id"),
                "name": user.get("display_name") or full_name or user.get("email") or "",
                "full_name": full_name,
                "email": (user.get("email") or raw.get("email") or "").strip().lower(),
                "role": raw.get("role"),
            })
        return members
    return _cached("members:" + project_id, STRUCTURE_TTL, load)


def _states(project_id):
    return _cached("states:" + project_id, STRUCTURE_TTL, lambda: _get_all("/projects/" + project_id + "/states/"))


def _items(project_id):
    def load():
        try:
            return _get_all("/projects/" + project_id + "/work-items/", {"expand": "assignees,state"})
        except PlaneError as e:
            if "HTTP 403" in str(e):
                return e  # brak dostepu tez zapamietujemy - inaczej kazde wyszukiwanie pytaloby Plane od nowa
            raise

    value = _cached("items:" + project_id, CACHE_TTL, load)
    if isinstance(value, PlaneError):
        raise value
    return value


def _group_members(project_id):
    """{id grupy: zbior id osob} dla grup, do ktorych mozna przypisac zadania projektu."""
    def load():
        try:
            rows = _get("/projects/" + project_id + "/groups/", {"assignable": 1, "members": 1})
        except PlaneError:
            return {}
        rows = rows.get("results", rows) if isinstance(rows, dict) else rows
        return {str(g["id"]): set(g["member_ids"]) for g in rows if "member_ids" in g}
    return _cached("groups:" + project_id, STRUCTURE_TTL, load)


def _is_assigned(item, user_id, project_id):
    """Czy osoba jest przypisana do zadania - wprost albo przez przypisana grupe."""
    for assignee in item.get("assignees") or []:
        if str(assignee.get("id") if isinstance(assignee, dict) else assignee) == user_id:
            return True
    group_ids = item.get("group_assignee_ids") or []
    if group_ids:
        groups = _group_members(project_id)
        return any(user_id in groups.get(str(group_id), ()) for group_id in group_ids)
    return False


def _visible_items(project):
    """Zadania projektu, ktore pytajacy moze zobaczyc (tryb entra, wedlug DEFAULT_ACL_TYPE).
    Zawsze tez tak jak w Plane: gosc bez "guest_view_all_features" widzi tylko zadania,
    ktore sam utworzyl."""
    items = _items(project["id"])
    if AUTH_MODE != "entra" or VISIBILITY == "everyone":
        return items
    me = _me_in(project["id"])
    if me is None:
        return []
    my_id = str(me["id"])
    if me.get("role") == GUEST_ROLE and not project.get("guest_view_all_features"):
        items = [item for item in items if str(item.get("created_by")) == my_id]
    if VISIBILITY == "precise":
        lead = project.get("project_lead")
        is_lead = str(lead.get("id") if isinstance(lead, dict) else lead) == my_id
        # zadania bez przypisanych osob widzi lider projektu, ktory projektem zarzadza
        items = [item for item in items
                 if _is_assigned(item, my_id, project["id"]) or (is_lead and _is_unassigned(item, project["id"]))]
    return items


def _is_unassigned(item, project_id):
    """Nie jest przypisany nikt z aktywnych czlonkow projektu - ani wprost, ani przez grupe."""
    active = {str(m["id"]) for m in _members(project_id)}
    assigned = {str(a.get("id") if isinstance(a, dict) else a) for a in item.get("assignees") or []}
    if item.get("group_assignee_ids"):
        groups = _group_members(project_id)
        for group_id in item["group_assignee_ids"]:
            assigned |= {str(u) for u in groups.get(str(group_id), ())}
    return not (assigned & active)


# --------------------------------------------------------------------------- #
# Kto pyta i co mu wolno zobaczyc
# --------------------------------------------------------------------------- #

def _current_emails():
    """Adresy zalogowanego uzytkownika (tylko w trybie entra) wg Graph, po 'oid' z tokena; inaczej pusty zbior.
    Nie ufamy adresom z samego tokena (preferred_username, upn, email moga sie zmieniac).
    W trybie testowym (MCP_DEV_ACT_AS) - ten jeden adres."""
    if DEV_ACT_AS:
        return frozenset({DEV_ACT_AS})
    token = get_access_token()
    oid = token.claims.get("oid") if token and token.claims else None
    if not oid:
        return frozenset()
    try:
        return resolve_user_emails(oid)
    except (requests.exceptions.RequestException, RuntimeError):
        log.warning("Nie udalo sie ustalic adresu uzytkownika w Graph - brak dostepu.")
        return frozenset()


def _current_user_id():
    """Niezmienny identyfikator zalogowanego uzytkownika (oid z tokena Entra) - do wiazania kodow potwierdzenia
    z osoba, ktora o nie poprosila; bez logowania pusty tekst."""
    if DEV_ACT_AS:
        return "dev:" + DEV_ACT_AS
    token = get_access_token()
    return str(token.claims.get("oid") or "") if token and token.claims else ""


def _reader_email():
    """E-mail osoby, w imieniu ktorej czytamy bot tokenem dla MCP, albo None (token tylko do odczytu).
    Osoba z kilkoma adresami (aliasy w Graph): nie wiadomo, pod ktorym jest w Plane - czytamy tokenem tylko do
    odczytu, a zadania filtruje serwer (DEFAULT_ACL_TYPE); zapis i tak idzie pod adresem z projektu (_me_in)."""
    if not ALLOW_WRITE:
        return None
    emails = _current_emails()
    return next(iter(emails)) if len(emails) == 1 else None


def _reach_hint():
    """Dlaczego zadania moze nie byc: osoba widzi tylko zadania przypisane do siebie (lider: tez nieprzypisane)."""
    person = _reader_email()
    if not person:
        return ""
    return (" Albo istnieje, ale nie jest przypisane do osoby, w ktorej imieniu dziala serwer (" + person
            + "): widac tylko wlasne zadania, a lider projektu takze nieprzypisane.")


def _me_in(project_id):
    """Zalogowana osoba jako czlonek projektu (tryb entra) albo None."""
    emails = _current_emails()
    return next((m for m in _members(project_id) if m["email"] in emails), None) if emails else None


def _visible_projects():
    projects = _all_projects()
    if _reader_email():
        # Lista czytana w imieniu osoby: Plane pokazuje jej tez projekty publiczne, w ktorych nie jest czlonkiem
        # (is_member=False), ale ich zadan juz nie (HTTP 403) - takich projektow nie podsuwamy asystentowi.
        projects = [p for p in projects if p.get("is_member") is not False]
    if AUTH_MODE != "entra" or VISIBILITY == "everyone":
        return projects

    emails = _current_emails()
    if not emails:
        return []
    visible = []
    for project in projects:
        try:
            if any(m["email"] in emails for m in _members(project["id"])):
                visible.append(project)
        except PlaneError:
            continue  # token API nie widzi czlonkow projektu -> nie pokazujemy go
    return visible


def _resolve_project(ref):
    """Znajduje projekt po identyfikatorze (np. 'OSM'), nazwie albo UUID - wsrod projektow widocznych dla pytajacego."""
    projects = _visible_projects()
    needle = (ref or "").strip().casefold()
    for field in ("id", "identifier", "name"):
        for project in projects:
            if str(project.get(field) or "").casefold() == needle:
                return project
    partial = [p for p in projects if needle and needle in str(p.get("name") or "").casefold()]
    if len(partial) == 1:
        return partial[0]
    available = ", ".join(sorted(_label(p) for p in projects)) or "(brak dostepnych projektow)"
    outside = _project_without_membership(needle)
    if outside:
        raise PlaneError("Projekt " + _label(outside) + " istnieje, ale nie jesteś jego członkiem, więc nie widzisz "
                         "jego zadań. Poproś lidera projektu o dodanie. Twoje projekty: " + available)
    raise PlaneError("Nie znaleziono projektu '" + str(ref) + "'. Dostepne projekty: " + available)


def _project_without_membership(needle):
    """Projekt o dokladnie tym identyfikatorze, nazwie albo UUID, ktory osoba widzi na liscie Plane, ale nie jest jego
    czlonkiem (is_member=False), albo None. Tylko gdy liste czytamy w imieniu osoby - Plane i tak pokazuje jej te
    projekty; tokenem widzacym wszystko nie zdradzamy nazw projektow, ktorych osoba nie widzi."""
    if not needle or not _reader_email():
        return None
    for field in ("id", "identifier", "name"):
        for project in _all_projects():
            if project.get("is_member") is False and str(project.get(field) or "").casefold() == needle:
                return project
    return None


def _label(project):
    return str(project.get("identifier") or "?") + " (" + str(project.get("name") or "") + ")"


# --------------------------------------------------------------------------- #
# Zamiana surowych danych Plane na zwiezla postac dla modelu
# --------------------------------------------------------------------------- #

def _state_name(project_id, state):
    if isinstance(state, dict):
        return state.get("name")
    if isinstance(state, str):
        try:
            return next((s.get("name") for s in _states(project_id) if s.get("id") == state), state)
        except PlaneError:
            return state
    return None


def _assignee_names(project_id, assignees):
    names = []
    for assignee in assignees or []:
        if isinstance(assignee, dict):
            # imie i nazwisko, jak pokazuje je Plane; bez nich nazwa wyswietlana albo e-mail
            full = " ".join(p for p in (assignee.get("first_name"), assignee.get("last_name")) if p)
            names.append(full or assignee.get("display_name") or assignee.get("email") or "")
        elif isinstance(assignee, str):
            try:
                names.append(next((m.get("full_name") or m["name"] for m in _members(project_id)
                                   if m["id"] == assignee), assignee))
            except PlaneError:
                names.append(assignee)
    return [n for n in names if n]


def _key(project, item):
    return str(project.get("identifier") or "?") + "-" + str(item.get("sequence_id") or "?")


def _description(item):
    stripped = item.get("description_stripped")
    return stripped if isinstance(stripped, str) and stripped.strip() else html_to_text(item.get("description_html"))


def _pl(labels):
    """Polska nazwa (pytania i komunikaty serwera sa po polsku); gdy jej brak - pierwsza dostepna."""
    return labels.get("pl") or next(iter(labels.values()), "")


def _state_group(project_id, state):
    if isinstance(state, dict):
        return state.get("group")
    try:
        return next((s.get("group") for s in _states(project_id) if s.get("id") == state), None)
    except PlaneError:
        return None


def _summary(project, item, labels=True):
    """Zwiezly opis zadania. labels=False - bez nazw w kazdym jezyku (listy podaja je raz, w '_legend')."""
    project_id = project["id"]
    state = _state_name(project_id, item.get("state"))
    priority = item.get("priority") or "none"
    row = {
        "key": _key(project, item),
        "title": item.get("name") or "",
        "project": project.get("name") or "",
        "state": state,
        "state_labels": state_labels(state, _state_group(project_id, item.get("state"))),
        "priority": priority,
        "priority_labels": priority_labels(priority),
        "assignees": _assignee_names(project_id, item.get("assignees")),
        "updated_at": item.get("updated_at"),
        "target_date": item.get("target_date"),
        "url": PLANE_BASE_URL + "/" + PLANE_WORKSPACE_SLUG + "/projects/" + project_id + "/issues/" + item["id"],
    }
    if not labels:
        row.pop("state_labels")
        row.pop("priority_labels")
    return row


def _legend(rows):
    """Nazwy statusow i priorytetow z listy we wszystkich jezykach interfejsu Plane - raz na odpowiedz,
    a nie przy kazdym zadaniu (25 jezykow przy kazdym z 50 zadan to za duzo tekstu)."""
    return {
        "states": {r["state"]: state_labels(r["state"]) for r in rows if r.get("state")},
        "priorities": {r["priority"]: priority_labels(r["priority"]) for r in rows if r.get("priority")},
    }


_KEY_RE = re.compile(r"^\s*([A-Za-z][A-Za-z0-9_]*)-(\d+)\s*$")
_UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")


def _find_item(key):
    """Zwraca (projekt, zadanie) dla klucza 'OSM-123' albo UUID zadania."""
    key = (key or "").strip()
    match = _KEY_RE.match(key)
    if match:
        project = _resolve_project(match.group(1))
        for item in _visible_items(project):
            if str(item.get("sequence_id")) == match.group(2):
                return project, item
        raise PlaneError("Nie znaleziono zadania " + key.upper() + " w projekcie " + _label(project) + "."
                         + _reach_hint())
    if _UUID_RE.match(key):
        for project in _visible_projects():
            try:
                for item in _visible_items(project):
                    if item.get("id") == key.lower():
                        return project, item
            except PlaneError:
                continue
        raise PlaneError("Nie znaleziono zadania o identyfikatorze " + key + "." + _reach_hint())
    raise PlaneError("Podaj klucz zadania w postaci PROJEKT-NUMER (np. OSM-123) albo UUID zadania.")


def _clamp(value, low, high):
    return max(low, min(int(value), high))


# --------------------------------------------------------------------------- #
# Zmiana statusu zadania - zawsze dwuetapowo, z potwierdzeniem uzytkownika
# --------------------------------------------------------------------------- #

def _find_item_by_key_or_title(ref):
    """Jak _find_item, ale przyjmuje tez dokladny tytul zadania (jesli jest jednoznaczny)."""
    try:
        return _find_item(ref)
    except PlaneError as e:
        if "Podaj klucz zadania" not in str(e):
            raise
    needle = (ref or "").strip().casefold()
    matches = []
    for project in _visible_projects():
        try:
            matches += [(project, i) for i in _visible_items(project) if (i.get("name") or "").strip().casefold() == needle]
        except PlaneError:
            continue
    if len(matches) == 1:
        return matches[0]
    if matches:
        keys = ", ".join(_key(p, i) for p, i in matches)
        raise PlaneError("Kilka zadan ma tytul '" + ref + "': " + keys + ". Podaj klucz zadania.")
    raise PlaneError("Nie znaleziono zadania '" + ref + "'. Podaj klucz (np. OSM-123) - mozna go znalezc przez search_work_items.")


# Slowa, ktorymi ludzie nazywaja statusy -> grupa stanu w Plane (nazwy stanow sa rozne w projektach).
_STATE_GROUP_SYNONYMS = {
    "completed": {"done", "completed", "complete", "finished", "zrobione", "zrobiony", "zrobiona", "gotowe",
                  "gotowy", "gotowa", "ukonczone", "ukończone", "zakonczone", "zakończone", "wykonane", "zamkniete",
                  "zamknięte"},
    "started": {"in progress", "started", "w toku", "w trakcie", "w realizacji", "rozpoczete", "rozpoczęte",
                "realizowane", "w pracy"},
    "unstarted": {"todo", "to do", "do zrobienia", "nierozpoczete", "nierozpoczęte", "nowe", "otwarte"},
    "backlog": {"backlog", "zalegle", "zaległe", "odlozone", "odłożone", "na pozniej", "na później"},
    "cancelled": {"cancelled", "canceled", "anulowane", "anulowany", "anulowana", "odrzucone", "porzucone"},
}


def _fold(text):
    """Tekst do porownan: male litery, bez polskich znakow i separatorow
    ('Zwierciadłowski' == 'zwierciadlowski', 'jan.kowalski' == 'Jan Kowalski')."""
    text = str(text or "").replace("ł", "l").replace("Ł", "L")
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).casefold()
    return " ".join(re.sub(r"[._\-@,;:/\"'„”“()]+", " ", text).split())


def _fold_chars(text):
    """Jak _fold, ale znak za znak (ta sama dlugosc tekstu) - do wyszukiwania fragmentow w opisie."""
    return "".join(_fold(c) or " " if not c.isspace() else c for c in str(text or ""))


def _words_in(wanted, *texts):
    """Kazde slowo z 'wanted' wystepuje w ktoryms z tekstow (bez wielkosci liter i polskich znakow)."""
    words = _fold(wanted).split()
    haystack = " ".join(_fold(t) for t in texts if t)
    return bool(words) and all(word in haystack for word in words)


def _matching_states(project, wanted):
    """Nazwy stanow projektu pasujace do filtra: nazwa z Plane, nazwa z interfejsu w dowolnym jezyku
    ('W trakcie', 'Do zrobienia'), slowo potoczne ('zrobione') albo fragment nazwy."""
    states = _states(project["id"])
    needle = _fold(wanted)
    groups = {g for g, words in _STATE_GROUP_SYNONYMS.items() if needle in {_fold(w) for w in words}}
    found = set()
    for state in states:
        name = state.get("name") or ""
        names = {_fold(n) for n in plane_labels.all_state_names(name)}
        if needle in names or state.get("group") in groups or any(needle in n for n in names):
            found.add(name)
    if not found:
        available = ", ".join('"' + plane_labels.bilingual(s.get("name"), state_labels(s.get("name"))) + '"'
                              for s in states)
        hint = ""
        try:
            hint = " '" + str(wanted) + "' to priorytet (" + _priority_key(wanted) + ") - podaj go w polu 'priority'."
        except PlaneError:
            pass
        raise PlaneError("Nie ma statusu '" + str(wanted) + "' w projekcie " + _label(project)
                         + ". Dostepne: " + available + "." + hint)
    return found


_PRIORITY_WORDS = {
    "urgent": {"pilne", "pilna", "pilny", "krytyczny", "krytyczne", "najwyzszy"},
    "high": {"wysoka", "wysokie", "wazne", "wazny"},
    "medium": {"srednia", "sredni", "srednie", "normalny", "normalna", "normal"},
    "low": {"niska", "niskie", "malo wazne"},
    "none": {"brak", "bez priorytetu", "zaden", "no priority"},
}


def _priority_key(wanted):
    """'high' dla 'High', 'wysoki', 'Wysoki', 'wysoka'... - priorytet tak, jak go nazywa Plane w dowolnym jezyku."""
    needle = _fold(wanted)
    for key in plane_labels.PRIORITY_KEYS:
        names = {_fold(n) for n in plane_labels.all_priority_names(key)} | _PRIORITY_WORDS.get(key, set())
        if needle in names:
            return key
    available = ", ".join(plane_labels.bilingual(k, priority_labels(k)) for k in plane_labels.PRIORITY_KEYS)
    raise PlaneError("Nieznany priorytet '" + str(wanted) + "'. Dostepne: " + available)


# "Ja" i "nikt" we wszystkich jezykach interfejsu Plane (packages/i18n/src/locales), zeby filtr osob
# i przypisywanie rozumialy uzytkownika piszacego w swoim jezyku. Porownujemy po _fold (bez wielkosci
# liter i znakow diakrytycznych), wiec "mně", "mne" i "MNE" to to samo.
SELF_WORDS = {
    "be": ("я", "мяне", "мне", "мной", "сабе"),
    "bg": ("аз", "мен", "мене", "мой", "себе си"),
    "cs": ("já", "mě", "mně", "mi", "mnou", "sebe", "moje"),
    "de": ("ich", "mich", "mir", "mein", "meine", "selbst"),
    "en": ("me", "i", "myself", "mine", "my", "self", "assigned to me"),
    "es": ("yo", "mí", "me", "mis", "mío", "a mí", "asignado a mí"),
    "fr": ("moi", "je", "me", "moi-même", "mes", "assigné à moi"),
    "id": ("saya", "aku", "diri saya", "milik saya"),
    "it": ("io", "me", "mi", "miei", "me stesso", "assegnato a me"),
    "ja": ("私", "わたし", "自分", "僕", "俺", "自分自身", "私に割り当て"),
    "ka-ge": ("მე", "ჩემი", "თავად"),
    "ko": ("나", "저", "내", "제", "본인", "나에게 할당"),
    "nl": ("ik", "mij", "me", "mezelf", "mijn", "aan mij"),
    "pl": ("ja", "mnie", "mi", "mną", "moje", "mój", "do mnie", "przypisane do mnie"),
    "pl-x-podlaski": ("ja", "mnie", "mene", "mni", "moje"),
    "pt-BR": ("eu", "mim", "me", "meus", "minhas", "atribuído a mim"),
    "pt-PT": ("eu", "mim", "me", "meus", "minhas", "atribuído a mim"),
    "ro": ("eu", "mine", "mie", "mă", "ale mele", "atribuit mie"),
    "ru": ("я", "меня", "мне", "мной", "мои", "себя", "назначено мне"),
    "sk": ("ja", "mňa", "mne", "mi", "mnou", "seba", "moje"),
    "tr-TR": ("ben", "bana", "beni", "bende", "benim", "kendim", "bana atanan"),
    "ua": ("я", "мене", "мені", "мною", "мої", "себе", "призначено мені"),
    "vi-VN": ("tôi", "mình", "của tôi", "giao cho tôi"),
    "zh-CN": ("我", "我自己", "自己", "分配给我"),
    "zh-TW": ("我", "我自己", "自己", "指派給我"),
}
NOBODY_WORDS = {
    "be": ("ніхто", "няма", "не прызначана"),
    "bg": ("никой", "няма", "неназначено"),
    "cs": ("nikdo", "žádný", "nepřiřazeno"),
    "de": ("niemand", "keiner", "keine", "nicht zugewiesen"),
    "en": ("none", "nobody", "no one", "noone", "unassigned"),
    "es": ("nadie", "ninguno", "sin asignar"),
    "fr": ("personne", "aucun", "non assigné"),
    "id": ("tidak ada", "tidak ada siapa pun", "belum ditugaskan"),
    "it": ("nessuno", "non assegnato"),
    "ja": ("なし", "誰も", "未割り当て"),
    "ka-ge": ("არავინ", "არცერთი"),
    "ko": ("없음", "아무도", "미할당"),
    "nl": ("niemand", "geen", "niet toegewezen"),
    "pl": ("brak", "nikt", "nieprzypisane", "nieprzypisany", "nieprzypisana", "bez przypisania", "bez osoby"),
    "pl-x-podlaski": ("brak", "nikt", "nichto"),
    "pt-BR": ("ninguém", "nenhum", "não atribuído", "sem responsável"),
    "pt-PT": ("ninguém", "nenhum", "não atribuído", "sem responsável"),
    "ro": ("nimeni", "niciunul", "neatribuit"),
    "ru": ("никто", "нет", "не назначено"),
    "sk": ("nikto", "žiadny", "nepriradené"),
    "tr-TR": ("kimse", "hiç kimse", "yok", "atanmamış"),
    "ua": ("ніхто", "немає", "не призначено"),
    "vi-VN": ("không ai", "không có", "chưa giao"),
    "zh-CN": ("无", "没有人", "未分配"),
    "zh-TW": ("無", "沒有人", "未指派", "未分配"),
}


def _folded_words(table):
    return frozenset(_fold(word) for words in table.values() for word in words)


_SELF = _folded_words(SELF_WORDS)
_UNASSIGNED_WORDS = _folded_words(NOBODY_WORDS)


def _is_self(ref, project_id=None):
    """Czy 'ref' to "ja" w ktoryms jezyku Plane. Gdy w projekcie jest osoba o takim imieniu lub nazwie
    (np. "Ben", "Minh"), chodzi o nia, nie o pytajacego."""
    folded = _fold(ref)
    if folded not in _SELF:
        return False
    if project_id is not None:
        for member in _members(project_id):
            full = _fold(member.get("full_name")).split()
            if folded in {_fold(member.get("name")), _fold(member.get("full_name")), full[0] if full else ""}:
                return False
    return True


# Uwaga, gdy ktos pyta o zadania innej osoby, a widzi tylko swoje: (wszyscy, dopisek dla lidera projektu)
# we wszystkich jezykach interfejsu Plane. Bez niej asystent mowi "Anna nie ma zadan", choc po prostu ich nie widac.
OTHERS_NOTE = {
    "be": ("Я не маю доступу да задач, не прызначаных вам.",
           "Як кіраўнік праекта вы бачыце задачы, прызначаныя вам, і непрызначаныя."),
    "bg": ("Нямам достъп до задачи, които не са възложени на вас.",
           "Като ръководител на проекта виждате задачите, възложени на вас, и невъзложените."),
    "cs": ("Nemám přístup k úkolům, které vám nejsou přiřazeny.",
           "Jako vedoucí projektu vidíte úkoly přiřazené vám a nepřiřazené úkoly."),
    "de": ("Ich habe keinen Zugriff auf Arbeitselemente, die Ihnen nicht zugewiesen sind.",
           "Als Projektleiter sehen Sie die Ihnen zugewiesenen und die nicht zugewiesenen Arbeitselemente."),
    "en": ("I don't have access to work items not assigned to you.",
           "As the project lead you see work items assigned to you and unassigned work items."),
    "es": ("No tengo acceso a los elementos de trabajo que no están asignados a ti.",
           "Como líder del proyecto ves los elementos asignados a ti y los no asignados."),
    "fr": ("Je n'ai pas accès aux éléments de travail qui ne vous sont pas assignés.",
           ("En tant que responsable du projet, vous voyez les éléments qui vous sont assignés et ceux qui ne sont "
            "assignés à personne.")),
    "id": ("Saya tidak memiliki akses ke item kerja yang tidak ditugaskan kepada Anda.",
           "Sebagai pemimpin proyek, Anda melihat item kerja yang ditugaskan kepada Anda dan yang belum ditugaskan."),
    "it": ("Non ho accesso agli elementi di lavoro non assegnati a te.",
           "Come responsabile del progetto vedi gli elementi assegnati a te e quelli non assegnati."),
    "ja": ("あなたに割り当てられていない作業項目にはアクセスできません。",
           "プロジェクトリーダーとして、あなたに割り当てられた作業項目と未割り当ての作業項目を表示できます。"),
    "ka-ge": ("არ მაქვს წვდომა სამუშაო ელემენტებზე, რომლებიც თქვენ არ გაქვთ მინიჭებული.",
              "როგორც პროექტის ხელმძღვანელი, ხედავთ თქვენთვის მინიჭებულ და მიუნიჭებელ სამუშაო ელემენტებს."),
    "ko": ("귀하에게 할당되지 않은 작업 항목에는 접근할 수 없습니다.",
           "프로젝트 리더로서 귀하에게 할당된 작업 항목과 할당되지 않은 작업 항목을 볼 수 있습니다."),
    "nl": ("Ik heb geen toegang tot werkitems die niet aan jou zijn toegewezen.",
           "Als projectleider zie je de werkitems die aan jou zijn toegewezen en de niet-toegewezen werkitems."),
    "pl": ("Nie mam dostępu do zadań nieprzypisanych do ciebie.",
           "Jako lider projektu widzisz zadania przypisane do ciebie oraz nieprzypisane."),
    "pl-x-podlaski": ("Nie mam dostępu do zadań nieprzypisanych do ciebie.",
                      "Jako lider projektu widzisz zadania przypisane do ciebie oraz nieprzypisane."),
    "pt-BR": ("Não tenho acesso a itens de trabalho que não estão atribuídos a você.",
              "Como líder do projeto, você vê os itens atribuídos a você e os não atribuídos."),
    "pt-PT": ("Não tenho acesso a itens de trabalho que não lhe estão atribuídos.",
              "Como líder do projeto, vê os itens que lhe estão atribuídos e os não atribuídos."),
    "ro": ("Nu am acces la elementele de lucru care nu vă sunt atribuite.",
           "Ca lider al proiectului, vedeți elementele atribuite dumneavoastră și pe cele neatribuite."),
    "ru": ("У меня нет доступа к задачам, не назначенным вам.",
           "Как руководитель проекта вы видите задачи, назначенные вам, и неназначенные."),
    "sk": ("Nemám prístup k úlohám, ktoré vám nie sú priradené.",
           "Ako vedúci projektu vidíte úlohy priradené vám a nepriradené úlohy."),
    "tr-TR": ("Size atanmamış iş öğelerine erişimim yok.",
              "Proje lideri olarak size atanan ve atanmamış iş öğelerini görürsünüz."),
    "ua": ("У мене немає доступу до задач, не призначених вам.",
           "Як керівник проєкту ви бачите задачі, призначені вам, і непризначені."),
    "vi-VN": ("Tôi không có quyền truy cập vào các mục công việc không được giao cho bạn.",
              "Là trưởng dự án, bạn thấy các mục công việc được giao cho bạn và các mục chưa được giao."),
    "zh-CN": ("我无法访问未分配给您的工作项。", "作为项目负责人，您可以看到分配给您的工作项和未分配的工作项。"),
    "zh-TW": ("我無法存取未指派給您的工作項目。", "身為專案負責人，您可以看到指派給您的工作項目和未指派的工作項目。"),
}


def _sees_only_own_items():
    """Czy pytajacy widzi tylko swoje zadania (lider: takze nieprzypisane), a nie wszystkie w projekcie."""
    if not _current_emails():
        return False
    return bool(_reader_email()) or (AUTH_MODE == "entra" and VISIBILITY == "precise")


def _others_note(project, assignee, language):
    """Uwaga dla pytajacego o zadania innej osoby, gdy widzi tylko swoje; inaczej None."""
    if not _sees_only_own_items():
        return None
    emails = _current_emails()
    wanted = assignee.strip().casefold()
    others = [m for m in _members(project["id"]) if m["email"] not in emails
              and (m["email"] == wanted if "@" in wanted
                   else _words_in(assignee, m.get("name"), m.get("full_name"), m.get("email")))]
    if not others:
        return None
    everyone, lead_extra = OTHERS_NOTE[_note_language(language)]
    return everyone + " " + lead_extra if _is_lead(project, _me_in(project["id"])) else everyone


def _assignee_texts(project_id, item):
    """Wszystko, po czym mozna rozpoznac osoby przypisane do zadania: nazwa wyswietlana, imie i nazwisko, e-mail."""
    try:
        members = {str(m["id"]): m for m in _members(project_id)}
    except PlaneError:
        members = {}
    texts = []
    for assignee in item.get("assignees") or []:
        if isinstance(assignee, dict):
            texts += [assignee.get("display_name"), assignee.get("first_name"), assignee.get("last_name"),
                      assignee.get("email")]
            assignee = assignee.get("id")
        member = members.get(str(assignee))
        if member:
            texts += [member.get("name"), member.get("full_name"), member.get("email")]
    return [t for t in texts if t]


def _resolve_state(project, wanted):
    """Znajduje stan projektu po nazwie ('Done') albo potocznym slowie ('zrobione', 'w toku')."""
    states = _states(project["id"])
    needle = re.sub(r"[\"'„”“]", "", wanted or "").strip().casefold()
    available = ", ".join('"' + str(s.get("name")) + '"' for s in states)
    if not needle:
        raise PlaneError("Podaj docelowy status. Dostepne w projekcie " + _label(project) + ": " + available)
    exact = [s for s in states if str(s.get("name") or "").strip().casefold() == needle]
    if len(exact) == 1:
        return exact[0]
    # nazwa tak, jak pokazuje ja interfejs Plane w dowolnym jezyku ("Gotowe", "In corso", "Fertig"),
    # z polskimi znakami albo bez
    shown = [s for s in states if _fold(needle) in {_fold(v) for v in plane_labels.all_state_names(s.get("name"))}]
    if len(shown) == 1:
        return shown[0]
    group = next((g for g, words in _STATE_GROUP_SYNONYMS.items() if _fold(needle) in {_fold(w) for w in words}),
                 None)
    if group:
        in_group = [s for s in states if s.get("group") == group]
        if len(in_group) == 1:
            return in_group[0]
        if len(in_group) > 1:
            names = ", ".join('"' + str(s.get("name")) + '"' for s in in_group)
            raise PlaneError("Status '" + wanted + "' pasuje do kilku stanow: " + names + ". Doprecyzuj, ktory.")
    partial = [s for s in states if needle in str(s.get("name") or "").casefold()]
    if len(partial) == 1:
        return partial[0]
    raise PlaneError("Nie rozpoznano statusu '" + wanted + "'. Dostepne w projekcie " + _label(project) + ": " + available)


CONFIRM_TTL = 600  # ile sekund wazny jest kod potwierdzenia


def _confirm_secret():
    secret = _env("MCP_CONFIRM_SECRET")
    if secret:
        return secret.encode()
    # Losowy klucz na czas zycia procesu. Przy kilku instancjach za load balancerem ustaw MCP_CONFIRM_SECRET.
    return os.urandom(32)


_CONFIRM_SECRET = _confirm_secret()


_used_codes = {}   # numer kodu -> do kiedy pamietac; kod potwierdzenia dziala tylko raz
_used_codes_lock = threading.Lock()


def _sign(payload):
    payload = dict(payload, n=os.urandom(8).hex())   # kazdy kod ma swoj numer: drugi raz go nie przyjmiemy
    body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
    mac = hmac.new(_CONFIRM_SECRET, body.encode(), hashlib.sha256).hexdigest()[:32]
    return body + "." + mac


def _unsign(token):
    try:
        body, mac = (token or "").strip().rsplit(".", 1)
        expected = hmac.new(_CONFIRM_SECRET, body.encode(), hashlib.sha256).hexdigest()[:32]
        if not hmac.compare_digest(mac, expected):
            raise ValueError
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    except (ValueError, TypeError):
        raise PlaneError("Nieprawidlowy kod potwierdzenia. Najpierw wywolaj odpowiednie narzedzie prepare_...")
    if payload.get("x", 0) < time.time():
        raise PlaneError("Kod potwierdzenia wygasl (wazny " + str(CONFIRM_TTL // 60) + " min). "
                         "Wywolaj narzedzie prepare_... ponownie i jeszcze raz zapytaj uzytkownika.")
    if payload.get("u", "") != _current_user_id():
        raise PlaneError("Kod potwierdzenia zostal wydany innemu uzytkownikowi.")
    return payload


_USED_MESSAGE = ("Ten kod potwierdzenia zostal juz uzyty. Aby zmienic cos jeszcze, wywolaj narzedzie prepare_... "
                 "ponownie i zapytaj uzytkownika.")


def _check_unused(payload):
    """Juz uzyty kod odrzucamy od razu, zanim cokolwiek innego sprawdzimy - takze gdy zmiana jest juz w Plane."""
    with _used_codes_lock:
        if (payload.get("n") or "") in _used_codes:
            raise PlaneError(_USED_MESSAGE)


def _use_code(payload):
    """Kod potwierdzenia dziala tylko raz (inaczej ten sam komentarz moznaby dodac kilka razy). Zwraca funkcje,
    ktora oddaje kod, gdy zapis sie nie udal - wtedy uzytkownik moze potwierdzic ponownie."""
    now = time.time()
    number = payload.get("n") or ""
    with _used_codes_lock:
        for old in [n for n, until in _used_codes.items() if until < now]:
            del _used_codes[old]
        if number in _used_codes:
            raise PlaneError(_USED_MESSAGE)
        _used_codes[number] = payload.get("x", now) + 60

    def give_back():
        with _used_codes_lock:
            _used_codes.pop(number, None)
    return give_back


def _is_lead(project, me):
    lead = project.get("project_lead")
    return me is not None and str(lead.get("id") if isinstance(lead, dict) else lead) == str(me["id"])


def _check_can_edit(project, lead_only=None):
    """Gdy wiadomo, kto pyta (Entra albo tryb testowy): gosc projektu nie moze zmieniac zadan (tak jak w Plane),
    a to, co bot token dla MCP pozwala tylko liderowi projektu ('lead_only' - co to jest), sprawdzamy juz przed
    pytaniem uzytkownika. Plane i tak sprawdza to samo przy zapisie."""
    if not _current_emails():
        return
    me = _me_in(project["id"])
    if me is None or me.get("role") == GUEST_ROLE:
        raise PlaneError("Nie masz uprawnien do zmiany zadan w projekcie " + _label(project) + ".")
    if lead_only and not _is_lead(project, me):
        lead = project.get("project_lead")
        lead_id = str(lead.get("id") if isinstance(lead, dict) else lead or "")
        lead_name = next((m.get("full_name") or m.get("name") for m in _members(project["id"])
                          if str(m["id"]) == lead_id), None)
        raise PlaneError("Tylko lider projektu " + _label(project) + (" (" + lead_name + ")" if lead_name else "")
                         + " moze " + lead_only + ". Ty mozesz zmieniac status, priorytet, opis i daty swoich zadan"
                         " oraz je komentowac - popros lidera o te zmiane.")


def _writer_headers(path):
    """Naglowki zapisu: bot token dla MCP w imieniu osoby - pod adresem, ktory ma w tym projekcie."""
    if not ALLOW_WRITE:
        raise PlaneError("Ten serwer MCP tylko czyta (brak PLANE_WRITE_TOKEN albo logowania).")
    match = re.match(r"^/projects/([^/]+)/", path)
    me = _me_in(match.group(1)) if match else None
    if me is None:
        raise PlaneError("Nie wiadomo, kim jestes w tym projekcie Plane - zmiany wymagaja zalogowania.")
    return _act_as_headers(me["email"])


def _write(method, path, body=None):
    """Zapis do API Plane (bez ponawiania - ma sie wykonac co najwyzej raz) w imieniu zalogowanej osoby."""
    headers = _writer_headers(path)
    try:
        response = _session.request(method, API_ROOT + path, json=body, headers=headers, timeout=30)
    except requests.exceptions.RequestException as e:
        raise PlaneError("Brak polaczenia z Plane (" + type(e).__name__ + ") - nic NIE zostalo zapisane.")
    if response.status_code == 204:
        return None
    if response.status_code in (200, 201):
        return response.json()
    hints = {
        401: "bot token dla MCP jest nieprawidlowy albo wygasl",
        403: "Plane nie pozwala tej osobie na te zmiane",
        404: "nie ma takiego zadania albo nie jest przypisane do tej osoby",
    }
    detail = ""
    try:
        data = response.json()
        detail = str(data.get("detail") or data.get("error") or "")[:300] if isinstance(data, dict) else ""
    except ValueError:
        pass
    raise PlaneError("Plane: HTTP " + str(response.status_code) + " - "
                     + hints.get(response.status_code, response.text[:200])
                     + (" (" + detail + ")" if detail else "") + ". Nic NIE zostalo zapisane.")


def _patch(path, body):
    return _write("PATCH", path, body)


def _post(path, body):
    return _write("POST", path, body)


def _delete(path):
    return _write("DELETE", path)


NO_LONGER_VISIBLE = ("Po tej zmianie zadanie nie jest już przypisane do Ciebie, więc nie zobaczysz go na swojej "
                     "liście zadań.")


def _read_after_write(path, params=None):
    """Zadanie odczytane po udanym zapisie albo None, gdy osoba juz go nie widzi (Plane: 403/404 - np. zdjela
    siebie z przypisanych). Inne bledy - dalej."""
    try:
        return _get(path, params)
    except PlaneError as e:
        if "HTTP 403" in str(e) or "HTTP 404" in str(e):
            return None
        raise


MAX_DESCRIPTION_INPUT = 20000
_CLEAR_WORDS = {"", "none", "brak", "nic", "usun", "clear", "nessuna", "keine", "aucun"}


def _text_to_html(text):
    """Zwykly tekst -> HTML opisu/komentarza Plane (kazda linia jako akapit, znaki specjalne zabezpieczone)."""
    lines = (text or "").replace("\r\n", "\n").split("\n")
    return "".join("<p>" + html.escape(line) + "</p>" for line in lines) or "<p></p>"


def _parse_date(value, field):
    """'2026-12-31', '31.12.2026' albo '31/12/2026'; 'brak' / 'none' / '' czysci date (None)."""
    text = (value or "").strip()
    if _fold(text) in _CLEAR_WORDS:
        return None
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    raise PlaneError("Nie rozpoznano daty '" + text + "' (" + field + "). Podaj np. 2026-12-31 albo 31.12.2026; "
                     "'brak' usuwa date.")


def _person_id(project, ref):
    """Czlonek projektu po imieniu, nazwisku, nazwie wyswietlanej albo e-mailu (bez polskich znakow tez);
    'me' / 'ja' / 'mnie' / 'ich' / 'я'... (w kazdym jezyku Plane) - zalogowana osoba (tryb entra)."""
    members = _members(project["id"])
    if _is_self(ref, project["id"]):
        me = _me_in(project["id"])
        if me is None:
            raise PlaneError("Nie wiem, kim jestes w Plane - podaj imie i nazwisko albo e-mail osoby.")
        return str(me["id"])
    wanted = _fold(ref)
    # najpierw dokladnie: e-mail, nazwa wyswietlana albo imie i nazwisko; dopiero potem po slowach ('kowalski')
    matches = [m for m in members if (ref or "").strip().casefold() == m.get("email")
               or wanted in (_fold(m.get("name")), _fold(m.get("full_name")))]
    if not matches:
        matches = [m for m in members if _words_in(ref, m.get("name"), m.get("full_name"), m.get("email"))]
    if len(matches) == 1:
        return str(matches[0]["id"])
    names = ", ".join(sorted((m.get("full_name") or m.get("name") or m.get("email")) for m in (matches or members)))
    raise PlaneError(("Kilka osob pasuje do '" if matches else "Nie ma w projekcie osoby '") + str(ref) + "'. "
                     + ("Ktora z nich: " if matches else "Czlonkowie projektu: ") + names)


def _person_name(project_id, person_id):
    member = next((m for m in _members(project_id) if str(m["id"]) == str(person_id)), None)
    return (member.get("full_name") or member.get("name")) if member else str(person_id)


def _assignee_ids(item):
    return [str(a.get("id") if isinstance(a, dict) else a) for a in item.get("assignees") or []]


def _people_text(project_id, ids):
    return ", ".join(_person_name(project_id, i) for i in ids) or "(nikt)"


def _drop_items_cache(project_id):
    with _cache_lock:
        _cache.pop(_cache_key("items:" + project_id), None)


def _people_refs(value):
    """Osoby z tekstu 'Anna Nowak, bartek@x.pl; me' (albo listy). 'nikt'/'none' = nikt ([]); puste = bez zmian."""
    if value is None:
        return None
    refs = value if isinstance(value, list) else re.split(r"[,;\n]+", str(value))
    refs = [str(r).strip() for r in refs if str(r).strip()]
    if not refs and not isinstance(value, list):
        return None
    if len(refs) == 1 and _fold(refs[0]) in _UNASSIGNED_WORDS:
        return []
    return refs


def _blank(value):
    """Puste pole (np. niewypelnione w MCP Inspectorze) znaczy 'bez zmian', nie 'wyczysc'."""
    return value is None or (isinstance(value, str) and not value.strip())


def _text_hash(text):
    return hashlib.sha256((text or "").encode()).hexdigest()[:16]


# --------------------------------------------------------------------------- #
# Narzedzia MCP
# --------------------------------------------------------------------------- #

READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=True)

INSTRUCTIONS = (
    "Read-only access to the company's Plane project-management instance (projects and work items / tasks; "
    "content is mostly in Polish). Work items are addressed by a key such as 'OSM-123' "
    "(project identifier + number). Typical flow: list_projects -> search_work_items or list_work_items -> "
    "get_work_item for the full description. Always cite the work item key and url in answers. "
    "'state' and 'priority' are raw Plane values; present them in the user's language using the names "
    "Plane shows: 'state_labels' / 'priority_labels' of a single work item, or for lists the response's "
    "'labels' ('states' / 'priorities': raw value -> language code -> name). Every language of the Plane "
    "UI is there (pl, en, it, de, fr, es, ...); translate yourself only for a language that is not listed. "
    "Filters and status names may be given in any of these languages. Always answer in the language the user "
    "writes in, even though the work items and the server's messages are in Polish, and pass that language as "
    "'language' to every tool."
)
WRITE_INSTRUCTIONS = (
    " Every change in Plane is a two-step action that needs the user's explicit consent, and it is made as the "
    "signed-in user: Plane shows each person only the work items assigned to them (the project lead also the "
    "unassigned ones). Everybody may change the status, priority, description and dates of their own work items "
    "and comment on them; only the project lead may rename them, change the assignees, create and delete work "
    "items. For the status: prepare_work_item_state_change; for the name, description, priority, assignees and "
    "dates: prepare_work_item_update; for a comment: prepare_work_item_comment; to create: "
    "prepare_work_item_create; to delete: prepare_work_item_delete. Show the returned 'question' to the user "
    "(in the user's language; the server writes it in Polish, so translate it and name states and priorities as "
    "Plane does in that language) and wait. Only after the user answers yes (in any language) call "
    "confirm_work_item_state_change (status) or confirm_work_item_change (everything else) with the "
    "confirmation_token, then report its 'message' in the user's language. A confirmation_token works once. "
    "If the user declines or says something else, do not confirm."
)


OTHERS_NOTE_INSTRUCTION = ("Start your answer with 'note', in the user's language. The user sees only their own work "
                           "items (the project lead also unassigned ones), so 'items' are not all of that person's "
                           "work items: never present them as the person's full list, and never say the person "
                           "has no other work items.")


def _list_in_project(proj, state, assignee, priority, updated_after, language):
    """Zadania jednego projektu dla list_work_items: (wiersze, uwaga o cudzych zadaniach albo None)."""
    wanted_states = _matching_states(proj, state) if state and state.strip() else None
    wanted_priority = _priority_key(priority) if priority and priority.strip() else None
    assignee = (assignee or "").strip()
    unassigned = _fold(assignee) in _UNASSIGNED_WORDS
    my_id = None
    if assignee and _is_self(assignee, proj["id"]):
        me = _me_in(proj["id"])
        if me is None:
            raise PlaneError("Nie wiem, kim jestes: filtr '" + assignee + "' dziala tylko dla zalogowanej osoby"
                             " (logowanie Entra). Podaj imie, nazwisko albo e-mail.", language)
        my_id = str(me["id"])
    rows = []
    for item in _visible_items(proj):
        row = _summary(proj, item, labels=False)
        if wanted_states is not None and row["state"] not in wanted_states:
            continue
        if wanted_priority and (row["priority"] or "none") != wanted_priority:
            continue
        if my_id is not None:
            if not _is_assigned(item, my_id, proj["id"]):
                continue
        elif assignee:
            if unassigned:
                # nieprzypisane: ani osoby, ani grupy
                if row["assignees"] or item.get("group_assignee_ids"):
                    continue
            elif not _words_in(assignee, *_assignee_texts(proj["id"], item)):
                continue
        if updated_after and (row["updated_at"] or "") < updated_after:
            continue
        rows.append(row)
    note = _others_note(proj, assignee, language) if assignee and my_id is None and not unassigned else None
    return rows, note


def build_server(token_verifier=None, auth=None):
    mcp = MCPServer(
        name="plane",
        title="Plane",
        description="Zadania i projekty z Plane" + (" (odczyt i zmiany zadan z potwierdzeniem)." if ALLOW_WRITE
                                                   else " (tylko odczyt)."),
        instructions=INSTRUCTIONS.replace("Read-only access", "Access") + WRITE_INSTRUCTIONS if ALLOW_WRITE
        else INSTRUCTIONS,
        token_verifier=token_verifier,
        auth=auth,
    )

    tool = functools.partial(_tool_with_language, mcp)

    @tool(title="List Plane projects", annotations=READ_ONLY)
    def list_projects() -> list[dict]:
        """List the Plane projects the current user can access (identifier, name, description).
        Use the 'identifier' (e.g. 'OSM') or the name as the 'project' argument of other tools."""
        return [{
            "identifier": p.get("identifier"),
            "name": p.get("name"),
            "description": (p.get("description") or "")[:500],
            "id": p.get("id"),
        } for p in _visible_projects()]

    @tool(title="Search Plane work items", annotations=READ_ONLY)
    def search_work_items(query: str, project: str | None = None, limit: int = 20) -> dict:
        """Full-text search over work item titles and descriptions. Every word of 'query' must occur
        (case-insensitive, with or without Polish characters); a key such as 'OSM-123' matches that item directly.
        Optionally restrict to one project (identifier or name). Returns the best matches with a text snippet."""
        # (slowo bez polskich znakow, slowo jak wpisane - do porownania z kluczem 'OSM-123')
        terms = [(_fold_chars(t).strip(), t.casefold()) for t in query.split() if t.strip()]
        if not terms:
            raise PlaneError("Podaj tekst do wyszukania.")
        projects = [_resolve_project(project)] if project else _visible_projects()
        hits, skipped = [], []
        for proj in projects:
            try:
                items = _visible_items(proj)
            except PlaneError:
                skipped.append(proj.get("name"))
                continue
            for item in items:
                title = _fold_chars(item.get("name"))
                key = _key(proj, item).casefold()
                body = _description(item)
                body_cf = _fold_chars(body)
                if not all(t in title or t in body_cf or raw == key for t, raw in terms):
                    continue
                score = sum(3 if (t in title or raw == key) else 1 for t, raw in terms)
                entry = _summary(proj, item, labels=False)
                position = min((body_cf.find(t) for t, _ in terms if t in body_cf), default=-1)
                if position >= 0:
                    start = max(0, position - 80)
                    entry["snippet"] = ("..." if start else "") + body[start:start + 240].replace("\n", " ")
                hits.append((score, item.get("updated_at") or "", entry))
        hits.sort(key=lambda h: (h[0], h[1]), reverse=True)
        limit = _clamp(limit, 1, 50)
        shown = [h[2] for h in hits[:limit]]
        result = {"total_matches": len(hits), "results": shown, "labels": _legend(shown)}
        if skipped:
            result["projects_skipped_no_access"] = skipped
        return result

    @tool(title="List Plane work items", annotations=READ_ONLY)
    def list_work_items(
        project: str | None = None,
        state: str | None = None,
        assignee: str | None = None,
        priority: str | None = None,
        updated_after: str | None = None,
        limit: int = 50,
        language: str | None = None,
    ) -> dict:
        """List work items of one project (or of every project the user can see when 'project' is empty), newest
        changes first, with optional filters (any language, with or without Polish characters, case-insensitive):
        state - the state name as Plane shows it ('In Progress', 'W trakcie', 'Do zrobienia', 'Backlog') or a
        common word ('done', 'zrobione', 'w toku');
        assignee - a name, surname or e-mail of an assigned person ('Jan Kowalski', 'kowalski');
        'me' = the user asking, in any Plane language ('ja', 'mnie', 'ich', 'moi', 'я', '我'...), directly or
        through an assigned group; 'none' / 'nikt' / 'niemand' (any Plane language) = work items without assignees;
        priority - urgent/high/medium/low/none or the Polish name (pilny/wysoki/sredni/niski/brak);
        updated_after - ISO date, e.g. '2026-11-01';
        language - the language the user writes in (e.g. 'pl', 'en', 'de', 'pt-BR'), for 'note'.
        If the result has 'note' (asked about another person's work items, but the user sees only their own),
        start the answer with exactly that note and do not present 'items' as all of that person's work items
        (see 'note_for_assistant'); with every project, 'note' gives the note of each project.
        An unknown state or priority returns an error with the values the project has.
        'total_matching' is the full count even when 'limit' truncates the list."""
        if project and project.strip():
            projects = [_resolve_project(project)]
        else:
            projects = _visible_projects()
        rows, notes, refused, searched = [], [], None, 0
        for proj in projects:
            try:
                found, note = _list_in_project(proj, state, assignee, priority, updated_after, language)
            except PlaneError as error:
                refused = error  # np. status, ktorego ten projekt nie ma: szukamy w pozostalych
                continue
            searched += 1
            rows += found
            if note:
                notes.append((_label(proj), note))
        if refused is not None and not searched:
            raise refused
        rows.sort(key=lambda r: r["updated_at"] or "", reverse=True)
        shown = rows[:_clamp(limit, 1, 200)]
        result = {}
        if notes:
            # na poczatku i z poleceniem: slabsze modele pomijaly 'note' na koncu i podawaly liste jako
            # wszystkie zadania tej osoby
            same = len({note for _, note in notes}) == 1
            result["note"] = notes[0][1] if same else " ".join(label + ": " + note for label, note in notes)
            result["note_for_assistant"] = OTHERS_NOTE_INSTRUCTION
        result.update({"project": _label(projects[0]) if len(projects) == 1 else "all projects",
                       "total_matching": len(rows), "items": shown, "labels": _legend(shown)})
        return result

    @tool(title="Get Plane work item", annotations=READ_ONLY)
    def get_work_item(key: str) -> dict:
        """Get one work item with its full plain-text description, dates and labels.
        'key' is e.g. 'OSM-123' (or the work item UUID)."""
        proj, cached = _find_item(key)
        try:
            item = _get("/projects/" + proj["id"] + "/work-items/" + cached["id"] + "/",
                        {"expand": "assignees,state,labels"})
        except PlaneError:
            item = cached
        description = _description(item)
        result = _summary(proj, item)
        result.update({
            "description": description[:MAX_DESCRIPTION_CHARS],
            "description_truncated": len(description) > MAX_DESCRIPTION_CHARS,
            "labels": [label.get("name") for label in item.get("labels") or [] if isinstance(label, dict)],
            "start_date": item.get("start_date"),
            "created_at": item.get("created_at"),
            "created_by": next((m["name"] for m in _members(proj["id"]) if str(m["id"]) == str(item.get("created_by"))), ""),
            "completed_at": item.get("completed_at"),
        })
        return result

    @tool(title="List Plane work item comments", annotations=READ_ONLY)
    def list_work_item_comments(key: str, limit: int = 20) -> dict:
        """List the newest comments of a work item ('key' e.g. 'OSM-123') as plain text."""
        proj, item = _find_item(key)
        raw = _get_all("/projects/" + proj["id"] + "/work-items/" + item["id"] + "/comments/", cap=500)
        names = {m["id"]: m["name"] for m in _members(proj["id"])}
        comments = []
        for c in raw:
            actor = c.get("actor_detail") if isinstance(c.get("actor_detail"), dict) else {}
            author_id = c.get("actor") or c.get("created_by")
            comments.append({
                "author": actor.get("display_name") or names.get(author_id) or "",
                "created_at": c.get("created_at"),
                "text": (c.get("comment_stripped") or html_to_text(c.get("comment_html")))[:4000],
            })
        comments.sort(key=lambda c: c["created_at"] or "", reverse=True)
        return {"key": _key(proj, item), "total": len(comments), "comments": comments[:_clamp(limit, 1, 100)]}

    @tool(title="Get Plane project details", annotations=READ_ONLY)
    def get_project_details(project: str) -> dict:
        """Project overview: workflow states with the number of work items in each, priorities breakdown and members.
        Use it for questions like 'how many tasks are in progress in project X' or 'who works on X'."""
        proj = _resolve_project(project)
        by_state, by_priority = {}, {}
        items = _visible_items(proj)
        for item in items:
            state = _state_name(proj["id"], item.get("state")) or "?"
            by_state[state] = by_state.get(state, 0) + 1
            priority = item.get("priority") or "none"
            by_priority[priority] = by_priority.get(priority, 0) + 1
        try:
            states = [{"name": s.get("name"), "group": s.get("group"), "work_items": by_state.get(s.get("name"), 0)}
                      for s in _states(proj["id"])]
        except PlaneError:
            states = [{"name": n, "work_items": c} for n, c in by_state.items()]
        try:
            members = [{"name": m["name"], "email": m["email"]} for m in _members(proj["id"])]
        except PlaneError:
            members = []
        return {
            "identifier": proj.get("identifier"),
            "name": proj.get("name"),
            "description": proj.get("description") or "",
            "total_work_items": len(items),
            "states": states,
            "work_items_by_priority": by_priority,
            "members": members,
        }

    if ALLOW_WRITE:
        register_write_tools(mcp)

    @mcp.custom_route("/health", methods=["GET"])
    async def health(request: Request):
        return JSONResponse({"status": "ok", "auth": AUTH_MODE, "writes": ALLOW_WRITE})

    return mcp


PREPARE = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=True)
# confirm_work_item_change zapisuje, tworzy i usuwa; kod potwierdzenia dziala tylko raz
CONFIRM = ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=True)

NEXT_STEP = ("Show 'question' to the user in the language they write in (it is given in Polish; translate it, "
             "keeping titles, comments and descriptions as written) and wait. Only if the user says yes, call "
             "{confirm} with this confirmation_token. If not, do nothing.")


def _question(text, **extra):
    """Odpowiedz kroku 1: pytanie do uzytkownika i kod potwierdzenia."""
    return {"confirmation_required": True, "question": text, **extra, "expires_in_seconds": CONFIRM_TTL}


def register_write_tools(mcp):
    tool = functools.partial(_tool_with_language, mcp)

    @tool(title="Prepare Plane work item status change", annotations=PREPARE)
    def prepare_work_item_state_change(key: str, new_state: str) -> dict:
        """STEP 1 of 2 for changing a work item's status. Changes NOTHING - it only checks the request and
        returns a confirmation question plus a confirmation_token.
        'key' is the work item key (e.g. 'OSM-123'), UUID or exact title; 'new_state' is a state name in any
        Plane language (e.g. 'Done', 'Gotowe') or a plain word such as 'zrobione', 'w toku', 'do zrobienia'.
        After calling this tool you MUST show the 'question' to the user and stop. Call
        confirm_work_item_state_change only after the user explicitly answers yes in a new message."""
        proj, item = _find_item_by_key_or_title(key)
        _check_can_edit(proj)
        target = _resolve_state(proj, new_state)
        current_id = item["state"].get("id") if isinstance(item.get("state"), dict) else item.get("state")
        current_name = _state_name(proj["id"], item.get("state")) or "?"
        current_pl = _pl(state_labels(current_name, _state_group(proj["id"], item.get("state"))))
        target_pl = _pl(state_labels(target.get("name"), target.get("group")))
        item_key, title = _key(proj, item), item.get("name") or ""
        if current_id == target.get("id"):
            return {"confirmation_required": False, "key": item_key, "title": title, "state": current_name,
                    "message": "Zadanie " + item_key + " „" + title + "” ma już status „" + current_pl + "”. Nic nie zmieniam."}
        token = _sign({"p": proj["id"], "i": item["id"], "f": current_id, "t": target["id"],
                       "u": _current_user_id(), "x": int(time.time()) + CONFIRM_TTL})
        return _question(
            "Czy chcesz, abym zmienił status zadania " + item_key + " „" + title + "” z „" + current_pl
            + "” na „" + target_pl + "”?",
            key=item_key, title=title, project=proj.get("name"), current_state=current_name,
            new_state=target.get("name"), current_state_labels=state_labels(current_name),
            new_state_labels=state_labels(target.get("name")), url=_summary(proj, item)["url"],
            confirmation_token=token,
            next_step=NEXT_STEP.format(confirm="confirm_work_item_state_change")
            + " Name the states as in current_state_labels / new_state_labels for that language.",
        )

    @tool(title="Confirm Plane work item status change", annotations=CONFIRM)
    def confirm_work_item_state_change(confirmation_token: str) -> dict:
        """STEP 2 of 2: performs the status change prepared by prepare_work_item_state_change.
        Call it ONLY after the user has explicitly confirmed the question from step 1 (e.g. 'tak').
        Never call it in the same turn as step 1 and never without the user's answer."""
        payload = _unsign(confirmation_token)
        _check_unused(payload)
        if payload.get("k"):
            raise PlaneError("Ten kod potwierdzenia nie dotyczy statusu - uzyj confirm_work_item_change.")
        proj = next((p for p in _visible_projects() if p["id"] == payload["p"]), None)
        if proj is None:
            raise PlaneError("Nie masz juz dostepu do projektu tego zadania.")
        _check_can_edit(proj)
        path = "/projects/" + proj["id"] + "/work-items/" + payload["i"] + "/"
        item = _get(path, {"expand": "state"})
        current_id = item["state"].get("id") if isinstance(item.get("state"), dict) else item.get("state")
        item_key, title = _key(proj, item), item.get("name") or ""
        target_name = _state_name(proj["id"], payload["t"])
        if current_id == payload["t"]:
            _use_code(payload)
            target_pl = _pl(state_labels(target_name, _state_group(proj["id"], payload["t"])))
            return {"success": True, "changed": False, "key": item_key, "title": title, "state": target_name,
                    "message": "Zadanie " + item_key + " już ma status „" + target_pl + "”."}
        if current_id != payload["f"]:
            raise PlaneError("Status zadania " + item_key + " zmienil sie w miedzyczasie (teraz: '"
                             + str(_state_name(proj["id"], item.get("state"))) + "'). Nic nie zmieniono - "
                             "zapytaj uzytkownika ponownie (prepare_work_item_state_change).")
        give_back = _use_code(payload)
        before = _state_name(proj["id"], item.get("state"))
        try:
            _patch(path, {"state": payload["t"]})
        except PlaneError:
            give_back()
            raise
        _drop_items_cache(proj["id"])
        after_item = _read_after_write(path, {"expand": "state"})
        if after_item is None:
            log.info("Zmiana statusu %s: %s -> %s (uzytkownik: %s; zadanie juz niewidoczne)", item_key, before,
                     target_name, payload["u"] or "-")
            return {"success": True, "changed": True, "key": item_key, "title": title, "previous_state": before,
                    "state": target_name, "visible_now": False,
                    "message": "Status zadania " + item_key + " „" + title + "” został zmieniony. " + NO_LONGER_VISIBLE}
        after = _state_name(proj["id"], after_item.get("state"))
        after_pl = _pl(state_labels(after, _state_group(proj["id"], after_item.get("state"))))
        log.info("Zmiana statusu %s: %s -> %s (uzytkownik: %s)", item_key, before, after, payload["u"] or "-")
        return {
            "success": after == target_name,
            "changed": True,
            "key": item_key,
            "title": title,
            "previous_state": before,
            "state": after,
            "url": _summary(proj, after_item)["url"],
            "state_labels": state_labels(after, _state_group(proj["id"], after_item.get("state"))),
            "message": "Status zadania " + item_key + " „" + title + "” został zmieniony. Teraz jest pokazane jako „"
                       + after_pl + "”.",
        }

    @tool(title="Prepare Plane work item update", annotations=PREPARE)
    def prepare_work_item_update(
        key: str,
        title: str | None = None,
        description: str | None = None,
        priority: str | None = None,
        assignees: str | None = None,
        add_assignees: str | None = None,
        remove_assignees: str | None = None,
        start_date: str | None = None,
        target_date: str | None = None,
    ) -> dict:
        """STEP 1 of 2 for changing a work item's name, description, priority, assignees or dates. Changes NOTHING -
        it checks the request and returns a confirmation question plus a confirmation_token.
        'key' e.g. 'OSM-123' (or UUID / exact title). Give only what should change; an empty field changes nothing.
        Everybody may change the priority, description and dates of their own work items; only the project lead
        may change the title and the assignees.
        title - the new name; description - the new description as plain text (replaces the old one; 'brak'
        removes it); priority - in any Plane language (urgent/high/medium/low/none, 'wysoki', 'pilny', 'alta'...);
        assignees - the full new list of people: names, surnames or e-mails separated by commas ('me' for the user,
        'nikt' / 'none' removes everyone); add_assignees / remove_assignees - people to add or remove, keeping the
        others; start_date / target_date - e.g. 2026-12-31 or 31.12.2026, 'brak' / 'none' removes the date.
        To change the status use prepare_work_item_state_change.
        After calling this tool you MUST show the 'question' to the user and stop. Call confirm_work_item_change
        only after the user explicitly answers yes in a new message."""
        proj, item = _find_item_by_key_or_title(key)
        people = [_people_refs(v) for v in (assignees, add_assignees, remove_assignees)]
        changes_lead_fields = not _blank(title) or any(p is not None for p in people)
        _check_can_edit(proj, lead_only="zmieniac nazwy zadan i przypisanych osob" if changes_lead_fields else None)
        item = _get("/projects/" + proj["id"] + "/work-items/" + item["id"] + "/") or item
        body, before, lines = {}, {}, []

        if not _blank(title) and title.strip() != (item.get("name") or ""):
            body["name"] = title.strip()[:255]
            before["name"] = item.get("name") or ""
            lines.append("nazwę: „" + before["name"] + "” → „" + body["name"] + "”")
        if not _blank(description):
            if len(description) > MAX_DESCRIPTION_INPUT:
                raise PlaneError("Opis jest za dlugi (" + str(len(description)) + " znakow, najwiecej "
                                 + str(MAX_DESCRIPTION_INPUT) + ").")
            remove = _fold(description) in _CLEAR_WORDS
            body["description_html"] = "<p></p>" if remove else _text_to_html(description)
            # opis zmieniony w Plane miedzy pytaniem a potwierdzeniem - nie nadpisujemy go bez pytania
            before["description"] = _text_hash(item.get("description_html"))
            preview = description.strip().replace("\n", " ")
            lines.append("opis: usunięcie opisu" if remove
                         else "opis na: „" + preview[:300] + ("…" if len(preview) > 300 else "") + "”")
        if not _blank(priority):
            new_priority = _priority_key(priority)
            if new_priority != (item.get("priority") or "none"):
                body["priority"] = new_priority
                before["priority"] = item.get("priority") or "none"
                lines.append("priorytet: " + _pl(priority_labels(before["priority"])) + " → "
                             + _pl(priority_labels(new_priority)))
        current = _assignee_ids(item)
        full, add, remove_people = people
        if full is not None or add or remove_people:
            new = [_person_id(proj, ref) for ref in full] if full is not None else list(current)
            for ref in add or []:
                person = _person_id(proj, ref)
                if person not in new:
                    new.append(person)
            removed = {_person_id(proj, ref) for ref in remove_people or []}
            new = [p for p in dict.fromkeys(new) if p not in removed]
            if sorted(new) != sorted(current):
                body["assignees"] = new
                before["assignees"] = sorted(current)
                lines.append("przypisane osoby: " + _people_text(proj["id"], current) + " → "
                             + _people_text(proj["id"], new))
        for field, value, label in (("start_date", start_date, "datę rozpoczęcia"),
                                    ("target_date", target_date, "termin")):
            if _blank(value):
                continue
            new_date = _parse_date(value, field)
            if new_date != item.get(field):
                body[field] = new_date
                before[field] = item.get(field)
                lines.append(label + ": " + (item.get(field) or "brak") + " → " + (new_date or "brak"))
        start = body.get("start_date", item.get("start_date"))
        target = body.get("target_date", item.get("target_date"))
        if start and target and target < start:
            raise PlaneError("Termin (" + target + ") nie moze byc wczesniej niz data rozpoczecia (" + start + ").")

        item_key, name = _key(proj, item), item.get("name") or ""
        if not body:
            return {"confirmation_required": False, "key": item_key, "title": name,
                    "message": "W zadaniu " + item_key + " „" + name + "” nie ma nic do zmiany - "
                               "podane wartosci sa takie same jak obecne."}
        token = _sign({"k": "update", "p": proj["id"], "i": item["id"], "b": body, "h": before,
                       "u": _current_user_id(), "x": int(time.time()) + CONFIRM_TTL})
        return _question(
            "Czy chcesz, abym zmienił w zadaniu " + item_key + " „" + name + "”:\n- " + "\n- ".join(lines) + "\n?",
            key=item_key, title=name, changes=sorted(body), url=_summary(proj, item)["url"],
            confirmation_token=token, next_step=NEXT_STEP.format(confirm="confirm_work_item_change"),
        )

    @tool(title="Prepare Plane work item comment", annotations=PREPARE)
    def prepare_work_item_comment(key: str, text: str) -> dict:
        """STEP 1 of 2 for adding a comment to a work item ('key' e.g. 'OSM-123'). Adds NOTHING - it returns a
        confirmation question plus a confirmation_token. 'text' is the comment as plain text.
        After calling this tool you MUST show the 'question' to the user and stop. Call confirm_work_item_change
        only after the user explicitly answers yes in a new message."""
        if not (text or "").strip():
            raise PlaneError("Komentarz nie moze byc pusty.")
        if len(text) > MAX_DESCRIPTION_INPUT:
            raise PlaneError("Komentarz jest za dlugi (najwiecej " + str(MAX_DESCRIPTION_INPUT) + " znakow).")
        proj, item = _find_item_by_key_or_title(key)
        _check_can_edit(proj)
        item_key, name = _key(proj, item), item.get("name") or ""
        token = _sign({"k": "comment", "p": proj["id"], "i": item["id"], "c": _text_to_html(text.strip()),
                       "u": _current_user_id(), "x": int(time.time()) + CONFIRM_TTL})
        preview = text.strip()
        return _question(
            "Czy chcesz, abym dodał do zadania " + item_key + " „" + name + "” komentarz:\n„"
            + preview[:500] + ("…" if len(preview) > 500 else "") + "”?",
            key=item_key, title=name, url=_summary(proj, item)["url"], confirmation_token=token,
            next_step=NEXT_STEP.format(confirm="confirm_work_item_change"),
        )

    @tool(title="Prepare Plane work item creation", annotations=PREPARE)
    def prepare_work_item_create(
        project: str,
        title: str,
        description: str | None = None,
        state: str | None = None,
        priority: str | None = None,
        assignees: str | None = None,
        start_date: str | None = None,
        target_date: str | None = None,
    ) -> dict:
        """STEP 1 of 2 for creating a work item. Creates NOTHING - it returns a confirmation question plus a
        confirmation_token. Only the project lead may create work items.
        project - identifier or name; title - the name; description - plain text; state - in any Plane language
        (default: the project's default state); priority - in any Plane language; assignees - names, surnames or
        e-mails separated by commas, 'me' for the user (default: the user); dates e.g. 2026-12-31 or 31.12.2026.
        After calling this tool you MUST show the 'question' to the user and stop. Call confirm_work_item_change
        only after the user explicitly answers yes in a new message."""
        if _blank(title):
            raise PlaneError("Podaj nazwe zadania.")
        proj = _resolve_project(project)
        _check_can_edit(proj, lead_only="tworzyc zadania")
        body = {"name": title.strip()[:255]}
        lines = ["nazwa: „" + body["name"] + "”"]
        if not _blank(description):
            if len(description) > MAX_DESCRIPTION_INPUT:
                raise PlaneError("Opis jest za dlugi (najwiecej " + str(MAX_DESCRIPTION_INPUT) + " znakow).")
            body["description_html"] = _text_to_html(description)
            preview = description.strip().replace("\n", " ")
            lines.append("opis: „" + preview[:300] + ("…" if len(preview) > 300 else "") + "”")
        if not _blank(state):
            target = _resolve_state(proj, state)
            body["state"] = target["id"]
            lines.append("status: " + _pl(state_labels(target.get("name"), target.get("group"))))
        if not _blank(priority):
            body["priority"] = _priority_key(priority)
            lines.append("priorytet: " + _pl(priority_labels(body["priority"])))
        refs = _people_refs(assignees)
        people = [_person_id(proj, ref) for ref in (refs if refs is not None else ["me"])]
        body["assignees"] = list(dict.fromkeys(people))
        lines.append("przypisane osoby: " + _people_text(proj["id"], body["assignees"]))
        for field, value, label in (("start_date", start_date, "data rozpoczęcia"), ("target_date", target_date, "termin")):
            if not _blank(value):
                body[field] = _parse_date(value, field)
                if body[field]:
                    lines.append(label + ": " + body[field])
        if body.get("start_date") and body.get("target_date") and body["target_date"] < body["start_date"]:
            raise PlaneError("Termin (" + body["target_date"] + ") nie moze byc wczesniej niz data rozpoczecia ("
                             + body["start_date"] + ").")
        token = _sign({"k": "create", "p": proj["id"], "b": body,
                       "u": _current_user_id(), "x": int(time.time()) + CONFIRM_TTL})
        return _question(
            "Czy chcesz, abym utworzył w projekcie " + _label(proj) + " zadanie:\n- " + "\n- ".join(lines) + "\n?",
            project=proj.get("name"), title=body["name"], confirmation_token=token,
            next_step=NEXT_STEP.format(confirm="confirm_work_item_change"),
        )

    @tool(title="Prepare Plane work item deletion", annotations=PREPARE)
    def prepare_work_item_delete(key: str) -> dict:
        """STEP 1 of 2 for deleting a work item ('key' e.g. 'OSM-123'). Deletes NOTHING - it returns a confirmation
        question plus a confirmation_token. Only the project lead may delete work items, and Plane also requires
        them to be its creator or a project admin.
        After calling this tool you MUST show the 'question' to the user and stop. Call confirm_work_item_change
        only after the user explicitly answers yes in a new message."""
        proj, item = _find_item_by_key_or_title(key)
        _check_can_edit(proj, lead_only="usuwac zadania")
        item_key, name = _key(proj, item), item.get("name") or ""
        token = _sign({"k": "delete", "p": proj["id"], "i": item["id"], "t": item.get("updated_at"),
                       "u": _current_user_id(), "x": int(time.time()) + CONFIRM_TTL})
        return _question(
            "Czy na pewno chcesz, abym usunął zadanie " + item_key + " „" + name + "”? Tej zmiany nie cofnę.",
            key=item_key, title=name, url=_summary(proj, item)["url"], confirmation_token=token,
            next_step=NEXT_STEP.format(confirm="confirm_work_item_change"),
        )

    @tool(title="Confirm Plane work item change", annotations=CONFIRM)
    def confirm_work_item_change(confirmation_token: str) -> dict:
        """STEP 2 of 2: saves what prepare_work_item_update, prepare_work_item_comment, prepare_work_item_create or
        prepare_work_item_delete prepared. Call it ONLY after the user has explicitly confirmed the question from
        step 1. Never call it in the same turn as step 1 and never without the user's answer."""
        payload = _unsign(confirmation_token)
        _check_unused(payload)
        kind = payload.get("k")
        if kind not in ("update", "comment", "create", "delete"):
            raise PlaneError("Ten kod potwierdzenia dotyczy zmiany statusu - uzyj confirm_work_item_state_change.")
        proj = next((p for p in _visible_projects() if p["id"] == payload["p"]), None)
        if proj is None:
            raise PlaneError("Nie masz juz dostepu do projektu tego zadania.")

        if kind == "create":
            _check_can_edit(proj, lead_only="tworzyc zadania")
            give_back = _use_code(payload)
            try:
                created = _post("/projects/" + proj["id"] + "/work-items/", payload["b"])
            except PlaneError:
                give_back()
                raise
            _drop_items_cache(proj["id"])
            item_key = _key(proj, created or {})
            log.info("Nowe zadanie %s (uzytkownik: %s)", item_key, payload["u"] or "-")
            return {"success": True, "created": True, **_summary(proj, created),
                    "message": "Zadanie " + item_key + " „" + str((created or {}).get("name") or "")
                               + "” zostało utworzone."}

        path = "/projects/" + proj["id"] + "/work-items/" + payload["i"] + "/"
        item = _get(path)
        item_key, name = _key(proj, item), item.get("name") or ""

        if kind == "delete":
            _check_can_edit(proj, lead_only="usuwac zadania")
            if payload.get("t") and item.get("updated_at") != payload["t"]:
                raise PlaneError("Zadanie " + item_key + " zmienilo sie w miedzyczasie. Nic nie usunieto - "
                                 "zapytaj uzytkownika ponownie (prepare_work_item_delete).")
            give_back = _use_code(payload)
            try:
                _delete(path)
            except PlaneError:
                give_back()
                raise
            _drop_items_cache(proj["id"])
            log.info("Usuniete zadanie %s (uzytkownik: %s)", item_key, payload["u"] or "-")
            return {"success": True, "deleted": True, "key": item_key, "title": name,
                    "message": "Zadanie " + item_key + " „" + name + "” zostało usunięte."}

        _check_can_edit(proj)
        if kind == "comment":
            give_back = _use_code(payload)
            try:
                comment = _post(path + "comments/", {"comment_html": payload["c"]})
            except PlaneError:
                give_back()
                raise
            log.info("Komentarz do %s (uzytkownik: %s)", item_key, payload["u"] or "-")
            return {"success": True, "key": item_key, "title": name, "comment_id": (comment or {}).get("id"),
                    "url": _summary(proj, item)["url"],
                    "message": "Komentarz został dodany do zadania " + item_key + " „" + name + "”."}

        # nikt nie zmienil w miedzyczasie tych samych pol - inaczej uzytkownik potwierdzil cos innego
        for field, was in payload.get("h", {}).items():
            if field == "description":
                now = _text_hash(item.get("description_html"))
            elif field == "assignees":
                now = sorted(_assignee_ids(item))
            else:
                now = item.get(field) or ("none" if field == "priority" else None)
            if now != was:
                label = "opis" if field == "description" else field
                raise PlaneError("Pole '" + label + "' zadania " + item_key + " zmienilo sie w miedzyczasie. "
                                 "Nic nie zmieniono - zapytaj uzytkownika ponownie (prepare_work_item_update).")
        give_back = _use_code(payload)
        try:
            _patch(path, payload["b"])
        except PlaneError:
            give_back()
            raise
        _drop_items_cache(proj["id"])
        after = _read_after_write(path)
        if after is None:
            # Zapis sie udal, ale osoba juz nie widzi zadania - np. zdjela siebie z przypisanych albo oddala zadanie
            # komus innemu. To sukces, nie blad: inaczej asystent mowil "nie udalo sie" i porzucal kolejne zmiany.
            log.info("Zmiana zadania %s: %s (uzytkownik: %s; zadanie juz niewidoczne)", item_key,
                     ", ".join(sorted(payload["b"])), payload["u"] or "-")
            result = {"success": True, "key": item_key, "title": payload["b"].get("name") or name,
                      "changed": sorted(payload["b"]), "not_saved": [], "visible_now": False,
                      "message": "Zadanie " + item_key + " zostało zmienione. " + NO_LONGER_VISIBLE}
            if "assignees" in payload["b"]:
                result["now"] = {"assignees": [_person_name(proj["id"], i) for i in payload["b"]["assignees"]]}
            return result
        check = {
            "name": after.get("name"),
            "priority": after.get("priority") or "none",
            "assignees": sorted(_assignee_ids(after)),
            "start_date": after.get("start_date"),
            "target_date": after.get("target_date"),
        }
        wanted = {f: (sorted(v) if f == "assignees" else v) for f, v in payload["b"].items() if f in check}
        not_saved = [f for f, v in wanted.items() if check[f] != v]
        log.info("Zmiana zadania %s: %s (uzytkownik: %s)", item_key, ", ".join(sorted(payload["b"])),
                 payload["u"] or "-")
        return {
            "success": not not_saved,
            "key": item_key,
            "title": after.get("name") or name,
            "changed": sorted(payload["b"]),
            "not_saved": not_saved,
            "now": {
                "title": after.get("name"),
                "priority": check["priority"],
                "priority_labels": priority_labels(check["priority"]),
                "assignees": [_person_name(proj["id"], i) for i in check["assignees"]],
                "start_date": check["start_date"],
                "target_date": check["target_date"],
            },
            "url": _summary(proj, after)["url"],
            "message": ("Zadanie " + item_key + " zostało zmienione." if not not_saved else
                        "Plane nie zapisal: " + ", ".join(not_saved) + "."),
        }


# --------------------------------------------------------------------------- #
# Uwierzytelnianie klientow serwera MCP (tylko transport HTTP)
# --------------------------------------------------------------------------- #

class ApiKeyHeaderMiddleware:
    """Tryb apikey: klucz mozna podac takze w naglowku 'x-api-key' (Copilot Studio, uwierzytelnianie "API key").
    Gdy zapytanie nie ma naglowka Authorization, 'x-api-key: <klucz>' zamieniamy na 'Authorization: Bearer
    <klucz>' - klucz sprawdza dalej StaticKeyVerifier (zly albo brak klucza = 401, narzedzia sie nie wykonuja)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = scope.get("headers") or []
            names = {name.lower() for name, _ in headers}
            if b"authorization" not in names:
                key = next((value for name, value in headers if name.lower() == b"x-api-key"), None)
                if key:
                    headers = [h for h in headers if h[0].lower() != b"x-api-key"]
                    scope = {**scope, "headers": headers + [(b"authorization", b"Bearer " + key.strip())]}
        await self.app(scope, receive, send)


class StaticKeyVerifier:
    """Tryb apikey: jeden wspolny klucz w naglowku 'Authorization: Bearer <klucz>' albo 'x-api-key: <klucz>'."""

    def __init__(self, key):
        self._key = key.encode()

    async def verify_token(self, token):
        if hmac.compare_digest(token.encode(), self._key):
            return AccessToken(token=token, client_id="api-key", scopes=[])
        return None


class EntraVerifier:
    """Tryb entra: sprawdza podpis, wystawce, tenant, odbiorce i waznosc tokena dostepu Entra ID."""

    def __init__(self, tenant_id, audiences):
        import jwt  # PyJWT[crypto]

        self._jwt = jwt
        self._tenant = tenant_id
        self._audiences = audiences
        self._issuers = {
            "https://login.microsoftonline.com/" + tenant_id + "/v2.0",
            "https://sts.windows.net/" + tenant_id + "/",
        }
        self._jwks = jwt.PyJWKClient(
            "https://login.microsoftonline.com/" + tenant_id + "/discovery/v2.0/keys", cache_keys=True)

    async def verify_token(self, token):
        return await anyio.to_thread.run_sync(self._verify, token)

    def _verify(self, token):
        try:
            signing_key = self._jwks.get_signing_key_from_jwt(token).key
            claims = self._jwt.decode(
                token, signing_key, algorithms=["RS256"], audience=self._audiences,
                options={"require": ["exp", "iss", "aud"]},
                leeway=120,  # zegar serwera moze sie spozniac wzgledem Entra (nbf/iat swiezego tokena "z przyszlosci")
            )
        except Exception as e:
            log.info("Odrzucono token Entra: %s", type(e).__name__)
            return None
        if claims.get("iss") not in self._issuers or claims.get("tid") != self._tenant:
            log.info("Odrzucono token Entra: obcy wystawca lub tenant")
            return None
        if not claims.get("oid"):
            log.info("Odrzucono token Entra: brak 'oid'")
            return None
        return AccessToken(
            token=token,
            client_id=claims.get("azp") or claims.get("appid") or "",
            scopes=(claims.get("scp") or "").split(),
            expires_at=claims.get("exp"),
            subject=claims["oid"],
            claims={"oid": claims["oid"], "name": claims.get("name"), "iss": claims["iss"]},
        )


def _auth_for_http(public_url):
    if AUTH_MODE == "apikey":
        key = _env("MCP_API_KEY")
        if len(key) < 24:
            sys.exit("MCP_AUTH_MODE=apikey wymaga MCP_API_KEY o dlugosci co najmniej 24 znakow.")
        return StaticKeyVerifier(key), AuthSettings(
            issuer_url=public_url, resource_server_url=None, validate_token_resource=False)

    if AUTH_MODE == "entra":
        tenant = _env("MCP_ENTRA_TENANT_ID") or _require("AZURE_TENANT_ID")
        audiences = _env_list("MCP_ENTRA_AUDIENCE")
        if not audiences:
            sys.exit("MCP_AUTH_MODE=entra wymaga MCP_ENTRA_AUDIENCE (np. api://<client-id>).")
        return EntraVerifier(tenant, audiences), AuthSettings(
            issuer_url="https://login.microsoftonline.com/" + tenant + "/v2.0",
            resource_server_url=public_url,
            validate_token_resource=False,  # odbiorce ('aud') sprawdza EntraVerifier
            required_scopes=_env_list("MCP_ENTRA_REQUIRED_SCOPES") or None,
        )

    return None, None


def _startup_problem(is_local, has_public_url):
    """Powod odmowy startu HTTP albo None.
    MCP_DEV_ACT_AS (kazde wywolanie w imieniu jednej osoby) tylko z nasluchem na localhost; za tunelem
    (MCP_PUBLIC_URL) wylacznie z kluczem API - bez niego kazdy znajacy adres dzialalby jako ta osoba."""
    if DEV_ACT_AS and not is_local:
        return "Odmowa startu: MCP_DEV_ACT_AS (tryb testowy) wymaga nasluchu na localhost (MCP_HOST=127.0.0.1)."
    if DEV_ACT_AS and has_public_url and AUTH_MODE != "apikey":
        return "Odmowa startu: MCP_DEV_ACT_AS z MCP_PUBLIC_URL (tunel) dziala tylko z MCP_AUTH_MODE=apikey."
    if AUTH_MODE == "none" and (not is_local or has_public_url) and _env("MCP_ALLOW_ANONYMOUS").lower() != "true":
        return ("Odmowa startu: serwer bylby dostepny poza localhost bez uwierzytelniania, a pokazuje wszystko, "
                "co widzi token API Plane. Ustaw MCP_AUTH_MODE=entra lub apikey (albo swiadomie "
                "MCP_ALLOW_ANONYMOUS=true).")
    return None


def _parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Serwer MCP dla Plane")
    transport = _env("MCP_TRANSPORT", "stdio").lower()
    if transport not in ("stdio", "http"):
        sys.exit("MCP_TRANSPORT musi miec wartosc: stdio albo http.")
    parser.add_argument("--transport", choices=["stdio", "http"], default=transport,
                        help="stdio (domyslnie) albo http; domyslna wartosc z MCP_TRANSPORT")
    parser.add_argument("--http", dest="transport", action="store_const", const="http",
                        help="skrot dla --transport http")
    parser.add_argument("--host", default=_env("MCP_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(_env("MCP_PORT", "8000")))
    return parser.parse_args(argv)


def _check_plane():
    """Przy starcie: czy Plane odpowiada i czy token widzi przestrzen robocza. Tylko ostrzega (Plane moze sie
    jeszcze uruchamiac) - zeby blad konfiguracji bylo widac w logu od razu, a nie dopiero w odpowiedzi Copilota."""
    for name in ("PLANE_BASE_URL", "PLANE_API_URL"):
        path = urlparse(_env(name)).path
        if path not in ("", "/"):
            log.warning("%s zawiera sciezke (%s) - podaj sam adres serwera Plane; przestrzen robocza ustawia "
                        "PLANE_WORKSPACE_SLUG.", name, path)
    try:
        _get("/projects/", {"per_page": 1})
    except PlaneError as e:
        problem = str(e).split(" [Note for the assistant")[0]   # notka dla asystenta nie dotyczy logu
        log.warning("Plane nie odpowiada poprawnie: %s Sprawdz PLANE_API_URL, PLANE_WORKSPACE_SLUG i bot token.",
                    problem)
    else:
        log.info("Plane: polaczenie i bot token dzialaja (przestrzen %s).", PLANE_WORKSPACE_SLUG)


def main():
    global _LOG_TOOL_CALLS
    args = _parse_args()

    labels_problem = plane_labels.ensure_fresh(PLANE_BASE_URL, _session.verify)
    if labels_problem:
        log.warning("%s - uzywam dotychczasowych tlumaczen statusow.", labels_problem)

    if args.transport == "stdio":
        if AUTH_MODE != "none":
            log.warning("MCP_AUTH_MODE=%s dotyczy tylko transportu HTTP - w stdio jest ignorowany.", AUTH_MODE)
        build_server().run("stdio")
        return

    is_local = args.host in ("127.0.0.1", "localhost", "::1")
    public_url = _env("MCP_PUBLIC_URL") or "http://" + ("localhost" if is_local else args.host) + ":" + str(args.port)
    public_url = public_url.rstrip("/")

    problem = _startup_problem(is_local, bool(_env("MCP_PUBLIC_URL")))
    if problem:
        sys.exit(problem)

    verifier, auth = _auth_for_http(public_url)
    _check_plane()

    allowed_hosts = ["127.0.0.1:*", "localhost:*", "[::1]:*"] + _env_list("MCP_ALLOWED_HOSTS")
    public_host = urlparse(public_url).netloc
    if public_host:
        allowed_hosts += [public_host, public_host + ":*"]

    log.info("Plane MCP: %s/mcp (nasluch %s:%s, uwierzytelnianie: %s, zmiany: %s%s)", public_url, args.host,
             args.port, AUTH_MODE, "tak" if ALLOW_WRITE else "nie",
             ", w imieniu " + DEV_ACT_AS if DEV_ACT_AS else "")
    _LOG_TOOL_CALLS = True
    server = build_server(verifier, auth)
    app = server.streamable_http_app(
        stateless_http=True,   # bez sesji po stronie serwera - dziala za load balancerem / reverse proxy
        json_response=True,
        transport_security=TransportSecuritySettings(
            allowed_hosts=allowed_hosts,
            # Dotyczy tylko klientow przegladarkowych (np. MCP Inspector); Copilot nie wysyla naglowka Origin.
            allowed_origins=["http://127.0.0.1:*", "http://localhost:*", "http://[::1]:*"]
            + _env_list("MCP_ALLOWED_ORIGINS"),
        ),
        host=args.host,
    )
    if AUTH_MODE == "apikey":
        app = ApiKeyHeaderMiddleware(app)

    import uvicorn

    uvicorn.run(app, host=args.host, port=args.port, log_level=server.settings.log_level.lower())


if __name__ == "__main__":
    main()
