import asyncio
import sqlite3
from contextlib import aclosing
from datetime import datetime, timezone

from loguru import logger
from twscrape import API, AccountsPool, parse_tweets
from twscrape.account import has_required_cookies
from twscrape.xclid import XClIdParseError

from config import ACCOUNTS_DB as DEFAULT_DB_FILE


async def add_account(username: str, password: str, email: str, email_password: str,
                       cookies: str, db_file: str = DEFAULT_DB_FILE) -> dict:
    if not cookies:
        raise ValueError("cookies es obligatorio. Formato: 'auth_token=...; ct0=...'")

    conn = sqlite3.connect(db_file)
    conn.close()
    api = API(db_file)

    try:
        # pool.add_account solo avisa si la cuenta ya existe y no toca nada:
        # en ese caso se actualizan las cookies y se limpian sus bloqueos.
        existing = await api.pool.get_account(username)
        if existing:
            await api.pool.add_account_cookies(username, cookies)
            acc = await api.pool.get_account(username)
            acc.locks = {}
            await api.pool.save(acc)
        else:
            await api.pool.add_account(username, password, email, email_password, cookies=cookies)
    except Exception as e:
        return {"success": False, "message": str(e)}

    target = await api.pool.get_account(username)
    active = bool(target.active) if target else False

    return {"success": True, "active": active, "updated": existing is not None}


async def list_accounts(db_file: str = DEFAULT_DB_FILE) -> list[dict]:
    api = API(db_file)
    accounts = await api.pool.get_all()
    return [
        {"username": acc.username, "email": acc.email, "active": acc.active, "locks": acc.locks,
         "error_msg": acc.error_msg or ""}
        for acc in accounts
    ]


async def delete_account(username: str, db_file: str = DEFAULT_DB_FILE) -> dict:
    api = API(db_file)
    try:
        await api.pool.delete_accounts(username)
    except Exception as e:
        return {"success": False, "message": str(e)}
    return {"success": True}


# ---------- Test de cuentas (Settings > Test Accounts, 13-12-2026) ----------
# Cada cuenta hace ella sola una búsqueda Latest de una página (20 tweets),
# sin rotar a otra: así se sabe qué le pasa a cada una en vez de qué le pasa
# al pool. twscrape aparca o desactiva la cuenta según la respuesta (rate
# limit, sesión caducada, suspensión), igual que en una descarga normal.

TEST_QUERY = "the"
TEST_QUEUE = "SearchTimeline"
_TEST_PAUSE = 1.0  # s entre cuentas, como entre consultas de una descarga


class _SingleAccountPool(AccountsPool):
    """Pool que entrega una sola vez la cuenta pedida, esté activa o no, y
    después ninguna: si falla, twscrape no la cambia por otra."""

    def __init__(self, db_file: str, username: str):
        super().__init__(db_file)
        self._username = username
        self._served = False

    async def get_for_queue_or_wait(self, queue: str):
        if self._served:
            return None
        self._served = True
        return await self.get(self._username)


def _test_sink(messages: list[str]):
    def sink(message):
        if message.record["name"].startswith("twscrape"):
            messages.append(message.record["message"])
    return sink


def _lock_until(acc, queue: str = TEST_QUEUE):
    until = (acc.locks or {}).get(queue)
    return until if until and until > datetime.now(timezone.utc) else None


