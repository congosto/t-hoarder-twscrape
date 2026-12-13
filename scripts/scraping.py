import asyncio
import re
from contextlib import aclosing

from loguru import logger
from twscrape import API, parse_tweets, parse_users
from twscrape import queue_client as _twscrape_qc

from config import ACCOUNTS_DB


def _tweet_to_dict(tweet) -> dict:
    user = tweet.user
    media_urls = (
        [p.url for p in tweet.media.photos]
        + [v.thumbnailUrl for v in tweet.media.videos]
        + [a.thumbnailUrl for a in tweet.media.animated]
    )
    expanded_url = tweet.links[0].url if tweet.links else None
    quoted = tweet.quotedTweet

    return {
        # metadatos básicos del tweet
        "id": str(tweet.id),
        "date": str(tweet.date),
        "username": user.username,
        "text": tweet.rawContent,
        "source": tweet.sourceLabel,
        "lang": tweet.lang or "und",
        # metadatos de interacción
        "reply_count": tweet.replyCount or 0,
        "retweet_count": tweet.retweetCount or 0,
        "like_count": tweet.likeCount or 0,
        "quote_count": tweet.quoteCount or 0,
        "views_count": tweet.viewCount or 0,
        "in_reply_to_user_id_str": tweet.inReplyToUser.id_str if tweet.inReplyToUser else None,
        "in_reply_to_user_username": tweet.inReplyToUser.username if tweet.inReplyToUser else None,
        "in_reply_to_tweet_id_str": tweet.inReplyToTweetIdStr,
        "conversation_id_str": tweet.conversationIdStr,
        "is_quote_status": tweet.isQuoteStatus,
        "quoted_tweet_username": quoted.user.username if quoted else None,
        "quoted_tweet_url": quoted.url if quoted else None,
        # metadatos del autor del tweet
        "user_id": str(user.id),
        "user_displayname": user.displayname,
        "followers_count": getattr(user, "followersCount", 0) or 0,
        "friends_count": getattr(user, "friendsCount", 0) or 0,
        "statuses_count": getattr(user, "statusesCount", 0) or 0,
        "favourites_count": getattr(user, "favouritesCount", 0) or 0,
        "listed_count": getattr(user, "listedCount", 0) or 0,
        "location": getattr(user, "location", "") or "",
        "created_at": str(getattr(user, "created", "")),
        "user_verified": getattr(user, "verified", False) or False,
        "is_blue_verified": getattr(user, "blue", False) or False,
        "verified_type": getattr(user, "blueType", None),
        # metadatos del contenido
        "expanded_url": expanded_url,
        "media": ";".join(media_urls) if media_urls else None,
        # enlace del tweet
        "url": tweet.url,
    }


def _user_to_dict(user) -> dict:
    return {
        "id": str(user.id),
        "username": getattr(user, "username", ""),
        "displayname": getattr(user, "displayname", ""),
        "description": getattr(user, "rawDescription", "") or getattr(user, "description", ""),
        "followers_count": getattr(user, "followersCount", 0) or 0,
        "friends_count": getattr(user, "friendsCount", 0) or 0,
        "statuses_count": getattr(user, "statusesCount", 0) or 0,
        "favourites_count": getattr(user, "favouritesCount", 0) or 0,
        "listed_count": getattr(user, "listedCount", 0) or 0,
        "location": getattr(user, "location", "") or "",
        "created_at": str(getattr(user, "created", "")),
        "user_verified": getattr(user, "verified", False) or False,
        "is_blue_verified": getattr(user, "blue", False) or False,
        "verified_type": getattr(user, "blueType", None),
        "url": getattr(user, "url", "") or "",
        "profile_image_url": getattr(user, "profileImageUrl", "") or "",
    }


async def search_tweets(query: str, n: int = 100, product: str = "Top") -> list[dict]:
    tweets, _ = await search_tweets_watched(query, n=n, product=product, page_pause=0)
    return tweets


SEARCH_PAGE_PAUSE = 0.5  # s entre páginas de una búsqueda (20-11-2026)


