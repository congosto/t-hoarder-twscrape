import queue
import re
import time
from types import SimpleNamespace
from pathlib import Path

import pandas as pd
from loguru import logger

from async_utils import add_waiter, remove_waiter, run_async
import context
import scraping
from utils import clean_text, clean_tweets


_forwarders: dict[int, tuple] = {}


def _start_forwarding_twscrape_logs(log):
    """Reenvía a la consola de la app los avisos de rate-limit/cuentas que twscrape
    emite por su propio logger (loguru) y que de otro modo solo se ven en la terminal.

    twscrape corre en el hilo del event loop (async_utils), y desde ahí no se puede
    tocar Streamlit: el sink solo encola, y el hilo de la sesión vuelca la cola
    mientras espera en run_async (add_waiter) y al terminar."""
    pending = queue.Queue()

    def sink(message):
        record = message.record
        # "scraping": avisos propios sobre cuentas (p. ej. una desactivada)
        if record["name"].startswith(("twscrape", "scraping")):
            pending.put(f"[twscrape] {record['message']}")

    def drain():
        while True:
            try:
                log(pending.get_nowait())
            except queue.Empty:
                return

    handler = logger.add(sink, level="INFO")
    add_waiter(drain)
    _forwarders[handler] = drain
    return handler


def _stop_forwarding_twscrape_logs(handler) -> None:
    logger.remove(handler)
    drain = _forwarders.pop(handler, None)
    if drain:
        remove_waiter(drain)
        drain()

_FREQ_UNITS = {
    "min": "minutes", "mins": "minutes", "minute": "minutes", "minutes": "minutes",
    "hour": "hours", "hours": "hours",
    "day": "days", "days": "days",
    "week": "weeks", "weeks": "weeks",
    "month": "months", "months": "months",
    "year": "years", "years": "years",
}


def _parse_frequency(frequency: str) -> pd.DateOffset:
    parts = frequency.strip().split()
    if len(parts) == 1:
        n, unit = 1, parts[0]
    else:
        n, unit = int(parts[0]), parts[1]
    kwarg = _FREQ_UNITS[unit.lower()]
    return pd.DateOffset(**{kwarg: n})


def _to_utc_timestamp(value) -> pd.Timestamp:
    ts = pd.Timestamp(value)
    return ts.tz_localize("UTC") if ts.tzinfo is None else ts.tz_convert("UTC")


def date_sequence(since, until, frequency: str) -> list[pd.Timestamp]:
    since = _to_utc_timestamp(since)
    until = _to_utc_timestamp(until)
    offset = _parse_frequency(frequency)

    dates = [since]
    current = since
    while current < until:
        current = min(current + offset, until)
        dates.append(current)

    return dates