async def test_account(username: str, db_file: str = DEFAULT_DB_FILE,
                       reactivate: bool = True, clear_locks: bool = True) -> dict:
    """Prueba una cuenta con una búsqueda real. Devuelve username, status
    (OK, Busy, Rate limited, No session, Restricted, Locked by X, Suspended?,
    Session expired, Blocked, twscrape error, No results, Error), detail, tweets
    y active. Con clear_locks se quita antes el bloqueo de la cola de búsqueda;
    si el rate limit sigue vigente, X lo repite y twscrape lo vuelve a anotar."""
    pool = _SingleAccountPool(db_file, username)
    acc = await pool.get(username)
    row = {"username": username, "was_active": bool(acc.active), "status": "", "detail": "",
           "tweets": 0, "active": bool(acc.active)}

    if not has_required_cookies(acc.cookies):
        row.update(status="No session", detail="Missing auth_token/ct0: add the cookies again in New Account")
        return row
    until = _lock_until(acc)
    # Al desactivar una cuenta twscrape no le quita el bloqueo de 15 min que le
    # puso al cogerla: en una inactiva es un resto y se limpia siempre
    if until and (clear_locks or not acc.active):
        await pool.unlock(username, TEST_QUEUE)
    elif until:
        # twscrape bloquea la cola 15 min al coger la cuenta y la libera al
        # acabar: un bloqueo vigente es una descarga en curso o un rate limit
        row.update(status="Busy",
                   detail=f"Locked until {until.strftime('%Y-%m-%d %H:%M')} UTC: in use by a running "
                          "download or resting after a rate limit; not tested")
        return row

    messages: list[str] = []
    handler = logger.add(_test_sink(messages), level="TRACE")
    error = None
    try:
        api = API(pool)
        async with aclosing(api.search_raw(TEST_QUERY, limit=20, kv={"product": "Latest"})) as pages:
            async for rep in pages:
                row["tweets"] += len(list(parse_tweets(rep.json(), 20)))
                break
    except Exception as e:  # AbortReqError, ApiError, XClIdParseError...
        error = e
    finally:
        logger.remove(handler)

    after = await pool.get(username)
    log_text = " | ".join(messages)
    if error is not None:
        text = str(error)
        if isinstance(error, XClIdParseError):
            row.update(status="twscrape error",
                       detail=f"{text[:160]} (update twscrape: pip install -U twscrape)")
        elif text.startswith("Blocked by"):
            row.update(status="Blocked", detail=f"{text} (wait a few minutes; it is the IP, not the account)")
        elif "XClIdGen" in text:
            row.update(status="Suspended?", detail="X answers 404 to its searches (suspended account?)")
        else:
            row.update(status="Error", detail=text[:200])
    elif "ProductDisabled" in log_text:
        await pool.mark_inactive(username, "Search disabled by X (ProductDisabled)")
        row.update(status="Restricted", detail="X denies it search (ProductDisabled); deactivated")
    elif row["tweets"]:
        row.update(status="OK", detail=f"{row['tweets']} tweets received")
        if reactivate and not after.active:
            await pool.reactivate(username)
            row["detail"] += "; reactivated"
    elif "Rate limited:" in log_text and _lock_until(after):
        # antes que las inactivas: una inactiva también puede topar con el límite
        row.update(status="Rate limited",
                   detail=f"Rate limit hit; resting until {_lock_until(after).strftime('%Y-%m-%d %H:%M')} UTC")
    elif "temporarily locked" in log_text:
        row.update(status="Locked by X",
                   detail="Log in to x.com with this account to unlock it, then test it again")
    elif not after.active:
        row.update(status="Session expired",
                   detail=f"Deactivated by twscrape: {after.error_msg or 'session rejected'}; "
                          "add fresh cookies in New Account")
    elif _lock_until(after):
        row.update(status="Error",
                   detail=f"{messages[-1][:160] if messages else 'Request failed'}; resting until {_lock_until(after).strftime('%Y-%m-%d %H:%M')} UTC")
    else:
        row.update(status="No results", detail=(messages[-1][:200] if messages else "No tweets and no error"))

    row["active"] = bool((await pool.get(username)).active)
    return row


async def test_accounts(usernames: list[str], db_file: str = DEFAULT_DB_FILE,
                        reactivate: bool = True, on_result=None, clear_locks: bool = True) -> list[dict]:
    results = []
    for i, username in enumerate(usernames):
        if i:
            await asyncio.sleep(_TEST_PAUSE)
        try:
            row = await test_account(username, db_file, reactivate, clear_locks)
        except Exception as e:
            row = {"username": username, "status": "Error", "detail": str(e)[:200], "tweets": 0}
        results.append(row)
        if on_result:
            on_result(row)
    return results