async def search_tweets_watched(query: str, n: int = 100, product: str = "Top",
                                page_pause: float = SEARCH_PAGE_PAUSE
                                ) -> tuple[list[dict], str | None]:
    """Como search_tweets, pero devuelve además el aviso "Blocked by ..." si
    twscrape abortó la búsqueda (None si no). Al abortar, el iterador termina
    en silencio con lo que llevara, así que sin esto un 429 de Cloudflare en la
    primera página es indistinguible de una ventana sin tweets (20-11-2026,
    debate cara a cara: la continuación recibió 0 por el 429 y dio el día por
    completo).

    page_pause espacia las páginas (20 tweets cada una), como en
    get_retweeters: twscrape las pide seguidas y una consulta que desborda son
    ~40 peticiones en ráfaga desde la misma IP, lo que dispara el 429 de
    Cloudflare en temas densos (debate cara a cara, 20-11-2026)."""
    api = API(ACCOUNTS_DB)
    suspects: list[str] = []  # cuentas desactivadas en esta llamada por los 404
    while True:
        blocked: list[str] = []
        disabled: list[str] = []
        _REJECTED_404.clear()
        handler = logger.add(_block_sink(blocked, disabled), level="TRACE")
        try:
            tweets = []
            async with aclosing(api.search_raw(query, limit=n, kv={"product": product})) as pages:
                async for rep in pages:
                    tweets.extend(_tweet_to_dict(t) for t in parse_tweets(rep.json(), n))
                    if page_pause:
                        await asyncio.sleep(page_pause)
        except _AbortReqError as e:
            _note_abort(e, blocked)
        finally:
            logger.remove(handler)
        rejected = list(dict.fromkeys(_REJECTED_404))
        if rejected:
            # la consulta se abortó: nunca es «ventana sin más tweets»
            blocked.append(f"X answered 404 to account {', '.join(rejected)}")
        if tweets or not (disabled or rejected):
            return tweets, (blocked[-1] if blocked else None)
        # X niega la búsqueda a esa cuenta (27-11-2026): fuera del pool y otra vez
        for username in dict.fromkeys(disabled):
            await api.pool.mark_inactive(username, "Search disabled by X (ProductDisabled)")
            logger.warning(f"Account {username} deactivated: X denies it search "
                           f"(ProductDisabled, restricted account). Retrying with another account.")
        for username in rejected:
            if suspects:
                # otra cuenta más con 404: no es la cuenta sino X o twscrape
                # (el fallo del x-client-transaction-id, #248). Se devuelven al
                # pool las desactivadas y la descarga se trata como bloqueada.
                for s in suspects:
                    await api.pool.set_active(s, True)
                logger.warning(f"X answered 404 to several accounts ({', '.join(suspects + [username])}): "
                               f"not deactivating them. If some are suspended, delete them in Accounts.")
                return tweets, blocked[-1]
            await api.pool.mark_inactive(username, "Search rejected by X (404, suspended account?)")
            suspects.append(username)
            logger.warning(f"Account {username} deactivated: X rejects its searches with 404 "
                           f"(suspended account?). Retrying with another account.")


# Cuenta suspendida (27-11-2026, eliza_restapi, horas después del ProductDisabled):
# X responde 404 a toda búsqueda. twscrape lo toma por su fallo del
# x-client-transaction-id (#248), reintenta tres veces y lanza AbortReqError,
# que su propio QueueClient traga: la consulta acaba vacía, sin aviso y sin
# bloquear la cuenta, que vuelve a salir en la siguiente. Solo Ctx.req sabe qué
# cuenta era, así que se envuelve para anotarla.
_REJECTED_404: list[str] = []


def _watch_ctx_req():
    ctx_cls = getattr(_twscrape_qc, "Ctx", None)
    abort_exc = getattr(_twscrape_qc, "AbortReqError", None)
    if ctx_cls is None or abort_exc is None or getattr(ctx_cls.req, "_watched", False):
        return
    original = ctx_cls.req

    async def req(self, method, url, params=None):
        try:
            return await original(self, method, url, params=params)
        except abort_exc:
            _REJECTED_404.append(self.acc.username)
            raise

    req._watched = True
    ctx_cls.req = req


_watch_ctx_req()

# Desde twscrape 0.21 las peticiones abortadas (bloqueo de Cloudflare, 404,
# error de X sin datos) lanzan AbortReqError en vez de acabar en silencio
# (13-12-2026). Se capturan para seguir distinguiendo bloqueo de «sin datos»
# con la misma lógica de antes (blocked / _REJECTED_404).
_AbortReqError = getattr(_twscrape_qc, "AbortReqError", None) or type("_NeverRaised", (Exception,), {})


def _note_abort(e: Exception, blocked: list[str]):
    """Anota en blocked un AbortReqError que no hayan anotado ya el sink
    ("Blocked by ...") ni el vigilante de 404."""
    if not blocked and not _REJECTED_404:
        blocked.append(str(e)[:200])