def _to_dataframe(tweets: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(tweets)


def _write_csv(df: pd.DataFrame, path: Path, append: bool) -> None:
    df.to_csv(path, mode="a" if append else "w", header=not append, index=False, encoding="utf-8")


def _grouped(query: str) -> str:
    """Envuelve la consulta en paréntesis si tiene un OR suelto, antes de
    añadirle las fechas: sin ellos X aplica since:/until: solo al último
    término y el resto llega sin acotar (27-11-2026: «#a OR #b ... since:..
    until:..» trajo 1.158 de 1.213 tweets del día siguiente)."""
    q = query.strip()
    if not re.search(r"\bOR\b", q):
        return q
    if q.startswith("("):
        depth = 0
        for i, ch in enumerate(q):
            depth += ch == "("
            depth -= ch == ")"
            if depth == 0:
                if i == len(q) - 1:
                    return q  # ya va entera entre paréntesis
                break
    return f"({q})"


def _fmt_elapsed(seconds: int) -> str:
    return f"{seconds // 3600}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"


_BLOCK_RETRIES = 3
_BLOCK_RETRY_WAIT = 60  # s; se multiplica por el nº de intento


def _search_unblocked(query: str, n: int, product: str, log, counts) -> list[dict]:
    """Búsqueda que no confunde un bloqueo con el final de los datos
    (20-11-2026). Si twscrape aborta ("Blocked by Cloudflare: 429") se
    reintenta la consulta con esperas crecientes; si sigue bloqueada se lanza
    RuntimeError para que la descarga pare y se reanude desde el contexto, en
    vez de dar la ventana por completa. Excepción: si antes del bloqueo ya
    habían llegado >= min(n, _OVERFLOW_WARN) tweets, la ventana desborda
    igualmente y la continuación sigue desde su frontera, así que se aceptan.

    counts necesita atributos queries y received (cada intento cuenta)."""
    for attempt in range(1, _BLOCK_RETRIES + 1):
        tweets, blocked = run_async(scraping.search_tweets_watched(query, n=n, product=product))
        counts.queries += 1
        counts.received += len(tweets)
        if not blocked or len(tweets) >= min(n, _OVERFLOW_WARN):
            return tweets
        if attempt == _BLOCK_RETRIES:
            raise RuntimeError(
                f"Search blocked by X ({blocked}) after {_BLOCK_RETRIES} attempts. "
                f"Progress is saved: launch the download again later to resume.")
        wait = _BLOCK_RETRY_WAIT * attempt
        log(f"Search blocked ({blocked}) with {len(tweets)} tweets received; "
            f"retrying in {wait} seconds ({attempt}/{_BLOCK_RETRIES})...")
        time.sleep(wait)


class _DownloadStats:
    """Cronómetro y contadores de una descarga, para comparar alternativas
    (modo, frecuencia, nº de cuentas...). El tiempo es real e incluye las
    pausas y las esperas de twscrape por rate limit, que son el coste de verdad.

    Al terminar se anotan en la fila end_download del contexto. Si la descarga
    se corta (Stop o error), close() anota una fila interrupted_download con lo
    gastado hasta ahí, y el end_download de la descarga reanudada suma esas
    sesiones. Si se mata el proceso no llega a ejecutarse nada y el tiempo de
    esa sesión se pierde."""

    def __init__(self, output: Path, prefix: str, log_type: str):
        self.output, self.prefix, self.log_type = output, prefix, log_type
        self.start = time.monotonic()
        self.queries = 0
        self.received = 0
        self.ended = False

    def search(self, query: str, n: int, product: str, log=print) -> list[dict]:
        return _search_unblocked(query, n, product, log, counts=self)

    def _seconds(self) -> int:
        return int(time.monotonic() - self.start)

    def end(self, total: int, log) -> None:
        prev_s, prev_q, prev_r, prev_n = context.get_interrupted_sessions(
            self.output, self.prefix, self.log_type)
        elapsed = _fmt_elapsed(prev_s + self._seconds())
        queries, received = prev_q + self.queries, prev_r + self.received
        sessions = prev_n + 1
        log(f"Elapsed {elapsed} — {queries} queries, {received} tweets received, "
            f"{total} unique in range"
            + (f" ({sessions} sessions, {prev_n} interrupted)" if prev_n else ""))
        context.log_end_download(self.output, self.prefix, self.log_type, total,
                                 elapsed=elapsed, queries=queries,
                                 tweets_received=received, sessions=sessions)
        self.ended = True

    def close(self, log) -> None:
        if self.ended or not self.output.exists():
            return
        self.ended = True
        # va en el finally de la descarga: no debe tapar el error que la cortó
        # (tras un Stop, escribir en la consola de Streamlit puede volver a fallar)
        elapsed = _fmt_elapsed(self._seconds())
        try:
            context.log_interrupted_download(self.output, self.prefix, self.log_type,
                                             elapsed, self.queries, self.received)
            log(f"Download interrupted after {elapsed} — {self.queries} queries, "
                f"{self.received} tweets received (saved to the context log)")
        except Exception:
            pass


def _time_operators(a: pd.Timestamp, b: pd.Timestamp, product: str) -> str:
    """Operadores temporales de la query según ventana y product.

    Latest ignora la parte horaria de since:/until: (trunca el until al día),
    así que sus ventanas de menos de un día usan since_time:/until_time: en
    epoch (mecanismo validado por barri en probe_window_size_recall.py). X
    trata el epoch de forma difusa —puede devolver tweets fuera del rango—,
    pero el recorte fino lo hace clean_tweets en local, y el raw lo guarda
    todo. Top respeta el formato con hora y se mantiene tal cual."""
    if product == "Latest" and (b - a) < pd.Timedelta(days=1):
        return f"since_time:{int(a.timestamp())} until_time:{int(b.timestamp())}"
    return f"since:{a:%Y-%m-%d_%H:%M:%S} until:{b:%Y-%m-%d_%H:%M:%S}"


# Memoria del índice denso de Top: cubre exactamente los últimos N días
# naturales (UTC). El día D-N se recupera completo a cualquier hora y el D-(N+1)
# cae a 0 con ventanas horarias (verificado con las baterías "cintora" de
# data/prueba_descarga_2, jul-2026, replicado en dos descargas independientes).
# Más allá solo queda un residuo de lo más viral, accesible con ventanas de
# >= 1 día (~decenas de tweets/día); Latest no tiene acantilado pero en datos
# viejos devuelve un subconjunto de ese residuo.
_TOP_MEMORY_DAYS = 7


def _top_cutoff() -> pd.Timestamp:
    """Primer día natural (UTC) aún dentro del índice denso de Top. El corte
    avanza a las 00:00 UTC, por eso se recalcula en cada ventana."""
    return pd.Timestamp.now(tz="UTC").floor("D") - pd.Timedelta(days=_TOP_MEMORY_DAYS)


# Umbral de aviso de desbordamiento: si una ventana devuelve >= este nº de tweets
# se considera que topó con el techo del buscador y puede estar incompleta. Es un
# umbral fijo porque el techo real de Latest queda por debajo de n (~700-950, y
# variable), así que un criterio >= n casi nunca dispararía. Se usa min(n, ESTE),
# por si se pide n < 500 (ahí topar con n ya es la señal).
_OVERFLOW_WARN = 500


def _overflow_threshold(n: int) -> int:
    return min(n, _OVERFLOW_WARN)


def _record_overflow(path: Path, source: str, since, until, product: str,
                     frequency: str, tweets: int, n: int, log) -> None:
    """Anota un tramo que superó el umbral de desbordamiento (len(tweets) >=
    min(n, _OVERFLOW_WARN)): señal de que topó con el techo del buscador y ese
    rango puede estar incompleto. Se guarda en {prefix}_overflow.csv como log
    (append) para que el usuario re-descargue esos rangos con una frecuencia más
    fina y luego haga merge. No se subdivide nada: la descarga usa el product y
    la frecuencia del formulario."""
    log(f"OVERFLOW: {tweets} tweets in [{since:%Y-%m-%d %H:%M} .. {until:%Y-%m-%d %H:%M}] "
        f"(>= {_overflow_threshold(n)}); range may be incomplete (see {path.name})")
    row = pd.DataFrame([{
        "detected_at": pd.Timestamp.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
        "source": source,
        "since": f"{since:%Y-%m-%d %H:%M:%S}",
        "until": f"{until:%Y-%m-%d %H:%M:%S}",
        "product": product,
        "frequency": frequency,
        "tweets": tweets,
        "n": n,
    }])
    _write_csv(row, path, append=path.exists())


def historical_search(data_path: Path, dataset: str, prefix: str, query: str, since, until,
                       frequency: str, sleep_time: int = 1, n: int = 900, product: str = "Top",
                       log=print) -> Path:
    _log_handler = _start_forwarding_twscrape_logs(log)
    stats = None
    try:
        output = Path(data_path) / dataset
        output.mkdir(parents=True, exist_ok=True)
        stats = _DownloadStats(output, prefix, "search")
        output_file = output / f"{prefix}.csv"
        output_raw_file = output / f"{prefix}_raw.csv"
        overflow_file = output / f"{prefix}_overflow.csv"

        existing_range = context.get_context_search_range(output, prefix)
        original_since, original_until = existing_range if existing_range else (since, until)

        last_date = context.get_context_search(output, prefix)
        append = output_file.exists()
        if last_date is not None:
            since = last_date
            log(f"Resuming from saved context: {since} (original range: {original_since} -> {original_until})")

        sequence = date_sequence(since, until, frequency)

        if product == "Top" and _to_utc_timestamp(since) < _top_cutoff():
            log(f"WARNING: Top's dense index only covers the last {_TOP_MEMORY_DAYS} calendar days "
                f"(UTC); days before {_top_cutoff():%Y-%m-%d} will return only a residue of the most "
                f"viral tweets (or nothing with sub-day windows). Consider Latest or the optimized "
                f"download for old ranges.")

        _pacer = {"first": True}
        overflow_count = 0

        def pace():
            if _pacer["first"]:
                _pacer["first"] = False
            elif sleep_time:
                log(f"Waiting {sleep_time} seconds before the next iteration...")
                time.sleep(sleep_time)

        def slot(a, b):
            nonlocal append, overflow_count
            pace()
            log(f"From {a} to {b}")
            query_date = f"{_grouped(query)} {_time_operators(a, b, product)}"
            log(f"--> Downloading {query_date} (product={product}) ......")
            tweets = stats.search(query_date, n=n, product=product, log=log)
            log(f"Downloaded {len(tweets)} tweets")
            if len(tweets) >= _overflow_threshold(n):
                _record_overflow(overflow_file, query, a, b, product, frequency, len(tweets), n, log)
                overflow_count += 1
            if tweets:
                df = _to_dataframe(tweets)
                df = clean_text(df)
                _write_csv(df, output_raw_file, append)
                df = clean_tweets(df, a, b)
                _write_csv(df, output_file, append)
                append = True

        for i in range(len(sequence) - 1):
            slot(sequence[i], sequence[i + 1])
            context.log_download_tweets(
                output, prefix, sequence[i + 1], original_since, original_until,
                query=query, product=product, frequency=frequency,
            )

        total = 0
        if output_file.exists():
            df = clean_tweets(pd.read_csv(output_file, encoding="utf-8"),
                              original_since, original_until)
            df.to_csv(output_file, index=False, encoding="utf-8")
            total = len(df)
        if overflow_count:
            log(f"WARNING: {overflow_count} interval(s) reached >= {_overflow_threshold(n)} tweets "
                f"and may be incomplete — see {overflow_file.name}; re-download those ranges at a "
                f"finer frequency and merge.")
        stats.end(total, log)

        log("'Historical Search' download completed")
        return output_file
    finally:
        if stats is not None:
            stats.close(log)
        _stop_forwarding_twscrape_logs(_log_handler)


# ── Descarga optimizada ──────────────────────────────────────────────────────
# Elige sola la frecuencia inicial según el periodo pedido (mes, semana o día).
# Las ventanas de >= 1 día van alineadas a medianoche, porque Latest trunca la
# hora del until al día; las intradía usan operadores epoch (_time_operators).
#
# Cuando una ventana desborda (>= _OPT_OVERFLOW) se CONTINÚA en vez de volver a
# bajarla entera (idea de Marcelino Madrigal, oct-2026: al subdividir, casi la
# mitad de lo descargado eran tweets repetidos). Latest entrega a grandes rasgos
# del más nuevo al más antiguo, así que lo recibido cubre [frontera, until) y
# basta pedir [since, frontera) con epoch, que respeta la hora también en
# ventanas largas, hasta que una consulta no desborde. La frontera NO es el
# tweet más antiguo recibido: el orden de Latest no es estricto y entre los
# tweets se cuelan rezagados más antiguos (~5 % en datos recientes, ~19 % en
# viejos), en cualquier posición, incluida la última. Con el mínimo se perdía
# el 94 % en datos densos y con el último tweet el 61 %; con la mediana de las
# fechas de la última página se recupera >= 97 % (pruebas del 17-10-2026 con
# «gobierno lang:es», 9.006 tweets en 3 h). Solo si la frontera no avanza se
# subdivide con la siguiente frecuencia de la escalera, como antes. Desde el
# 20-11-2026 también se continúa si la respuesta llega cortada sin desbordar
# (>= _OPT_CUT_MIN tweets): X puede dejar de paginar antes de su techo.
#
# El producto es SIEMPRE Latest (2026-09-03). Antes la escalera usaba Top en las
# ventanas intradía recientes y añadía una pasada Top de "residuo viral" en las
# ventanas viejas de >= 1 día. Se han quitado las dos: pasados unos días, Top se
# comporta de forma errática y lo que devuelve es basura (tweets fuera de rango
# o irrelevantes) que no compensa ni la cuota gastada ni el ruido en el raw.
# Top sigue disponible en las descargas manuales, donde lo elige el usuario.

_OPT_LADDER = ["1 month", "1 week", "1 day", "6 hour", "3 hour", "1 hour", "30 min"]
_OPT_OVERFLOW = 500
# Respuesta cortada (20-11-2026): X puede dejar de paginar mucho antes de su
# techo sin dar error. En el debate cara a cara, [00:00, 22:04) devolvió 441
# tweets, todos de 22:01-22:04, y como 441 < 500 se dio el día por completo:
# se perdió entera la hora de las 21h (~20.000 tweets en otro dataset). Por
# eso, aunque no desborde, si llegan >= _OPT_CUT_MIN tweets (5 páginas) se
# sigue pidiendo [since, frontera); la ventana solo se da por completa cuando
# una consulta trae menos de eso. Cuesta una consulta más por ventana con
# 100-499 tweets, que en una ventana completa vuelve casi vacía.
_OPT_CUT_MIN = 100


def _initial_frequency(since, until) -> str:
    """Ventanas anchas (18-10-2026): con la continuación, una ventana que
    desborda se completa desde la frontera sin repetir nada, así que trocear
    de antemano solo añade consultas en los tramos tranquilos. Antes: hasta
    1 mes -> día; hasta 6 meses -> semana; más -> mes."""
    days = (_to_utc_timestamp(until) - _to_utc_timestamp(since)).total_seconds() / 86400
    if days < 7:
        return "1 day"
    if days < 31:
        return "1 week"
    return "1 month"


_PAGE_SIZE = 20  # tweets por página de SearchTimeline


def _continuation_frontier(tweets: list[dict], a: pd.Timestamp, b: pd.Timestamp):
    """Hasta dónde llega sin huecos lo recibido de una ventana desbordada [a, b):
    la mediana de las fechas de la última página dentro de rango, en orden de
    llegada. Se descartan los tweets fuera de [a, b) que cuela el epoch y la
    mediana ignora los rezagados sueltos (ver cabecera de la sección). None si
    no hay ningún tweet dentro de rango."""
    dates = pd.to_datetime(pd.Series([t.get("date") for t in tweets]), utc=True, errors="coerce")
    dates = dates[(dates >= a) & (dates < b)]
    if dates.empty:
        return None
    return dates.iloc[-_PAGE_SIZE:].median()


def _optimized_window(a: pd.Timestamp, b: pd.Timestamp, level: int, fetch, threshold: int,
                      record) -> int:
    """Descarga [a, b) a la frecuencia _OPT_LADDER[level] continuando por la
    frontera mientras desborde o llegue cortada (>= _OPT_CUT_MIN sin desbordar
    y sin alcanzar el inicio). fetch(a, b, freq) descarga y guarda una
    ventana y devuelve sus tweets; record(a, b, freq, ntweets, action) anota
    cada continuación. Devuelve el nº de consultas continuadas."""
    overflows = 0
    freq = _OPT_LADDER[level]
    while True:
        tweets = fetch(a, b, freq)
        short = len(tweets) < threshold
        if short and len(tweets) < _OPT_CUT_MIN:
            return overflows
        frontier = _continuation_frontier(tweets, a, b)
        if frontier is None or frontier <= a:
            if not short:
                overflows += 1
                record(a, b, freq, len(tweets), "overflow (window start reached, complete)")
            return overflows
        # el epoch va en segundos: se redondea hacia arriba para no dejar fuera
        # el segundo de la frontera (el solape se deduplica al final)
        rest = frontier.ceil("s") + pd.Timedelta(seconds=1)
        if short:
            # X puede cortar la paginación antes de su techo (ver _OPT_CUT_MIN):
            # se pide el resto; si de verdad estaba completa, vendrá casi vacío
            if rest >= b:
                return overflows
            overflows += 1
            record(a, b, freq, len(tweets), f"cut short -> continue until {rest:%Y-%m-%d %H:%M:%S}")
            b = rest
            continue
        overflows += 1
        if rest < b:
            record(a, b, freq, len(tweets), f"overflow -> continue until {rest:%Y-%m-%d %H:%M:%S}")
            b = rest
            continue
        if level + 1 < len(_OPT_LADDER):
            finer = _OPT_LADDER[level + 1]
            record(a, b, freq, len(tweets), f"overflow, no progress -> retry at {finer}")
            sub = date_sequence(a, b, finer)
            for j in range(len(sub) - 1):
                overflows += _optimized_window(sub[j], sub[j + 1], level + 1, fetch, threshold, record)
        else:
            record(a, b, freq, len(tweets), "overflow (min frequency reached)")
        return overflows


def _optimized_operators(a: pd.Timestamp, b: pd.Timestamp) -> str:
    """Operadores temporales del modo optimizado: los de _time_operators para
    las ventanas alineadas a medianoche y epoch en cuanto a o b tienen hora
    (las continuaciones), porque since:/until: truncaría el until al día."""
    if a == a.floor("D") and b == b.floor("D"):
        return _time_operators(a, b, "Latest")
    return f"since_time:{int(a.timestamp())} until_time:{int(b.timestamp())}"


def _record_overflow_opt(path: Path, source: str, since, until, product: str,
                         frequency: str, tweets: int, n: int, action: str, log) -> None:
    log(f"OVERFLOW: {tweets} tweets in [{since:%Y-%m-%d %H:%M} .. {until:%Y-%m-%d %H:%M}] "
        f"({action}; see {path.name})")
    row = pd.DataFrame([{
        "detected_at": pd.Timestamp.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
        "source": source,
        "since": f"{since:%Y-%m-%d %H:%M:%S}",
        "until": f"{until:%Y-%m-%d %H:%M:%S}",
        "product": product,
        "frequency": frequency,
        "tweets": tweets,
        "n": n,
        "action": action,
    }])
    _write_csv(row, path, append=path.exists())


def optimized_search(data_path: Path, dataset: str, prefix: str, query: str, since, until,
                     sleep_time: int = 1, n: int = 900, log=print) -> Path:
    _log_handler = _start_forwarding_twscrape_logs(log)
    stats = None
    try:
        output = Path(data_path) / dataset
        output.mkdir(parents=True, exist_ok=True)
        stats = _DownloadStats(output, prefix, "search")
        output_file = output / f"{prefix}.csv"
        output_raw_file = output / f"{prefix}_raw.csv"
        overflow_file = output / f"{prefix}_overflow.csv"

        existing_range = context.get_context_search_range(output, prefix)
        original_since, original_until = existing_range if existing_range else (since, until)

        last_date = context.get_context_search(output, prefix)
        append = output_file.exists()
        if last_date is not None:
            since = last_date
            log(f"Resuming from saved context: {since} (original range: {original_since} -> {original_until})")

        frequency = _initial_frequency(original_since, original_until)
        level0 = _OPT_LADDER.index(frequency)
        threshold = min(n, _OPT_OVERFLOW)
        # ventanas Latest alineadas a frontera de día; el final se recorta luego
        start = _to_utc_timestamp(since).floor("D")
        end = _to_utc_timestamp(until).ceil("D")
        log(f"Optimized download: full period {pd.Timestamp(original_since):%Y-%m-%d %H:%M} -> "
            f"{pd.Timestamp(original_until):%Y-%m-%d %H:%M}, starting at Latest / {frequency} "
            f"(overflow threshold {threshold})")

        _pacer = {"first": True}
        overflow_count = 0

        def pace():
            if _pacer["first"]:
                _pacer["first"] = False
            elif sleep_time:
                log(f"Waiting {sleep_time} seconds before the next iteration...")
                time.sleep(sleep_time)

        def store(tweets, a, b):
            nonlocal append
            df = _to_dataframe(tweets)
            df = clean_text(df)
            _write_csv(df, output_raw_file, output_raw_file.exists())
            df = clean_tweets(df, a, b)
            if len(df):
                _write_csv(df, output_file, append)
                append = True

        def fetch(a, b, freq):
            pace()
            query_date = f"{_grouped(query)} {_optimized_operators(a, b)}"
            log(f"--> Downloading {query_date} (product=Latest, frequency={freq}) ......")
            tweets = stats.search(query_date, n=n, product="Latest", log=log)
            log(f"Downloaded {len(tweets)} tweets")
            if tweets:
                store(tweets, a, b)
            return tweets

        def record(a, b, freq, ntweets, action):
            _record_overflow_opt(overflow_file, query, a, b, "Latest", freq, ntweets, n, action, log)

        sequence = date_sequence(start, end, frequency)
        for i in range(len(sequence) - 1):
            overflow_count += _optimized_window(sequence[i], sequence[i + 1], level0, fetch,
                                                threshold, record)
            context.log_download_tweets(
                output, prefix, sequence[i + 1], original_since, original_until,
                query=query, product="Optimized", frequency="auto",
            )

        total = 0
        if output_file.exists():
            df = clean_tweets(pd.read_csv(output_file, encoding="utf-8"),
                              original_since, original_until)
            df.to_csv(output_file, index=False, encoding="utf-8")
            total = len(df)
        if overflow_count:
            log(f"{overflow_count} query(ies) overflowed and were continued from their "
                f"frontier — see {overflow_file.name} for every range change.")
        stats.end(total, log)

        log("'Optimized Search' download completed")
        return output_file
    finally:
        if stats is not None:
            stats.close(log)
        _stop_forwarding_twscrape_logs(_log_handler)


def historical_timeline(data_path: Path, dataset: str, prefix: str, list_users: list[str],
                         since, until, frequency: str, sleep_time: int = 1, n: int = 900,
                         product: str = "Top", log=print) -> Path:
    _log_handler = _start_forwarding_twscrape_logs(log)
    stats = None
    try:
        output = Path(data_path) / dataset
        output.mkdir(parents=True, exist_ok=True)
        stats = _DownloadStats(output, prefix, "users")
        output_file = output / f"{prefix}.csv"
        output_raw_file = output / f"{prefix}_raw.csv"
        overflow_file = output / f"{prefix}_overflow.csv"

        existing_range = context.get_context_user_range(output, prefix)
        original_since, original_until = existing_range if existing_range else (since, until)

        ctx = context.get_context_user(output, prefix)
        append = output_file.exists()

        if product == "Top" and _to_utc_timestamp(since) < _top_cutoff():
            log(f"WARNING: Top's dense index only covers the last {_TOP_MEMORY_DAYS} calendar days "
                f"(UTC); days before {_top_cutoff():%Y-%m-%d} will return only a residue of the most "
                f"viral tweets (or nothing with sub-day windows). Consider Latest or the optimized "
                f"download for old ranges.")

        _pacer = {"first": True}
        overflow_count = 0

        def pace():
            if _pacer["first"]:
                _pacer["first"] = False
            elif sleep_time:
                log(f"Waiting {sleep_time} seconds before the next iteration...")
                time.sleep(sleep_time)

        for order, user in enumerate(list_users):
            since_partial = _to_utc_timestamp(since)
            if ctx is not None:
                row = ctx[ctx["username"] == user]
                if not row.empty:
                    since_partial = _to_utc_timestamp(row["last_date"].iloc[0])
                    log(f"Resuming @{user} from saved context: {since_partial} (original range: {original_since} -> {original_until})")

            log(f"--> download user {user}")
            sequence = date_sequence(since_partial, until, frequency)

            def slot(a, b, _user=user):
                nonlocal append, overflow_count
                pace()
                log(f"From {a} to {b}")
                query_date = f"from:{_user} {_time_operators(a, b, product)}"
                log(f"--> Downloading {query_date} (product={product}) ......")
                tweets = stats.search(query_date, n=n, product=product, log=log)
                log(f"Downloaded {len(tweets)} tweets")
                if len(tweets) >= _overflow_threshold(n):
                    _record_overflow(overflow_file, f"from:{_user}", a, b, product, frequency, len(tweets), n, log)
                    overflow_count += 1
                if tweets:
                    df = _to_dataframe(tweets)
                    df = df[df["username"].str.lower() == _user.lower()]
                    df = clean_text(df)
                    _write_csv(df, output_raw_file, append)
                    df = clean_tweets(df, a, b)
                    _write_csv(df, output_file, append)
                    append = True

            for i in range(len(sequence) - 1):
                slot(sequence[i], sequence[i + 1])
                context.log_download_users(
                    output, prefix, sequence[i + 1], order, user, original_since, original_until,
                    product=product, frequency=frequency,
                )

        total = 0
        if output_file.exists():
            df = clean_tweets(pd.read_csv(output_file, encoding="utf-8"),
                              original_since, original_until)
            df.to_csv(output_file, index=False, encoding="utf-8")
            total = len(df)
        if overflow_count:
            log(f"WARNING: {overflow_count} interval(s) reached >= {_overflow_threshold(n)} tweets "
                f"and may be incomplete — see {overflow_file.name}; re-download those ranges at a "
                f"finer frequency and merge.")
        stats.end(total, log)

        log("'Historical Timeline' download completed")
        return output_file
    finally:
        if stats is not None:
            stats.close(log)
        _stop_forwarding_twscrape_logs(_log_handler)


def optimized_timeline(data_path: Path, dataset: str, prefix: str, list_users: list[str],
                       since, until, sleep_time: int = 1, n: int = 900, log=print) -> Path:
    """Descarga optimizada de timelines: mismo criterio que optimized_search
    (frecuencia inicial según el periodo, siempre Latest —ventanas de >= 1 día
    alineadas a medianoche y epoch en las intradía—, continuación desde la
    frontera al desbordar), aplicado usuario a usuario con consultas from:{user}."""
    _log_handler = _start_forwarding_twscrape_logs(log)
    stats = None
    try:
        output = Path(data_path) / dataset
        output.mkdir(parents=True, exist_ok=True)
        stats = _DownloadStats(output, prefix, "users")
        output_file = output / f"{prefix}.csv"
        output_raw_file = output / f"{prefix}_raw.csv"
        overflow_file = output / f"{prefix}_overflow.csv"

        existing_range = context.get_context_user_range(output, prefix)
        original_since, original_until = existing_range if existing_range else (since, until)

        ctx = context.get_context_user(output, prefix)
        append = output_file.exists()

        frequency = _initial_frequency(original_since, original_until)
        level0 = _OPT_LADDER.index(frequency)
        threshold = min(n, _OPT_OVERFLOW)
        log(f"Optimized download: full period {pd.Timestamp(original_since):%Y-%m-%d %H:%M} -> "
            f"{pd.Timestamp(original_until):%Y-%m-%d %H:%M}, starting at Latest / {frequency} "
            f"(overflow threshold {threshold})")

        _pacer = {"first": True}
        overflow_count = 0

        def pace():
            if _pacer["first"]:
                _pacer["first"] = False
            elif sleep_time:
                log(f"Waiting {sleep_time} seconds before the next iteration...")
                time.sleep(sleep_time)

        def store(tweets, a, b, _user):
            nonlocal append
            df = _to_dataframe(tweets)
            df = df[df["username"].str.lower() == _user.lower()]
            df = clean_text(df)
            _write_csv(df, output_raw_file, output_raw_file.exists())
            df = clean_tweets(df, a, b)
            if len(df):
                _write_csv(df, output_file, append)
                append = True

        def fetcher(_user):
            def fetch(a, b, freq):
                pace()
                query_date = f"from:{_user} {_optimized_operators(a, b)}"
                log(f"--> Downloading {query_date} (product=Latest, frequency={freq}) ......")
                tweets = stats.search(query_date, n=n, product="Latest", log=log)
                log(f"Downloaded {len(tweets)} tweets")
                if tweets:
                    store(tweets, a, b, _user)
                return tweets
            return fetch

        def recorder(_user):
            def record(a, b, freq, ntweets, action):
                _record_overflow_opt(overflow_file, f"from:{_user}", a, b, "Latest", freq,
                                     ntweets, n, action, log)
            return record

        for order, user in enumerate(list_users):
            since_partial = _to_utc_timestamp(since)
            if ctx is not None:
                row = ctx[ctx["username"] == user]
                if not row.empty:
                    since_partial = _to_utc_timestamp(row["last_date"].iloc[0])
                    log(f"Resuming @{user} from saved context: {since_partial} "
                        f"(original range: {original_since} -> {original_until})")

            log(f"--> download user {user}")
            # ventanas Latest alineadas a frontera de día; el final se recorta luego
            sequence = date_sequence(since_partial.floor("D"), _to_utc_timestamp(until).ceil("D"), frequency)
            for i in range(len(sequence) - 1):
                overflow_count += _optimized_window(sequence[i], sequence[i + 1], level0,
                                                    fetcher(user), threshold, recorder(user))
                context.log_download_users(
                    output, prefix, sequence[i + 1], order, user, original_since, original_until,
                    product="Optimized", frequency="auto",
                )

        total = 0
        if output_file.exists():
            df = clean_tweets(pd.read_csv(output_file, encoding="utf-8"),
                              original_since, original_until)
            df.to_csv(output_file, index=False, encoding="utf-8")
            total = len(df)
        if overflow_count:
            log(f"{overflow_count} query(ies) overflowed and were continued from their "
                f"frontier — see {overflow_file.name} for every range change.")
        stats.end(total, log)

        log("'Optimized Timeline' download completed")
        return output_file
    finally:
        if stats is not None:
            stats.close(log)
        _stop_forwarding_twscrape_logs(_log_handler)


def get_retweets(data_path: Path, dataset: str, prefix: str, min_rts: int = 1,
                  sleep_time: float = 1, n: int = 10000, retries: int = 4,
                  retry_wait: int = 300, page_pause: float = 0.5, source: str = "tweets",
                  log=print) -> Path:
    """Retuiteadores de los tweets de {prefix}.csv -> {prefix}_RTs.csv. Con
    source = replies / quotes (14-11-2026) parte de las
    respuestas o citas descargadas, {prefix}_{source}.csv ->
    {prefix}_{source}_RTs.csv, con su propio cursor de reanudación."""
    _log_handler = _start_forwarding_twscrape_logs(log)
    try:
        output = Path(data_path) / dataset
        stem = prefix if source == "tweets" else f"{prefix}_{source}"
        file_in = output / f"{stem}.csv"
        output_file = output / f"{stem}_RTs.csv"

        tweets = pd.read_csv(file_in, encoding="utf-8")
        tweets = tweets[tweets["retweet_count"] >= min_rts]
        tweets["tweet_id"] = tweets["url"].str.extract(r"(\d+)$")
        tweets = tweets.dropna(subset=["id"]).sort_values("tweet_id")

        last_tweet_id = context.get_context_RTs(output, prefix, source)
        append = output_file.exists()
        last_tweet_id = int(last_tweet_id) if last_tweet_id else 0

        tweet_ids = tweets["tweet_id"].tolist()
        tweet_urls = tweets["url"].tolist()

        for i, tweet_id in enumerate(tweet_ids):
            if int(tweet_id) <= last_tweet_id:
                continue

            log(f"Download RTs from {tweet_urls[i]} {i + 1}/{len(tweet_ids)}")
            # bloqueo de Cloudflare/X: se reintenta el mismo tweet con esperas
            # crecientes y, si persiste, se para sin avanzar el cursor
            for attempt in range(1, retries + 1):
                try:
                    users = run_async(scraping.get_retweeters(tweet_id, n=n, page_pause=page_pause))
                    break
                except RuntimeError as e:
                    if attempt == retries:
                        raise RuntimeError(
                            f"{tweet_urls[i]}: {e} after {retries} attempts; stopped at "
                            f"{i + 1}/{len(tweet_ids)}. Progress saved in {output_file.name}: "
                            f"launch it again later to resume."
                        )
                    wait = retry_wait * attempt
                    log(f"{e}; retrying in {wait} seconds ({attempt}/{retries})...")
                    time.sleep(wait)
            log(f"Downloaded {len(users)} retweeters")
            if users:
                df = pd.DataFrame(users)
                df["user_retweeted"] = tweet_urls[i].split("/")[-3]
                df["url_rt"] = tweet_urls[i]
                df = df.rename(columns={"id": "user_id", "displayname": "user_displayname"})
                df = df[[
                    "username", "user_retweeted", "user_id", "user_displayname",
                    "followers_count", "friends_count", "statuses_count", "favourites_count",
                    "listed_count", "location", "created_at", "user_verified",
                    "is_blue_verified", "verified_type", "url_rt",
                ]]
                _write_csv(df, output_file, append)
                append = True

            context.put_context_RTs(output, prefix, tweet_id, source)
            if i < len(tweet_ids) - 1:
                log(f"Waiting {sleep_time} seconds before the next iteration...")
                time.sleep(sleep_time)

        log("'Retweets' download completed")
        return output_file
    finally:
        _stop_forwarding_twscrape_logs(_log_handler)


def get_replies(data_path: Path, dataset: str, prefix: str, min_replies: int = 1,
                 last_days: int = 4, sleep_time: int = 1, n: int = 900,
                 log=print) -> Path:
    """Respuestas de cada tweet vía el buscador (conversation_id:{id}
    filter:replies) con el criterio de la descarga optimizada (13-11-2026):
    siempre Latest y UNA sola ventana [fecha del tweet, + last_days) en epoch,
    continuando desde la frontera mientras desborde (_optimized_window). La
    mayoría de las conversaciones caben en una consulta; antes se troceaba con
    la Frequency del formulario (casi todas las ventanas vacías) y con Top,
    que fuera de sus 7 días de memoria es errático. Desde el 14-11-2026 es la
    ÚNICA descarga de comentarios (antes get_replies_advanced; la antigua
    get_replies con tweet_replies de twscrape se eliminó) y su salida es
    {prefix}_replies.csv.

    Falsos positivos (18-11-2026): el buscador cuela tweets que solo mencionan
    al autor y no están en la conversación. Se queda lo que tiene
    conversation_id_str == id del tweet, así que las respuestas a respuestas
    (los hilos) se conservan."""
    return _search_per_tweet(
        data_path, dataset, prefix, kind="replies", count_col="reply_count",
        min_count=min_replies, query=lambda tid: f"conversation_id:{tid} filter:replies",
        belongs=lambda df: _id_text(df["conversation_id_str"]),
        link_col="url_replied", noun="replies", title="Comments",
        last_days=last_days, sleep_time=sleep_time, n=n, log=log)


def get_quotes(data_path: Path, dataset: str, prefix: str, min_quotes: int = 1,
               last_days: int = 4, sleep_time: int = 1, n: int = 900, log=print) -> Path:
    """Citas de cada tweet (14-11-2026) vía el buscador (quoted_tweet_id:{id}),
    con el mismo criterio que get_replies. Salida {prefix}_quotes.csv
    con url_quoted = url del tweet citado.

    Falsos positivos (18-11-2026): se descarta lo que no cita ese tweet
    (quoted_tweet_url de otro tweet o vacío, como otros tweets del autor)."""
    return _search_per_tweet(
        data_path, dataset, prefix, kind="quotes", count_col="quote_count",
        min_count=min_quotes, query=lambda tid: f"quoted_tweet_id:{tid}",
        belongs=lambda df: _status_id(df["quoted_tweet_url"]),
        link_col="url_quoted", noun="quotes", title="Quotes",
        last_days=last_days, sleep_time=sleep_time, n=n, log=log)


def _status_id(urls: pd.Series) -> pd.Series:
    """Id del tweet al final de su url (…/status/{id}), como texto."""
    return urls.astype(str).str.extract(r"/status/(\d+)")[0]


def _id_text(ids: pd.Series) -> pd.Series:
    """Ids como texto sin el '.0' que deja un CSV releído como float."""
    return ids.astype(str).str.replace(r"\.0$", "", regex=True)


def _write_per_tweet_summary(tweets: pd.DataFrame, found: pd.DataFrame, kind: str,
                             count_col: str, link_col: str, path: Path) -> None:
    """Una fila por tweet de origen buscado (18-11-2026, spec de la autora)
    con lo descargado frente al contador de X que trae {prefix}.csv.

    replies: replies_direct (responden al propio tweet), replies_total (toda
    la conversación, hilos incluidos), pct_direct = direct / reply_count y
    pct_total = total / reply_count. El reply_count de X se parece al total de
    la conversación, no a las directas (jordi_wild: 17.127 de contador, 16.203
    en total y 9.380 directas), así que pct_total es el que dice cuánto se ha
    descargado. Los porcentajes pueden pasar del 100 % si el contador se tomó
    antes de que llegaran más respuestas.
    quotes: quotes_downloaded y pct_downloaded = downloaded / quote_count.

    Los tweets sin nada descargado salen con 0, para ver qué falta."""
    src = _status_id(found[link_col]) if len(found) else pd.Series(dtype=str)
    out = tweets[["url", "date", "username", count_col, "tweet_id"]].copy()
    out[count_col] = pd.to_numeric(out[count_col], errors="coerce").fillna(0).astype(int)

    def per_tweet(mask) -> pd.Series:
        return out["tweet_id"].map(src[mask].value_counts()).fillna(0).astype(int)

    if kind == "replies":
        direct = (_id_text(found["in_reply_to_tweet_id_str"]) == src) if len(found) \
            else pd.Series(dtype=bool)
        out["replies_direct"] = per_tweet(direct)
        out["replies_total"] = per_tweet(src.notna())
        got, pct = "replies_direct", "pct_direct"
    else:
        out["quotes_downloaded"] = per_tweet(src.notna())
        got, pct = "quotes_downloaded", "pct_downloaded"
    counter = out[count_col].where(out[count_col] > 0)
    out[pct] = (100 * out[got] / counter).round(1)
    if kind == "replies":
        out["pct_total"] = (100 * out["replies_total"] / counter).round(1)
    out.drop(columns="tweet_id").to_csv(path, index=False, encoding="utf-8")


def _search_per_tweet(data_path: Path, dataset: str, prefix: str, kind: str, count_col: str,
                      min_count: int, query, belongs, link_col: str, noun: str, title: str,
                      last_days: int, sleep_time: int, n: int, log) -> Path:
    """Para cada tweet de {prefix}.csv con count_col >= min_count, busca
    query(tweet_id) con Latest en [fecha del tweet, + last_days) continuando
    desde la frontera, y guarda en {prefix}_{kind}.csv cada resultado con la
    url del tweet de origen en link_col. Reanuda por tweet_id. El propio
    tweet de origen nunca entra en el fichero (14-11-2026): si el buscador lo
    devuelve, al sacar después los RTs de comentarios/citas se mezclarían los
    del tweet original.

    belongs(df) da, para cada resultado, el id del tweet al que pertenece
    (conversación o tweet citado); los que no coinciden con el de origen son
    falsos positivos del buscador y no pasan al fichero, aunque sí quedan en
    {prefix}_{kind}_raw.csv para poder revisarlos (18-11-2026)."""
    _log_handler = _start_forwarding_twscrape_logs(log)
    try:
        output = Path(data_path) / dataset
        file_in = output / f"{prefix}.csv"
        output_file = output / f"{prefix}_{kind}.csv"
        output_raw_file = output / f"{prefix}_{kind}_raw.csv"
        overflow_file = output / f"{prefix}_{kind}_overflow.csv"

        tweets = pd.read_csv(file_in, encoding="utf-8")
        tweets = tweets[tweets[count_col] >= min_count]
        tweets["tweet_id"] = tweets["url"].str.extract(r"(\d+)$")
        tweets = tweets.sort_values("tweet_id")

        last_tweet_id = context.get_context_replies(output, prefix, kind=kind)
        append = output_file.exists()
        last_tweet_id = int(last_tweet_id) if last_tweet_id else 0

        tweet_ids = tweets["tweet_id"].tolist()
        tweet_urls = tweets["url"].tolist()
        tweet_dates = tweets["date"].tolist()

        threshold = min(n, _OPT_OVERFLOW)
        start_time = time.monotonic()
        counts = {"false_positives": 0}
        counter = SimpleNamespace(queries=0, received=0)
        _pacer = {"first": True}
        overflow_count = 0

        def pace():
            if _pacer["first"]:
                _pacer["first"] = False
            elif sleep_time:
                log(f"Waiting {sleep_time} seconds before the next iteration...")
                time.sleep(sleep_time)

        def fetcher(_tid, _url):
            def fetch(a, b, freq):
                nonlocal append
                pace()
                query_date = f"{query(_tid)} {_optimized_operators(a, b)}"
                log(f"--> Downloading {query_date} (product=Latest) ......")
                replies = _search_unblocked(query_date, n, "Latest", log, counter)
                log(f"Downloaded {len(replies)} {noun}")
                if replies:
                    df = _to_dataframe(replies)
                    df[link_col] = _url
                    df = df[_status_id(df["url"]) != str(_tid)]
                    if df.empty:
                        return replies
                    df = clean_text(df)
                    _write_csv(df, output_raw_file, output_raw_file.exists())
                    fp = belongs(df) != str(_tid)
                    if fp.any():
                        counts["false_positives"] += int(fp.sum())
                        log(f"Discarded {int(fp.sum())} false positive(s) not in {_url}")
                        df = df[~fp]
                    df = clean_tweets(df, a, b)
                    if len(df):
                        _write_csv(df, output_file, append)
                        append = True
                return replies
            return fetch

        def recorder(_url):
            def record(a, b, freq, ntweets, action):
                _record_overflow_opt(overflow_file, _url, a, b, "Latest", freq, ntweets, n,
                                     action, log)
            return record

        for i, tweet_id in enumerate(tweet_ids):
            if int(tweet_id) <= last_tweet_id:
                continue

            log(f"Download {noun} from {tweet_urls[i]} {i + 1}/{len(tweet_ids)}")
            since_t = _to_utc_timestamp(tweet_dates[i]).floor("s")
            # no se pide el futuro: en tweets recientes la ventana acaba ahora
            until_t = min(since_t + pd.Timedelta(days=last_days),
                          pd.Timestamp.now(tz="UTC").ceil("s"))
            if until_t > since_t:
                # el nivel solo decide a qué escalón se baja si la frontera no avanza
                level = _OPT_LADDER.index(_initial_frequency(since_t, until_t))
                overflow_count += _optimized_window(since_t, until_t, level,
                                                    fetcher(tweet_id, tweet_urls[i]), threshold,
                                                    recorder(tweet_urls[i]))
            context.put_context_replies(output, prefix, tweet_id, kind=kind)

        # el solape de 1 s de las continuaciones y las reanudaciones a mitad de
        # un tweet dejan repetidos
        total = 0
        df = pd.DataFrame(columns=["url", link_col, "in_reply_to_tweet_id_str"])
        if output_file.exists():
            # como texto: releído con tipos, las columnas de ids con huecos
            # (in_reply_to_*) pasaban a float y se reescribían como 2.12e+18
            df = pd.read_csv(output_file, encoding="utf-8",
                             dtype=str).drop_duplicates(subset="url")
            # también limpia ficheros de descargas anteriores a estos filtros
            if link_col in df.columns:
                df = df[_status_id(df["url"]) != _status_id(df[link_col])]
                fp = belongs(df) != _status_id(df[link_col])
                if fp.any():
                    counts["false_positives"] += int(fp.sum())
                    df = df[~fp]
            df.to_csv(output_file, index=False, encoding="utf-8")
            total = len(df)
        summary_file = output / f"{prefix}_{kind}_summary.csv"
        _write_per_tweet_summary(tweets, df, kind, count_col, link_col, summary_file)
        log(f"Per-tweet summary saved in {summary_file.name}")
        if overflow_count:
            log(f"{overflow_count} query(ies) overflowed and were continued from their "
                f"frontier — see {overflow_file.name} for every range change.")
        log(f"Elapsed {_fmt_elapsed(int(time.monotonic() - start_time))} — {counter.queries} "
            f"queries, {counter.received} {noun} received, {counts['false_positives']} "
            f"false positives discarded, {total} unique in the file")
        log(f"'{title}' download completed")
        return output_file
    finally:
        _stop_forwarding_twscrape_logs(_log_handler)


# ── About (x.com/{user}/about) ───────────────────────────────────────────────

ABOUT_FILE_COLS = [
    "user_id", "username", "about_account_based_in", "about_location_accurate",
    "about_created_country_accurate", "about_source", "about_affiliate_username",
    "about_username_changes", "about_username_last_changed", "about_identity_verified",
    "about_verified_since", "about_status", "about_checked_at",
]


def get_about(data_path: Path, dataset: str, prefix: str, sleep_time: float = 1,
              retries: int = 3, retry_wait: int = 60, list_users: list[str] | None = None,
              log=print) -> Path:
    """Descarga la página "About this account" de cada autor de {prefix}.csv en
    {prefix}_about.csv (una fila por usuario, en orden de user_id).

    Con list_users (24-10-2026) los usuarios son esa lista de usernames, en su
    orden, en vez de los autores de {prefix}.csv, que no hace falta que exista:
    {prefix} solo da nombre a la salida. El user_id sale de la respuesta de X
    (vacío si la cuenta no existe) y no hay comprobación de renamed, porque no
    hay un user_id previo con el que comparar. Se reanuda saltando los usernames
    (sin distinguir mayúsculas) que ya están en la salida, sin cursor.

    Solo autores de los tweets originales: se probó también con los retuiteadores
    (2-10-2026) y se quitó por coste: una petición por usuario y ~50 por cuenta
    cada 15 min hacen que los ~40.000 retuiteadores de un dataset mediano lleven
    ~35 h con 5 cuentas.

    Reanudación: el cursor (último user_id procesado) va en {prefix}_about_context.csv
    como en RTs/replies, y además se saltan los user_id que ya están en la salida, así
    que tras una descarga nueva solo se piden los autores nuevos. Si X no responde
    (petición abortada por twscrape) se reintenta el mismo usuario; si sigue sin
    responder se para SIN avanzar el cursor, para no anotar cuentas como not_found
    por error.

    sleep_time espacia las peticiones. Sin pausa, al liberarse las cuentas salían
    ~250 peticiones en ráfaga desde la misma IP y Cloudflare respondía 429 (bloqueo
    por IP, que no se arregla rotando cuentas). El ritmo total lo marca el límite de
    X (~50 por cuenta cada 15 min): medido ~790 usuarios/h con 4-5 cuentas tanto
    con 4 s como con 1 s, y con 1 s sin ningún 429."""
    from datetime import datetime, timezone

    from twscrape import API
    from config import ACCOUNTS_DB

    _log_handler = _start_forwarding_twscrape_logs(log)
    try:
        output = Path(data_path) / dataset
        file_in = output / f"{prefix}.csv"
        output_file = output / f"{prefix}_about.csv"

        previous = (pd.read_csv(output_file, encoding="utf-8", dtype={"user_id": str},
                                usecols=["user_id", "username"])
                    if output_file.exists() else pd.DataFrame(columns=["user_id", "username"]))
        if list_users is not None:
            unique = {}
            for u in (u.strip().lstrip("@") for u in list_users):
                if u:
                    unique.setdefault(u.lower(), u)
            users = pd.DataFrame({"user_id": None, "username": list(unique.values())})
            done = set(previous["username"].dropna().str.lower())
            pending = users[~users["username"].str.lower().isin(done)]
            log(f"Users in the list: {len(users)} — already downloaded: {len(users) - len(pending)} "
                f"— to download: {len(pending)}")
        else:
            tweets = pd.read_csv(file_in, encoding="utf-8", dtype={"user_id": str},
                                 usecols=["user_id", "username"])
            users = (tweets.dropna()
                           .drop_duplicates(subset="user_id", keep="last")
                           .assign(_uid=lambda d: d["user_id"].astype(int))
                           .sort_values("_uid"))
            done = set(previous["user_id"])
            last_user_id = context.get_context_about(output, prefix)
            pending = users[~users["user_id"].isin(done)]
            log(f"Authors in {file_in.name}: {len(users)} — already downloaded: {len(users) - len(pending)} "
                f"— to download: {len(pending)}"
                + (f" (resuming after user_id {last_user_id})" if last_user_id else ""))

        api = API(ACCOUNTS_DB)
        append = output_file.exists()
        for i, (user_id, username) in enumerate(pending[["user_id", "username"]].itertuples(index=False), 1):
            for attempt in range(1, retries + 1):
                try:
                    about = run_async(scraping.user_about(username, api=api))
                    break
                except RuntimeError as e:
                    if attempt == retries:
                        raise RuntimeError(
                            f"@{username}: {e} after {retries} attempts; stopped at {i}/{len(pending)}. "
                            f"Progress saved in {output_file.name}: launch it again later to resume."
                        )
                    log(f"@{username}: {e}; retrying in {retry_wait} seconds ({attempt}/{retries})...")
                    time.sleep(retry_wait)

            row = {**about, "user_id": user_id or about.get("user_id"), "username": username,
                   "about_checked_at": str(datetime.now(timezone.utc).replace(microsecond=0))}
            # si la cuenta cambió de nombre, el screen_name puede ser ya de otra cuenta
            if user_id and about["about_status"] == "ok" and about["user_id"] != user_id:
                row = {"user_id": user_id, "username": username, "about_status": "renamed",
                       "about_checked_at": row["about_checked_at"]}
            _write_csv(pd.DataFrame([row]).reindex(columns=ABOUT_FILE_COLS), output_file, append)
            append = True
            if user_id:
                context.put_context_about(output, prefix, user_id)
            if i % 25 == 0 or i == len(pending):
                log(f"Downloaded about of {i}/{len(pending)} users")
            if i < len(pending):
                time.sleep(sleep_time)

        if output_file.exists():
            status = pd.read_csv(output_file, encoding="utf-8")["about_status"].value_counts().to_dict()
            log("About status: " + ", ".join(f"{k}={v}" for k, v in status.items()))
        log("'About' download completed")
        return output_file
    finally:
        _stop_forwarding_twscrape_logs(_log_handler)