# Respuesta de X a una cuenta restringida (27-11-2026, eliza_restapi): HTTP 200,
# "(-1) InvalidArgument: ProductDisabled: Closed gate stopped execution of the
# pipeline (LatestTabSrpDenySuspendedUsers)" y timeline vacío. twscrape lo deja
# pasar como aviso con datos (DEBUG) y la búsqueda acaba sin tweets ni error.
# Su log TRACE "status - remaining/limit - username - errores" lleva la cuenta.
_DISABLED_RE = re.compile(r"^\s*\d+ - \S+\s*/\s*\S+ - (\S+) - .*ProductDisabled")


def _block_sink(blocked: list[str], disabled: list[str] | None = None):
    """Sink de loguru que guarda en blocked los avisos "Blocked by ..." de
    twscrape (Cloudflare/HTML), la única señal de que abortó la petición, y en
    disabled las cuentas a las que X niega la búsqueda (ProductDisabled)."""
    def sink(message):
        record = message.record
        if not record["name"].startswith("twscrape"):
            return
        if record["message"].startswith("Blocked by"):
            blocked.append(record["message"])
        elif disabled is not None and (m := _DISABLED_RE.match(record["message"])):
            disabled.append(m.group(1))
    return sink


async def user_tweets(username: str, n: int = 100) -> list[dict]:
    api = API(ACCOUNTS_DB)
    user = await api.user_by_login(username)
    tweets = []
    async for tweet in api.user_tweets(user.id, limit=n):
        tweets.append(_tweet_to_dict(tweet))
    return tweets


async def get_user(username: str) -> dict:
    api = API(ACCOUNTS_DB)
    user = await api.user_by_login(username)
    return _user_to_dict(user)


def _msec_to_date(value) -> str | None:
    if value in (None, ""):
        return None
    from datetime import datetime, timezone
    return str(datetime.fromtimestamp(int(value) / 1000, tz=timezone.utc).replace(microsecond=0))


async def user_about(username: str, api: API | None = None) -> dict | None:
    """Datos de la página x.com/{username}/about (AboutAccountQuery). Se parsea la
    respuesta en bruto en vez de twscrape.parse_about para no perder campos que
    este ignora (created_country_accurate).

    Devuelve {"about_status": "not_found"} si X responde que la cuenta no existe y
    "unavailable" si está suspendida/no disponible. Si twscrape no obtiene respuesta
    (abortada: bloqueo, rate limit, fallo de x-client-transaction-id) lanza
    RuntimeError, para que se anote como error y se reintente, no como not_found."""
    api = api or API(ACCOUNTS_DB)
    try:
        rep = await api.user_about_raw(username)
    except _AbortReqError as e:
        raise RuntimeError(f"request aborted by twscrape ({str(e)[:200]})") from e
    if not rep:
        raise RuntimeError("no response from X (request aborted by twscrape)")
    obj = ((rep.json().get("data") or {}).get("user_result_by_screen_name") or {}).get("result")
    if not obj:
        return {"about_status": "not_found"}
    if obj.get("__typename") != "User":
        return {"about_status": "unavailable"}
    about = obj.get("about_profile") or {}
    changes = about.get("username_changes") or {}
    verification = obj.get("verification_info") or {}
    reason = verification.get("reason") or {}
    return {
        "user_id": str(obj.get("rest_id", "")),
        "about_account_based_in": about.get("account_based_in"),
        "about_location_accurate": about.get("location_accurate"),
        "about_created_country_accurate": about.get("created_country_accurate"),
        "about_source": about.get("source"),
        "about_affiliate_username": about.get("affiliate_username"),
        "about_username_changes": int(changes["count"]) if changes.get("count") not in (None, "") else None,
        "about_username_last_changed": _msec_to_date(changes.get("last_changed_at_msec")),
        "about_identity_verified": verification.get("is_identity_verified"),
        "about_verified_since": _msec_to_date(reason.get("verified_since_msec")),
        "about_status": "ok",
    }


async def search_hashtag(hashtag: str, n: int = 100) -> list[dict]:
    hashtag = hashtag.lstrip("#")
    return await search_tweets(f"#{hashtag}", n=n)


async def search_mentions(username: str, n: int = 100) -> list[dict]:
    username = username.lstrip("@")
    return await search_tweets(f"@{username}", n=n)


async def tweet_replies(tweet_id: int | str, n: int = 100) -> list[dict]:
    api = API(ACCOUNTS_DB)
    replies = []
    async for tweet in api.tweet_replies(int(tweet_id), limit=n):
        replies.append(_tweet_to_dict(tweet))
    return replies


async def get_retweeters(tweet_id: int | str, n: int = 100, page_pause: float = 0.5) -> list[dict]:
    """Si twscrape aborta la petición (p. ej. "Blocked by Cloudflare: 429") el
    iterador termina en silencio, igual que si el tweet no tuviera más RTs. Se
    vigila su logger para distinguirlo y lanzar RuntimeError, de modo que quien
    llama reintente en vez de dar el tweet por descargado con 0 (o con una parte).

    page_pause espacia las páginas (20 usuarios cada una): twscrape las pide
    seguidas y un tweet con miles de RTs eran cientos de peticiones en ráfaga
    desde la misma IP, que es lo que disparaba el 429 de Cloudflare (12-10-2026).
    Dormir con el generador suspendido retrasa la petición de la página siguiente."""
    api = API(ACCOUNTS_DB)
    suspects: list[str] = []
    while True:
        blocked: list[str] = []
        _REJECTED_404.clear()
        handler = logger.add(_block_sink(blocked), level="WARNING")
        try:
            retweeters = []
            async for rep in api.retweeters_raw(int(tweet_id), limit=n):
                retweeters.extend(_user_to_dict(u) for u in parse_users(rep.json(), n))
                if page_pause:
                    await asyncio.sleep(page_pause)
        except _AbortReqError as e:
            _note_abort(e, blocked)
        finally:
            logger.remove(handler)
        if blocked:
            raise RuntimeError(f"request aborted by twscrape ({blocked[-1]})")
        rejected = list(dict.fromkeys(_REJECTED_404))
        if not rejected:
            return retweeters
        # cuenta suspendida: 404 y twscrape aborta en silencio (ver _REJECTED_404)
        if retweeters or suspects:
            for s in suspects:
                await api.pool.set_active(s, True)
            raise RuntimeError(f"request aborted by twscrape (X answered 404 to "
                               f"{', '.join(suspects + rejected)})")
        username = rejected[0]
        await api.pool.mark_inactive(username, "Request rejected by X (404, suspended account?)")
        suspects.append(username)
        logger.warning(f"Account {username} deactivated: X rejects its requests with 404 "
                       f"(suspended account?). Retrying with another account.")


async def tweet_details(tweet_id: int | str) -> dict | None:
    api = API(ACCOUNTS_DB)
    tweet = await api.tweet_details(int(tweet_id))
    if tweet is None:
        return None
    return _tweet_to_dict(tweet)


async def get_followers(username: str, n: int = 100) -> list[dict]:
    api = API(ACCOUNTS_DB)
    user = await api.user_by_login(username)
    followers = []
    async for follower in api.followers(user.id, limit=n):
        followers.append(_user_to_dict(follower))
    return followers


async def get_following(username: str, n: int = 100) -> list[dict]:
    api = API(ACCOUNTS_DB)
    user = await api.user_by_login(username)
    following = []
    async for followee in api.following(user.id, limit=n):
        following.append(_user_to_dict(followee))
    return following


async def get_retweeters_batch(
    tweet_ids: list[int | str], n: int = 100, flatten: bool = True
) -> list[dict] | dict[str, list[dict]]:
    tweet_ids = list(dict.fromkeys(str(tid) for tid in tweet_ids if str(tid).strip()))

    retweeters_by_tweet: dict[str, list[dict]] = {}
    for tweet_id in tweet_ids:
        users = await get_retweeters(tweet_id, n=n)
        for u in users:
            u["source_tweet_id"] = tweet_id
        retweeters_by_tweet[tweet_id] = users

    if flatten:
        return [u for users in retweeters_by_tweet.values() for u in users]
    return retweeters_by_tweet


async def user_tweets_and_replies(username: str, n: int = 100) -> list[dict]:
    api = API(ACCOUNTS_DB)
    user = await api.user_by_login(username)
    tweets = []
    async for tweet in api.user_tweets_and_replies(user.id, limit=n):
        tweets.append(_tweet_to_dict(tweet))
    return tweets


async def user_media(username: str, n: int = 100) -> list[dict]:
    api = API(ACCOUNTS_DB)
    user = await api.user_by_login(username)
    tweets = []
    async for tweet in api.user_media(user.id, limit=n):
        tweets.append(_tweet_to_dict(tweet))
    return tweets


async def verified_followers(username: str, n: int = 100) -> list[dict]:
    api = API(ACCOUNTS_DB)
    user = await api.user_by_login(username)
    followers = []
    async for follower in api.verified_followers(user.id, limit=n):
        followers.append(_user_to_dict(follower))
    return followers
