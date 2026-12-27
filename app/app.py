"""Interfaz de t-hoarder-twscrape. Settings>New Account y Download>Search ya están conectados a scripts reales."""

import faulthandler
import sys
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as st_components

REPO_ROOT = Path(__file__).resolve().parent.parent

# Si Python muere por un error fatal (crash nativo, sin traceback normal), deja la
# pila de todos los hilos en t-hoarder_streamlit_fatal.log: la consola donde se
# lanzó la app puede no existir ya. Una vez por proceso (Streamlit re-ejecuta este
# fichero). Va en la carpeta temporal del sistema, NO junto a la app: faulthandler
# mantiene el fichero abierto mientras vive el proceso, y dentro de una carpeta
# sincronizada (Dropbox, OneDrive…) eso dejaba la sincronización atascada.
FATAL_LOG = Path(tempfile.gettempdir()) / "t-hoarder_streamlit_fatal.log"
if not faulthandler.is_enabled():
    faulthandler.enable(open(FATAL_LOG, "a", encoding="utf-8"), all_threads=True)
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import accounts, compare, config, context, dashboard, download, projects, scraping, utils  # noqa: E402
from async_utils import run_async  # noqa: E402

DATA_PATH = str(REPO_ROOT / "data")

FREQ_UNITS = ["min", "hour", "day", "week", "month", "year"]

# Zonas horarias de las graficas (la primera es la de por defecto). Los cuatro
# husos continentales de Estados Unidos van de este a oeste. Casablanca es
# UTC+1 todo el año salvo en Ramadan, que atrasa a UTC+0
TIME_ZONES = [
    "Europe/Berlin", "Africa/Casablanca", "America/New_York", "America/Chicago",
    "America/Denver", "America/Los_Angeles", "America/Caracas",
]


def frequency_input(key_prefix: str) -> str:
    col_n, col_unit = st.columns(2)
    with col_n:
        n = st.number_input("Frequency (amount)", min_value=1, value=1, key=f"{key_prefix}_freq_n")
    with col_unit:
        unit = st.selectbox("Frequency (unit)", FREQ_UNITS, key=f"{key_prefix}_freq_unit")
    return f"{int(n)} {unit}"


def validate_date_range(since: str, until: str) -> str | None:
    """Devuelve un mensaje de error si las fechas están vacías o mal formadas; None si son válidas."""
    if not since.strip() or not until.strip():
        return "Error: fill in 'From' and 'To' with date YYYY-mm-dd HH:MM:SS"
    try:
        pd.Timestamp(since)
        pd.Timestamp(until)
    except (ValueError, TypeError):
        return "Error: 'From'/'To' must have format YYYY-mm-dd HH:MM:SS"
    return None


def parse_users_list(text: str) -> tuple[list[str], str | None]:
    """Parsea una lista de usuarios separada por comas. Devuelve (lista, error).
    Si algún usuario lleva '@', se devuelve error en vez de quitarlo silenciosamente."""
    users = [u.strip() for u in text.split(",") if u.strip()]
    if not users:
        return [], "Error: enter at least one username in 'Users list'"
    with_at = [u for u in users if u.startswith("@")]
    if with_at:
        return [], f"Error: do not include '@' in usernames ({', '.join(with_at)})"
    return users, None

_USERS_CSV_HEADERS = {"username", "usernames", "user", "users", "screen_name",
                      "usuario", "usuarios", "name", "user_name", "profile"}


def users_csv_columns(file) -> list[str]:
    """Columnas de un CSV de usuarios (fila de cabecera). Lista vacía si no se puede
    leer; deja el fichero al principio para volver a leerlo."""
    try:
        return list(pd.read_csv(file, nrows=0, encoding="utf-8-sig").columns)
    except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError):
        return []
    finally:
        file.seek(0)


def read_users_csv(file, column: str | None = None) -> tuple[list[str], str | None]:
    """Lee los nombres de usuario de un CSV. Devuelve (lista, error).

    Con column (CSV de varias columnas, p. ej. el de co-retweeters, cuyos nombres
    van en Profile) se toma esa columna. Sin ella el CSV debe tener una única
    columna, con la cabecera opcional (se descarta si la primera fila es username,
    usuario...). En ambos casos se quita la '@' inicial."""
    if file is None:
        return [], "Error: upload a CSV file with the usernames"
    try:
        if column:
            values = pd.read_csv(file, dtype=str, encoding="utf-8-sig", usecols=[column])[column]
        else:
            df = pd.read_csv(file, header=None, dtype=str, encoding="utf-8-sig",
                             skip_blank_lines=True)
            if df.shape[1] != 1:
                return [], f"Error: choose the column with the usernames (the CSV has {df.shape[1]})"
            values = df[0]
    except pd.errors.EmptyDataError:
        return [], "Error: the CSV file is empty"
    finally:
        file.seek(0)
    users = [u.strip().lstrip("@") for u in values.dropna() if u.strip().lstrip("@")]
    if not column and users and users[0].lower() in _USERS_CSV_HEADERS:
        users = users[1:]
    if not users:
        return [], "Error: the CSV file has no usernames"
    return users, None

LOGO_PATH = str(REPO_ROOT / "logo_t-hoarder.png")
ICON_PATH = str(REPO_ROOT / "t-hoarder.ico")

st.set_page_config(page_title="t-hoarder-twscrape", page_icon=ICON_PATH, layout="wide")

# Settings al final: es la sección que menos se usa una vez configuradas las cuentas
SECTIONS = ["Project", "Download", "Dashboard", "Tools", "Graphs", "Charts", "Settings", "Help"]

if "section" not in st.session_state:
    st.session_state.section = "Project"
if "console" not in st.session_state:
    st.session_state.console = ["> console ready..."]
if "active_project" not in st.session_state:
    st.session_state.active_project = None
if "active_accounts" not in st.session_state:
    st.session_state.active_accounts = run_async(accounts.list_accounts())

# ---------- Cabecera ----------
header_col1, header_col2 = st.columns([1, 6])
with header_col1:
    try:
        st.image(LOGO_PATH, width=70)
    except Exception:
        st.write("🐦")
with header_col2:
    st.markdown("## t-hoarder-twscrape")

# ---------- Barra de navegación horizontal ----------
nav_cols = st.columns(len(SECTIONS))
for col, name in zip(nav_cols, SECTIONS):
    with col:
        is_active = st.session_state.section == name
        if st.button(name, key=f"nav_{name}", use_container_width=True,
                     type="primary" if is_active else "secondary"):
            if name == "Help":
                # ayuda contextual: Help se abre por el capítulo de la sección
                # en la que estaba el usuario (los títulos de capítulo de la
                # guía coinciden con los nombres de las secciones)
                st.session_state.help_chapter = st.session_state.section
            st.session_state.section = name
            # sin este rerun, en la pasada del clic los botones ya se pintaron
            # con la sección anterior y el resaltado rojo se queda en la vieja
            st.rerun()

# BD de cuentas antigua en app/ que no se pudo migrar sola (ver config.py)
if config.ACCOUNTS_DB_WARNING:
    st.warning(config.ACCOUNTS_DB_WARNING)

st.divider()

# ---------- Cuerpo: formulario izquierda (30%) / resultados centro (60%) / contexto derecha (10%) ----------
VSEP_STYLE = "border-left:1px solid rgba(128,128,128,0.4);height:100%;min-height:600px;"
left, sep1, right, sep2, context_col = st.columns([29, 1, 59, 1, 10])
with sep1:
    st.markdown(f"<div style='{VSEP_STYLE}'></div>", unsafe_allow_html=True)
with sep2:
    st.markdown(f"<div style='{VSEP_STYLE}'></div>", unsafe_allow_html=True)

st.divider()
st.markdown("### Console")
console_placeholder = st.empty()


def _render_console():
    lines = st.session_state.console[-15:]
    rendered = []
    for line in lines:
        safe = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        color = "color:#ff4b4b;" if line.startswith("> Error") else ""
        rendered.append(f'<div style="{color}white-space:pre-wrap">{safe}</div>')
    console_placeholder.markdown(
        "<div style='background-color:#0e1117;color:#fafafa;padding:0.75rem;"
        "border-radius:0.25rem;font-family:monospace;font-size:0.85rem;"
        "overflow-x:auto'>" + "".join(rendered) + "</div>",
        unsafe_allow_html=True,
    )


_render_console()


def log(msg: str):
    st.session_state.console.append(f"> {msg}")
    _render_console()


def log_error(msg: str):
    st.session_state.last_error = str(msg)
    log(f"Error: {msg}")


def set_result(file, file2=None):
    st.session_state.last_result_file = file
    st.session_state.last_result_file2 = file2
    st.session_state.last_result_df = None
    st.session_state.last_error = None
    st.session_state.graph_html = None
    st.session_state.chart_figures = None
    st.session_state.report_html = None


def set_result_df(df, title):
    st.session_state.last_result_df = df
    st.session_state.last_result_df_title = title
    st.session_state.last_result_file = None
    st.session_state.last_result_file2 = None
    st.session_state.last_error = None
    st.session_state.graph_html = None
    st.session_state.chart_figures = None
    st.session_state.report_html = None


def clear_results():
    st.session_state.last_result_file = None
    st.session_state.last_result_file2 = None
    st.session_state.last_result_df = None
    st.session_state.last_error = None
    st.session_state.graph_html = None
    st.session_state.chart_figures = None
    st.session_state.report_html = None


def set_result_graph_html(html):
    st.session_state.graph_html = html
    st.session_state.last_result_file = None
    st.session_state.last_result_file2 = None
    st.session_state.last_result_df = None
    st.session_state.last_error = None
    st.session_state.chart_figures = None
    st.session_state.report_html = None


def set_result_charts(figs, image_path):
    st.session_state.chart_figures = figs
    st.session_state.chart_figures_path = image_path
    st.session_state.chart_carousel_idx = 0
    st.session_state.last_result_file = None
    st.session_state.last_result_file2 = None
    st.session_state.last_result_df = None
    st.session_state.last_error = None
    st.session_state.graph_html = None
    st.session_state.report_html = None


# tipo de dataset -> sufijo del log de contexto (un dataset combinado/limpio
# hereda el log de su origen, así que sigue siendo search o users)
_PREFIX_KIND_SUFFIXES = {
    "search": "_search_context.csv",
    "users": "_users_context.csv",
    # solo para Download > About con lista de usuarios: datasets que pueden no
    # tener tweets, únicamente {dataset}_about.csv
    "about": "_about.csv",
}
_ALL_KINDS = ("search", "users")


def _ensure_migrated(project_dir):
    """Migra el contexto del proyecto al formato log una vez por sesión."""
    migrated = st.session_state.setdefault("_migrated_projects", set())
    key = str(project_dir)
    if key not in migrated:
        context.migrate_project(project_dir)
        migrated.add(key)


def project_prefixes(project_dir, kinds=_ALL_KINDS):
    """Datasets del proyecto, del más reciente al más antiguo (fecha del contexto).

    kinds filtra por origen: 'search' (historical_search) y/o 'users'
    (historical_timeline). Un dataset combinado/limpio hereda el tipo de su origen."""
    _ensure_migrated(project_dir)
    suffixes = [_PREFIX_KIND_SUFFIXES[k] for k in kinds]
    files = sorted(
        (f for suffix in suffixes for f in project_dir.glob(f"*{suffix}")),
        key=lambda f: f.stat().st_mtime, reverse=True,
    )
    prefixes = []
    for f in files:
        for suffix in suffixes:
            if f.name.endswith(suffix):
                prefix = f.name[: -len(suffix)]
                if prefix not in prefixes:
                    prefixes.append(prefix)
    return prefixes


_NEW_PREFIX_OPTION = "➕ nuevo dataset..."


_DATA_EXTS = (".csv", ".gdf", ".gexf", ".txt", ".tsv", ".json")


def _backup_label(path):
    """Etiqueta legible de un backup {name}_prev_<YYYYMMDD-HHMMSS>.csv: fecha + tamaño."""
    import re
    m = re.search(r"_prev_(\d{8})-(\d{6})\.csv$", path.name)
    fecha = f"{m.group(1)[:4]}-{m.group(1)[4:6]}-{m.group(1)[6:]} {m.group(2)[:2]}:{m.group(2)[2:4]}:{m.group(2)[4:]}" if m else path.name
    mb = path.stat().st_size / (1024 * 1024)
    return f"{fecha} · {mb:.1f} MB"


def _strip_extension(name):
    """El dataset es el prefijo de los ficheros, sin extensión: si el usuario
    escribe 'panas.csv' se queda 'panas' (evita generar 'panas.csv.csv')."""
    low = name.lower()
    for ext in _DATA_EXTS:
        if low.endswith(ext):
            return name[: -len(ext)]
    return name


def _new_dataset_input(key):
    """Campo de texto para un dataset nuevo, quitándole la extensión si la lleva."""
    raw = st.text_input("New dataset", key=f"{key}_new").strip()
    name = _strip_extension(raw)
    if name != raw:
        st.caption(f"Dataset names have no extension; '{name}' will be used.")
    return name


def _browse_source_file():
    """Callback del botón 'Browse…': abre un diálogo nativo del sistema para elegir
    el fichero a importar y escribe su ruta en el campo. Solo funciona con la app en
    LOCAL (usa tkinter); si no está disponible, se teclea la ruta a mano."""
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.wm_attributes("-topmost", 1)
        path = filedialog.askopenfilename(
            title="Select dataset to import",
            filetypes=[("CSV / gzip", "*.csv *.gz"), ("All files", "*.*")],
        )
        root.destroy()
        if path:
            st.session_state["imp_source"] = path
    except Exception as e:
        st.session_state["imp_browse_error"] = str(e)


def prefix_input(label, key, allow_new=False, kinds=_ALL_KINDS):
    """Entrada de Dataset como desplegable con los datasets del proyecto activo,
    el más reciente preseleccionado (así se trabaja por defecto con lo último).

    Un dataset es el prefijo (sin extensión) de los ficheros que produce; los
    ficheros derivados son {dataset}.csv, {dataset}_RTs.csv, etc.
    Con allow_new (Search y User TL) el desplegable incluye la opción de crear
    un dataset nuevo, que despliega un campo de texto. En el resto de casos el
    dataset tiene que existir. Sin proyecto activo, campo de texto plano.
    kinds limita el origen de los datasets listados (ver project_prefixes).
    """
    if not st.session_state.active_project:
        return _strip_extension(st.text_input(label, key=f"{key}_txt").strip())
    options = project_prefixes(projects.select_project(st.session_state.active_project), kinds=kinds)
    if allow_new:
        options = options + [_NEW_PREFIX_OPTION]
    if not options:
        st.caption("No datasets in this project yet.")
        return ""
    choice = st.selectbox(label, options, key=f"{key}_sel")
    if choice == _NEW_PREFIX_OPTION:
        return _new_dataset_input(key)
    return choice or ""


def set_result_report(html, path):
    st.session_state.report_html = html
    st.session_state.report_path = str(path)
    st.session_state.last_result_file = None
    st.session_state.last_result_file2 = None
    st.session_state.last_result_df = None
    st.session_state.last_error = None
    st.session_state.graph_html = None
    st.session_state.chart_figures = None


# la guía es bilingüe; los títulos de capítulo ('## Project'...) coinciden en
# ambos idiomas con los nombres de las secciones, así que la ayuda contextual
# y la navegación funcionan igual en los dos
GUIDE_PATHS = {
    "Español": REPO_ROOT / "docs" / "guia-de-uso.md",
    "English": REPO_ROOT / "docs" / "user-guide.en.md",
}
GUIDE_URLS = {
    "Español": "https://github.com/congosto/t-hoarder-twscrape/blob/main/docs/guia-de-uso.md",
    "English": "https://github.com/congosto/t-hoarder-twscrape/blob/main/docs/user-guide.en.md",
}


def _guide_lang():
    return st.session_state.get("help_lang", "Español")


def _load_guide(lang):
    """Guía de uso (docs/, en el idioma pedido) lista para st.markdown: sin la
    cabecera HTML (logo/título, pensada para GitHub) y con las imágenes
    relativas embebidas en base64 (st.markdown no las carga desde disco)."""
    import base64
    import re

    try:
        text = GUIDE_PATHS[lang].read_text(encoding="utf-8")
    except OSError:
        return None
    if "\n---\n" in text:
        text = text.split("\n---\n", 1)[1]

    def _embed(match):
        src = match.group("src")
        if src.startswith(("http://", "https://", "data:")):
            return match.group(0)
        path = (GUIDE_PATHS[lang].parent / src).resolve()
        mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                ".gif": "image/gif", ".svg": "image/svg+xml"}.get(path.suffix.lower())
        if not mime or not path.exists():
            return match.group(0)
        data = base64.b64encode(path.read_bytes()).decode()
        return match.group(0).replace(src, f"data:{mime};base64,{data}")

    text = re.sub(r"!\[[^\]]*\]\((?P<src>[^)\s]+)\)", _embed, text)
    text = re.sub(r'<img\s[^>]*src="(?P<src>[^"]+)"', _embed, text)
    return text


def _guide_chapters(text):
    """Trocea la guía por sus encabezados '## ': [(título, capítulo con encabezado)].
    Los títulos de capítulo coinciden con los nombres de las secciones de la app
    (Project, Download...), lo que permite abrir Help por el capítulo de la
    sección en la que estaba el usuario."""
    chapters, title, lines = [], None, []
    for line in text.splitlines():
        if line.startswith("## "):
            if title:
                chapters.append((title, "\n".join(lines)))
            title, lines = line[3:].strip(), [line]
        elif title:
            lines.append(line)
    if title:
        chapters.append((title, "\n".join(lines)))
    return chapters


def _guide_parts(chapter_text):
    """Trocea un capítulo por sus encabezados '### ': [(título, parte)]. El
    preámbulo del capítulo (encabezado '## ' e introducción) se une a la
    primera parte para no perderlo. Un capítulo sin '### ' devuelve [] y se
    muestra entero; con partes, el panel de lectura muestra una parte cada
    vez (los capítulos largos, como Download, alargaban demasiado la página)."""
    parts, title, lines = [], None, []
    for line in chapter_text.splitlines():
        if line.startswith("### "):
            parts.append((title, lines))
            title, lines = line[4:].strip(), [line]
        else:
            lines.append(line)
    parts.append((title, lines))
    if parts and parts[0][0] is None:
        preamble = parts.pop(0)[1]
        if not parts:
            return []
        parts[0] = (parts[0][0], preamble + parts[0][1])
    return [(t, "\n".join(ls)) for t, ls in parts]


_FULL_GUIDE = "Full guide"


with left:
    section = st.session_state.section

    if section == "Settings":
        tab1, tab2, tab_test, tab3 = st.tabs(["New Account", "Active Accounts", "Test Accounts", "Delete Account"])
        with tab1:
            new_username = st.text_input("Username", key="new_username")
            new_password = st.text_input("Password", type="password", key="new_password")
            new_email = st.text_input("Email", key="new_email")
            new_email_password = st.text_input("Email Password", type="password", key="new_email_password")
            new_auth_token = st.text_input("Auth Token", key="new_auth_token")
            new_ct0 = st.text_input("ct0", key="new_ct0")
            if st.button("Create account"):
                cookies = f"auth_token={new_auth_token}; ct0={new_ct0}"
                log(f"Adding account @{new_username}...")
                result = run_async(accounts.add_account(
                    new_username, new_password, new_email, new_email_password, cookies
                ))
                done = "cookies updated" if result.get("updated") else "added"
                if result.get("success") and result.get("active"):
                    log(f"Account @{new_username} {done} and active")
                elif result.get("success"):
                    log(f"Account @{new_username} {done} but not active (check cookies)")
                else:
                    log_error(f"{result.get('message')}")
                if result.get("success"):
                    st.session_state.active_accounts = run_async(accounts.list_accounts())
        with tab2:
            if st.button("Refresh list"):
                st.session_state.active_accounts = run_async(accounts.list_accounts())
            data = st.session_state.get("active_accounts", [])
            if data:
                set_result_df(pd.DataFrame(data)[["username", "email", "active", "error_msg"]], "Cuentas activas")
            else:
                st.write("No data. Click 'Refresh list'.")
        with tab_test:
            st.caption("Each account runs one short search (20 tweets, Latest) on its own, "
                       "so you can see which ones work.")
            all_users = [a["username"] for a in st.session_state.get("active_accounts", [])]
            test_users = st.multiselect("Accounts to test", all_users, default=all_users, key="test_users")
            test_reactivate = st.checkbox("Reactivate inactive accounts that pass the test", value=True,
                                          key="test_reactivate")
            test_clear_locks = st.checkbox(
                "Clear rate limits before testing", value=True, key="test_clear_locks",
                help="If X is still limiting the account, the test shows it and the limit is set again. "
                     "Untick it while a download is running, so its accounts are skipped.")
            if st.button("Test accounts", disabled=not test_users):
                log(f"Testing {len(test_users)} accounts...")
                # run_async ejecuta en otro hilo, sin acceso a session_state:
                # la consola se escribe al terminar
                with st.spinner(f"Testing {len(test_users)} accounts..."):
                    results = run_async(accounts.test_accounts(
                        test_users, reactivate=test_reactivate, clear_locks=test_clear_locks))
                for row in results:
                    line = f"@{row['username']}: {row['status']} - {row['detail']}"
                    (log if row["status"] in ("OK", "Busy") else log_error)(line)
                ok = sum(r["status"] == "OK" for r in results)
                log(f"Accounts test: {ok}/{len(results)} OK")
                set_result_df(pd.DataFrame(results)[["username", "status", "detail", "tweets", "active"]],
                              "Test de cuentas")
                st.session_state.active_accounts = run_async(accounts.list_accounts())
        with tab3:
            del_username = st.text_input("Username to delete", key="del_username")
            if st.button("Delete account"):
                result = run_async(accounts.delete_account(del_username))
                if result.get("success"):
                    log(f"Account @{del_username} deleted")
                    st.session_state.active_accounts = run_async(accounts.list_accounts())
                else:
                    log_error(f"{result.get('message')}")

    elif section == "Project":
        tab1, tab2, tab3, tab4, tab5 = st.tabs(
            ["Select project", "New project", "Active projects", "Deactivate project", "Reactivate project"]
        )
        with tab1:
            active_list = projects.list_active_projects()
            if active_list:
                chosen = st.selectbox("Project name", active_list)
                if st.button("Select project"):
                    st.session_state.active_project = chosen
                    log(f"Active project: {chosen}")
            else:
                st.write("No projects. Create one in 'New project'.")
        with tab2:
            new_project_name = st.text_input("Project name (new)", key="new_project_name")
            if st.button("Create project"):
                try:
                    projects.new_project(new_project_name)
                    st.session_state.active_project = new_project_name
                    log(f"Project '{new_project_name}' created and activated")
                except (ValueError, FileExistsError) as e:
                    log_error(str(e))
        with tab3:
            active_list = projects.list_active_projects()
            if active_list:
                set_result_df(pd.DataFrame({"project": active_list}), "Active projects")
            else:
                st.write("No active projects.")
        with tab4:
            active_list = projects.list_active_projects()
            if active_list:
                to_deactivate = st.selectbox("Project name to deactivate", active_list, key="deact_select")
                st.caption("t-hoarder never deletes a project: it just moves it to data/desactivated/.")
                if st.button("Deactivate project"):
                    projects.deactivate_project(to_deactivate)
                    if st.session_state.active_project == to_deactivate:
                        st.session_state.active_project = None
                    log(f"Project '{to_deactivate}' deactivated")
                    st.rerun()
            else:
                st.write("No active projects to deactivate.")
        with tab5:
            inactive_list = projects.list_inactive_projects()
            if inactive_list:
                to_reactivate = st.selectbox("Deactivated project to reactivate", inactive_list, key="react_select")
                if st.button("Reactivate project"):
                    try:
                        projects.reactivate_project(to_reactivate)
                        st.session_state.active_project = to_reactivate
                        log(f"Project '{to_reactivate}' reactivated and set as active")
                        st.rerun()
                    except (FileNotFoundError, FileExistsError) as e:
                        log_error(str(e))
            else:
                st.write("No deactivated projects.")

    elif section == "Download":
        tab1, tab2, tab3, tab4, tab_q, tab6 = st.tabs(
            ["Search", "User TL", "Retweets", "Comments", "Quotes", "About"]
        )
        with tab1:
            search_prefix = prefix_input("Dataset", "search_prefix", allow_new=True, kinds=("search",))
            if st.button("Load context", key="search_load_ctx"):
                if not search_prefix:
                    log_error("enter the Dataset before loading the context")
                elif not st.session_state.active_project:
                    log_error("select or create a project before loading the context")
                else:
                    try:
                        project_dir = projects.select_project(st.session_state.active_project)
                        saved = context.get_context_search_full(project_dir, search_prefix)
                    except FileNotFoundError:
                        saved = None
                    if saved:
                        st.session_state.search_query = saved["query"]
                        if saved["product"] == "Optimized":
                            st.session_state.search_mode = "Optimized"
                            st.session_state.search_product = "Top"
                        else:
                            st.session_state.search_mode = "Manual"
                            st.session_state.search_product = saved["product"] or "Top"
                        st.session_state.search_from = saved["since"]
                        st.session_state.search_to = saved["until"]
                        freq_parts = saved["frequency"].split() if saved["frequency"] else []
                        st.session_state.search_freq_n = int(freq_parts[0]) if len(freq_parts) == 2 else 1
                        st.session_state.search_freq_unit = freq_parts[1] if len(freq_parts) == 2 else "hour"
                        log(f"Context loaded for dataset '{search_prefix}'")
                    else:
                        st.session_state.search_query = ""
                        st.session_state.search_mode = "Optimized"
                        st.session_state.search_product = "Top"
                        st.session_state.search_from = ""
                        st.session_state.search_to = ""
                        st.session_state.search_freq_n = 1
                        st.session_state.search_freq_unit = "hour"
                        log(f"No saved context for dataset '{search_prefix}'")
                    st.rerun()

            search_query = st.text_input("Query", key="search_query")
            search_from = st.text_input("From (YYYY-mm-dd HH:MM:SS)", key="search_from")
            search_to = st.text_input("To (YYYY-mm-dd HH:MM:SS)", key="search_to")
            search_mode = st.radio(
                "Mode", ["Optimized", "Manual"], horizontal=True, key="search_mode",
                help="Optimized (recommended): always Latest, the frequency is chosen "
                     "automatically and time ranges are narrowed on overflow. Manual: you "
                     "choose Product and Frequency yourself.",
            )
            if search_mode == "Manual":
                search_product = st.radio("Product", ["Top", "Latest"], horizontal=True, key="search_product")
                search_freq = frequency_input("search")
            if st.button("Launch search"):
                date_error = validate_date_range(search_from, search_to)
                if not st.session_state.active_project:
                    log_error("select or create a project before downloading")
                elif not search_query.strip():
                    log_error("enter a Query before downloading")
                elif date_error:
                    log(date_error)
                elif search_mode == "Optimized":
                    log("Launching optimized_search (always Latest, frequency chosen automatically)")
                    output_file = download.optimized_search(
                        data_path=DATA_PATH, dataset=st.session_state.active_project,
                        prefix=search_prefix, query=search_query,
                        since=search_from, until=search_to, log=log,
                    )
                    log(f"Result in {output_file}")
                    set_result(output_file)
                else:
                    log(f"Launching historical_search ({search_product}, frequency={search_freq})")
                    output_file = download.historical_search(
                        data_path=DATA_PATH, dataset=st.session_state.active_project,
                        prefix=search_prefix, query=search_query,
                        since=search_from, until=search_to,
                        frequency=search_freq, product=search_product, log=log,
                    )
                    log(f"Result in {output_file}")
                    set_result(output_file)
        with tab2:
            utl_prefix = prefix_input("Dataset", "utl_prefix", allow_new=True, kinds=("users",))
            if st.button("Load context", key="utl_load_ctx"):
                if not utl_prefix:
                    log_error("enter the Dataset before loading the context")
                elif not st.session_state.active_project:
                    log_error("select or create a project before loading the context")
                else:
                    try:
                        project_dir = projects.select_project(st.session_state.active_project)
                        saved = context.get_context_user_full(project_dir, utl_prefix)
                    except FileNotFoundError:
                        saved = None
                    if saved:
                        st.session_state.utl_users_text = saved["list_users"]
                        st.session_state.utl_from = saved["since"]
                        st.session_state.utl_to = saved["until"]
                        if saved.get("product") == "Optimized":
                            st.session_state.utl_mode = "Optimized"
                            st.session_state.utl_product = "Top"
                        else:
                            st.session_state.utl_mode = "Manual"
                            st.session_state.utl_product = saved["product"] if saved.get("product") in ("Top", "Latest") else "Top"
                        freq_parts = saved["frequency"].split() if saved["frequency"] else []
                        st.session_state.utl_freq_n = int(freq_parts[0]) if len(freq_parts) == 2 else 1
                        st.session_state.utl_freq_unit = freq_parts[1] if len(freq_parts) == 2 else "hour"
                        log(f"Context loaded for dataset '{utl_prefix}'")
                    else:
                        st.session_state.utl_users_text = ""
                        st.session_state.utl_from = ""
                        st.session_state.utl_to = ""
                        st.session_state.utl_mode = "Optimized"
                        st.session_state.utl_product = "Top"
                        st.session_state.utl_freq_n = 1
                        st.session_state.utl_freq_unit = "hour"
                        log(f"No saved context for dataset '{utl_prefix}'")
                    st.rerun()

            utl_users_text = st.text_input(
                "Users list (Comma-separated list of users, without @)", key="utl_users_text"
            )
            utl_from = st.text_input("From (YYYY-mm-dd HH:MM:SS)", key="utl_from")
            utl_to = st.text_input("To (YYYY-mm-dd HH:MM:SS)", key="utl_to")
            utl_mode = st.radio(
                "Mode", ["Optimized", "Manual"], horizontal=True, key="utl_mode",
                help="Optimized (recommended): always Latest, the frequency is chosen "
                     "automatically and time ranges are narrowed on overflow. Manual: you "
                     "choose Product and Frequency yourself.",
            )
            if utl_mode == "Manual":
                utl_product = st.radio("Product", ["Top", "Latest"], horizontal=True, key="utl_product")
                utl_freq = frequency_input("utl")
            if st.button("Launch TL download"):
                date_error = validate_date_range(utl_from, utl_to)
                users_list, users_error = parse_users_list(utl_users_text)
                if not st.session_state.active_project:
                    log_error("select or create a project before downloading")
                elif date_error:
                    log(date_error)
                elif users_error:
                    log(users_error)
                elif utl_mode == "Optimized":
                    log(f"Launching optimized_timeline for {len(users_list)} user(s) "
                        "(always Latest, frequency chosen automatically)")
                    output_file = download.optimized_timeline(
                        data_path=DATA_PATH, dataset=st.session_state.active_project,
                        prefix=utl_prefix, list_users=users_list,
                        since=utl_from, until=utl_to, log=log,
                    )
                    log(f"Result in {output_file}")
                    set_result(output_file)
                else:
                    log(f"Launching historical_timeline for {len(users_list)} user(s) (frequency={utl_freq})")
                    output_file = download.historical_timeline(
                        data_path=DATA_PATH, dataset=st.session_state.active_project,
                        prefix=utl_prefix, list_users=users_list,
                        since=utl_from, until=utl_to, frequency=utl_freq,
                        product=utl_product, log=log,
                    )
                    log(f"Result in {output_file}")
                    set_result(output_file)
        with tab3:
            rt_prefix = prefix_input("Dataset", "rt_prefix")
            # origen -> (fichero de entrada, sub-función que lo genera)
            rt_sources = {
                "Tweets": ("tweets", "{p}.csv", "Search/User TL"),
                "Comments": ("replies", "{p}_replies.csv", "Comments"),
                "Quotes": ("quotes", "{p}_quotes.csv", "Quotes"),
            }
            rt_source_label = st.radio("Retweets of", list(rt_sources), horizontal=True,
                                       key="rt_source")
            rt_source, rt_in, rt_origin = rt_sources[rt_source_label]
            if rt_source != "tweets":
                st.caption(f"Downloads the retweeters of {{dataset}}_{rt_source}.csv into "
                           f"{{dataset}}_{rt_source}_RTs.csv.")
            rt_min = st.number_input("Min RTs", min_value=0, value=1, key="rt_min")
            if st.button("Launch RTs download"):
                if not st.session_state.active_project:
                    log_error("select or create a project before downloading")
                elif not rt_prefix:
                    log_error("enter the Dataset of the file with the original tweets")
                else:
                    log(f"Launching get_retweets (source={rt_source}, min_rts={int(rt_min)})")
                    try:
                        output_file = download.get_retweets(
                            data_path=DATA_PATH, dataset=st.session_state.active_project,
                            prefix=rt_prefix, min_rts=int(rt_min), source=rt_source, log=log,
                        )
                        log(f"Result in {output_file}")
                        set_result(output_file)
                    except FileNotFoundError:
                        log_error(f"{rt_in.format(p=rt_prefix)} does not exist in the active project. Download it first ({rt_origin}).")
                    except RuntimeError as e:
                        log_error(str(e))
        with tab4:
            cm_prefix = prefix_input("Dataset", "cm_prefix")
            cm_min = st.number_input("Min Replies", min_value=0, value=1, key="cm_min")
            cm_last = st.number_input("Last (days)", min_value=1, value=1, key="cm_last")
            st.caption("Searches each conversation with Latest in a single window from the "
                       "tweet's date to Last days later; if it overflows it continues from "
                       "where the results reached, so most tweets need one query. Result in "
                       "{dataset}_replies.csv.")
            if st.button("Launch comments download"):
                if not st.session_state.active_project:
                    log_error("select or create a project before downloading")
                elif not cm_prefix:
                    log_error("enter the Dataset of the file with the original tweets")
                else:
                    log(f"Launching get_replies (min_replies={int(cm_min)}, last_days={int(cm_last)})")
                    try:
                        output_file = download.get_replies(
                            data_path=DATA_PATH, dataset=st.session_state.active_project,
                            prefix=cm_prefix, min_replies=int(cm_min),
                            last_days=int(cm_last), log=log,
                        )
                        log(f"Result in {output_file}")
                        set_result(output_file)
                    except FileNotFoundError:
                        log_error(f"{cm_prefix}.csv does not exist in the active project. Download those tweets first (Search/User TL).")
        with tab_q:
            qt_prefix = prefix_input("Dataset", "qt_prefix")
            qt_min = st.number_input("Min Quotes", min_value=0, value=1, key="qt_min")
            qt_last = st.number_input("Last (days)", min_value=1, value=1, key="qt_last")
            st.caption("Searches the quotes of each tweet (quoted_tweet_id) with Latest in a "
                       "single window from the tweet's date to Last days later, continuing "
                       "from where the results reached if it overflows. Result in "
                       "{dataset}_quotes.csv.")
            if st.button("Launch quotes download"):
                if not st.session_state.active_project:
                    log_error("select or create a project before downloading")
                elif not qt_prefix:
                    log_error("enter the Dataset of the file with the original tweets")
                else:
                    log(f"Launching get_quotes (min_quotes={int(qt_min)}, last_days={int(qt_last)})")
                    try:
                        output_file = download.get_quotes(
                            data_path=DATA_PATH, dataset=st.session_state.active_project,
                            prefix=qt_prefix, min_quotes=int(qt_min),
                            last_days=int(qt_last), log=log,
                        )
                        log(f"Result in {output_file}")
                        set_result(output_file)
                    except FileNotFoundError:
                        log_error(f"{qt_prefix}.csv does not exist in the active project. Download those tweets first (Search/User TL).")
        with tab6:
            ab_source = st.radio("Users", ["Dataset authors", "Users file"], horizontal=True,
                                 key="ab_source")
            if ab_source == "Dataset authors":
                ab_prefix = prefix_input("Dataset", "ab_prefix")
                st.caption("Downloads x.com/{user}/about of every author of {dataset}.csv into "
                           "{dataset}_about.csv (country the account is based in, how it connects, "
                           "username changes, identity verification). One request per author; "
                           "resumes where it stopped and later only asks for new authors. "
                           "Add the columns to the dataset afterwards in Tools > About accounts.")
            else:
                ab_prefix = prefix_input("Dataset (name of the output file {dataset}_about.csv)",
                                         "ab_list_prefix", allow_new=True, kinds=("about",))
                ab_users_file = st.file_uploader(
                    "Users file (CSV with the usernames)", type=["csv", "txt"],
                    key="ab_users_file",
                )
                ab_users_col = None
                ab_cols = users_csv_columns(ab_users_file) if ab_users_file else []
                if len(ab_cols) > 1:
                    guess = next((i for i, c in enumerate(ab_cols)
                                  if str(c).strip().lower() in _USERS_CSV_HEADERS), 0)
                    ab_users_col = st.selectbox("Username column", ab_cols, index=guess,
                                                key="ab_users_col")
                st.caption("Downloads x.com/{user}/about of every user of the file into "
                           "{dataset}_about.csv. With several columns, choose the one with the "
                           "usernames; with a single one, the header is optional. '@' is removed. "
                           "One request per user; relaunching skips the users already in "
                           "{dataset}_about.csv, so you can add more users to the file.")
            ab_sleep = st.number_input(
                "Pause between requests (s)", min_value=0.0, value=1.0, step=0.5, key="ab_sleep",
                help="X allows ~50 requests per account every 15 min, so the overall pace "
                     "(~200 users per account and hour) is set by the accounts, not by this "
                     "pause. Without any pause, bursts from your IP may be blocked by "
                     "Cloudflare with a 429 error.",
            )
            if st.button("Launch about download"):
                ab_users, users_error = (read_users_csv(ab_users_file, ab_users_col)
                                         if ab_source == "Users file" else (None, None))
                if not st.session_state.active_project:
                    log_error("select or create a project before downloading")
                elif not ab_prefix:
                    log_error("enter the Dataset of the file with the original tweets"
                              if ab_source == "Dataset authors" else "enter the Dataset name")
                elif users_error:
                    log(users_error)
                else:
                    log(f"Launching get_about (pause={ab_sleep:g} s"
                        + (f", {len(ab_users)} user(s) from the file)" if ab_users else ")"))
                    try:
                        output_file = download.get_about(
                            data_path=DATA_PATH, dataset=st.session_state.active_project,
                            prefix=ab_prefix, sleep_time=ab_sleep, list_users=ab_users, log=log,
                        )
                        log(f"Result in {output_file}")
                        set_result(output_file)
                    except FileNotFoundError as e:
                        log_error(str(e))
                    except RuntimeError as e:
                        log_error(str(e))

    elif section == "Dashboard":
        if not st.session_state.active_project:
            st.write("Select or create a project in 'Project' before opening a dashboard.")
        else:
            db_source_label = st.radio(
                "Dashboard of", ["Tweets", "Comments", "Quotes"], horizontal=True,
                key="db_source",
                help="Tweets: {dataset}.csv. Comments / Quotes: the replies or quotes "
                     "downloaded for the dataset ({dataset}_replies.csv / "
                     "{dataset}_quotes.csv); saved as {dataset}_replies_dashboard.html / "
                     "{dataset}_quotes_dashboard.html.",
            )
            db_source = {"Tweets": "tweets", "Comments": "replies",
                         "Quotes": "quotes"}[db_source_label]
            db_prefix = prefix_input("Dataset", "db_prefix")
            db_title = st.text_input("Title (optional)", key="db_title")
            if st.button("Show dashboard", key="db_show"):
                if not db_prefix:
                    log_error("select a Dataset")
                else:
                    try:
                        project_dir = projects.select_project(st.session_state.active_project)
                        with st.spinner("Building dashboard..."):
                            default_title = db_prefix if db_source == "tweets" else                                 f"{db_prefix} ({db_source_label.lower()})"
                            html, path = dashboard.generate_dashboard(
                                project_dir, db_prefix, db_title or default_title,
                                log=log, source=db_source,
                            )
                        set_result_report(html, path)
                    except (FileNotFoundError, ValueError) as e:
                        log_error(str(e))

    elif section == "Tools":
        tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs(
            ["Merge datasets", "Clean dataset", "Restore dataset", "Compare datasets",
             "Import dataset", "Location", "About accounts"]
        )
        with tab1:
            if not st.session_state.active_project:
                st.write("Select or create a project in 'Project' before merging datasets.")
            else:
                project_dir = projects.select_project(st.session_state.active_project)
                available_datasets = project_prefixes(project_dir)
                if not available_datasets:
                    st.write("No datasets in this project yet.")
                else:
                    merge_datasets_selected = st.multiselect(
                        "Datasets to merge (must be in the active project)",
                        available_datasets, key="merge_datasets_selected",
                    )
                    merge_dest = _strip_extension(st.text_input("Destination dataset", key="merge_dest").strip())
                    if st.button("Combine datasets"):
                        if len(merge_datasets_selected) < 2:
                            log_error("select at least 2 datasets to merge")
                        elif not merge_dest:
                            log_error("enter the destination dataset name")
                        else:
                            try:
                                output_file = utils.merge_datasets(
                                    project_dir, merge_datasets_selected, merge_dest, log=log
                                )
                                log(f"Result in {output_file}")
                                set_result(output_file)
                                # rerun para que el dataset combinado aparezca ya en las
                                # listas (la lista se calculó antes de crear su contexto)
                                st.rerun()
                            except (ValueError, FileNotFoundError) as e:
                                log_error(str(e))
        with tab2:
            if not st.session_state.active_project:
                st.write("Select or create a project in 'Project' before cleaning data.")
            else:
                clean_prefix = prefix_input("Dataset (prefix of the file with the original tweets)", "clean_prefix")
                clean_langs_text = st.text_input(
                    "Languages (to keep, comma-separated, e.g. es,ca; empty = no filter)",
                    key="clean_langs_text",
                )
                clean_positives = st.text_area(
                    "Positives: keep tweets containing any of these comma-separated words (e.g. rstats,python)",
                    key="clean_positives",
                )
                clean_false_positives = st.text_area(
                    "False positives: exclude tweets containing any of these comma-separated words (e.g. futbol,humor)",
                    key="clean_false_positives",
                )
                clean_dest = _strip_extension(st.text_input("Destination dataset", key="clean_dest").strip())
                if st.button("Clean dataset"):
                    if not clean_prefix:
                        log_error("enter the Dataset to clean")
                    elif not clean_dest:
                        log_error("enter the destination dataset name")
                    else:
                        project_dir = projects.select_project(st.session_state.active_project)
                        langs_list = [w.strip() for w in clean_langs_text.split(",") if w.strip()]
                        positives_list = [w.strip() for w in clean_positives.split(",") if w.strip()]
                        false_positives_list = [w.strip() for w in clean_false_positives.split(",") if w.strip()]
                        try:
                            output_file, before, after, discarded = utils.clean_dataset(
                                project_dir, clean_prefix, clean_dest,
                                langs=langs_list, positives=positives_list,
                                false_positives=false_positives_list, log=log,
                            )
                            pct = round((before - after) / before * 100, 1) if before else 0.0
                            log(f"Result in {output_file}")
                            set_result_df(
                                discarded,
                                f"'{clean_dest}': {before:,} → {after:,} tweets · "
                                f"{pct}% removed ({before - after:,}). Discarded tweets:",
                            )
                            # rerun para que el dataset limpio aparezca ya en las listas
                            st.rerun()
                        except FileNotFoundError as e:
                            log_error(str(e))
        with tab3:
            if not st.session_state.active_project:
                st.write("Select or create a project in 'Project' before restoring datasets.")
            else:
                project_dir = projects.select_project(st.session_state.active_project)
                restorable = utils.datasets_with_backups(project_dir)
                if not restorable:
                    st.write("No datasets have previous versions. They are created when merging, "
                             "cleaning or restoring a dataset (files {dataset}_prev_<date>.csv).")
                else:
                    rst_dataset = st.selectbox("Dataset", restorable, key="rst_dataset")
                    backups = utils.dataset_backups(project_dir, rst_dataset)
                    labels = {_backup_label(f): f.name for f in backups}
                    rst_choice = st.selectbox("Version to restore (previous versions, newest first)",
                                              list(labels.keys()), key="rst_version")
                    st.caption("Restoring replaces the current dataset with that previous version "
                               "(the current one is saved first as a new _prev_, so it is reversible).")
                    if st.button("Restore dataset"):
                        try:
                            path, total = utils.restore_dataset(
                                project_dir, rst_dataset, labels[rst_choice], log=log
                            )
                            log(f"Restored {path.name} ({total} tweets)")
                            set_result(path)
                            st.rerun()
                        except FileNotFoundError as e:
                            log_error(str(e))
        with tab4:
            if not st.session_state.active_project:
                st.write("Select or create a project in 'Project' before comparing datasets.")
            else:
                project_dir = projects.select_project(st.session_state.active_project)
                available_datasets = project_prefixes(project_dir)
                if not available_datasets:
                    st.write("No datasets in this project yet.")
                else:
                    cmp_selected = st.multiselect(
                        "Datasets to compare (must be in the active project)",
                        available_datasets, key="cmp_selected",
                    )
                    st.caption("Compares metrics per dataset, tweets shared by all of them "
                               "(overlap by tweet id) and a timeline by hour/day/week/month.")
                    if st.button("Compare datasets", key="cmp_btn"):
                        if len(cmp_selected) < 2:
                            log_error("select at least 2 datasets to compare")
                        else:
                            try:
                                with st.spinner("Building comparison..."):
                                    html, path = compare.generate_comparison(
                                        project_dir, cmp_selected, log=log,
                                    )
                                set_result_report(html, path)
                            except (ValueError, FileNotFoundError) as e:
                                log_error(str(e))
        with tab5:
            if not st.session_state.active_project:
                st.write("Select or create a project in 'Project' before importing a dataset.")
            else:
                project_dir = projects.select_project(st.session_state.active_project)
                st.caption("Import a dataset extracted with another tool (e.g. Barri's) into the "
                           "active project, converting it to the t-hoarder-twscrape format.")
                st.button("Browse…", key="imp_browse", on_click=_browse_source_file,
                          help="Open a file dialog (only when the app runs locally)")
                _browse_err = st.session_state.pop("imp_browse_error", None)
                if _browse_err:
                    st.warning(f"File browser not available ({_browse_err}). Type the path manually.")
                imp_source = st.text_input(
                    "Source file path (.csv or .csv.gz to import) — or use Browse…", key="imp_source"
                ).strip()
                imp_dest = _strip_extension(st.text_input("Destination dataset", key="imp_dest").strip())
                _imp_kinds = {"Auto-detect": None, "Tweets (search)": "search", "User TL (users)": "users"}
                imp_kind = st.selectbox("Type", list(_imp_kinds), key="imp_kind")
                st.caption("Auto-detect: users in blocks → User TL; scattered → Tweets. "
                           "Requires at least id, date, username, text, reply_count, retweet_count, "
                           "like_count, quote_count, views_count, user_id, url (missing columns are "
                           "filled). Message/user IDs must be numeric text (float/scientific = corrupt).")
                if st.button("Import dataset"):
                    if not imp_source:
                        log_error("enter the source file path")
                    elif not imp_dest:
                        log_error("enter the destination dataset name")
                    else:
                        try:
                            with st.spinner("Importing dataset..."):
                                output_file, total, kind = utils.import_dataset(
                                    project_dir, imp_source, imp_dest,
                                    kind=_imp_kinds[imp_kind], log=log,
                                )
                            log(f"Imported {total} tweets (type {kind}) → {output_file.name}")
                            set_result(output_file)
                            st.rerun()
                        except Exception as e:
                            log_error(str(e))
        with tab6:
            if not st.session_state.active_project:
                st.write("Select or create a project in 'Project' before extracting locations.")
            else:
                loc_prefix = prefix_input(
                    "Dataset (dataset with the original tweets; generates {dataset}_loc.csv)",
                    "loc_prefix",
                )
                if st.button("Extract location"):
                    if not loc_prefix:
                        log_error("enter the Dataset")
                    else:
                        project_dir = projects.select_project(st.session_state.active_project)
                        try:
                            output_file = utils.extract_locations(project_dir, loc_prefix, log=log)
                            log(f"Result in {output_file}")
                            set_result(output_file)
                        except FileNotFoundError as e:
                            log_error(str(e))
        with tab7:
            if not st.session_state.active_project:
                st.write("Select or create a project in 'Project' before adding about data.")
            else:
                about_prefix = prefix_input(
                    "Dataset (adds the about_* columns of {dataset}_about.csv, from Download > About)",
                    "about_prefix",
                )
                if st.button("Add about data"):
                    if not about_prefix:
                        log_error("enter the Dataset")
                    else:
                        project_dir = projects.select_project(st.session_state.active_project)
                        try:
                            output_file = utils.add_about_to_dataset(project_dir, about_prefix, log=log)
                            log(f"Result in {output_file}")
                            set_result(output_file)
                        except FileNotFoundError as e:
                            log_error(str(e))

    elif section == "Graphs":
        if not st.session_state.active_project:
            st.write("Select or create a project in 'Project' before working with graphs.")
        else:
            project_dir = projects.select_project(st.session_state.active_project)
            import graphs as graphs_mod

            tab1, tab2, tab3, tab4 = st.tabs(
                ["Detect communities", "Generate graph", "Classify tweets", "Visualize graph"]
            )
            with tab1:
                dc_prefix = prefix_input("Dataset", "dc_prefix")
                dc_relation = st.selectbox(
                    "Relation (relation type)", ["RT", "replies", "quotes", "replies_RT", "quotes_RT"], key="dc_relation"
                )
                if st.button("Detect communities"):
                    if not dc_prefix:
                        log_error("enter the Dataset")
                    else:
                        try:
                            communities_file, users_file = graphs_mod.detect_communities(
                                project_dir, dc_prefix, dc_relation, log=log
                            )
                            set_result(communities_file, users_file)
                        except FileNotFoundError as e:
                            log_error(str(e))
            with tab2:
                gg_prefix = prefix_input("Dataset", "gg_prefix")
                gg_relation = st.selectbox(
                    "Relation (relation type)", ["RT", "replies", "quotes", "replies_RT", "quotes_RT"], key="gg_relation"
                )
                gg_format = st.selectbox("Format", ["gdf", "gexf"], key="gg_format")
                gg_include_communities = st.checkbox(
                    "Include communities (requires running 'Detect communities' first)",
                    value=True, key="gg_include_communities",
                )
                gg_include_locations = st.checkbox(
                    "Include locations (requires {prefix}_loc.csv, generated in Tools > Location)",
                    value=False, key="gg_include_locations",
                )
                gg_zoom = st.checkbox("Zoom (time window)", value=False, key="gg_zoom")
                gg_since = gg_until = None
                if gg_zoom:
                    zc1, zc2 = st.columns(2)
                    gg_since = zc1.text_input("From (UTC)", key="gg_since",
                                              placeholder="YYYY-mm-dd or YYYY-mm-dd HH:MM:SS").strip() or None
                    gg_until = zc2.text_input("To (UTC)", key="gg_until",
                                              placeholder="YYYY-mm-dd or YYYY-mm-dd HH:MM:SS").strip() or None
                    st.caption("Only the relations of that window (empty = no limit; a date without "
                               "time as To includes the whole day). RTs have no date of their own, so "
                               "they are filtered by the date of the retweeted tweet. Communities are "
                               "those of the full graph, so colors are comparable between zooms. "
                               "The file gets a _from-…_to-… suffix and does not overwrite the full graph.")
                if st.button("Generate graph"):
                    if not gg_prefix:
                        log_error("enter the Dataset")
                    else:
                        try:
                            graph_file = graphs_mod.generate_graph(
                                project_dir, gg_prefix, gg_relation, output_format=gg_format,
                                include_communities=gg_include_communities,
                                include_locations=gg_include_locations,
                                since=gg_since, until=gg_until, log=log,
                            )
                            log(f"Graph in {graph_file}")
                            set_result(graph_file)
                        except (FileNotFoundError, ValueError) as e:
                            log_error(str(e))
            with tab3:
                ct_prefix = prefix_input("Dataset", "ct_prefix")
                ct_relation = st.selectbox(
                    "Relation (relation type)", ["RT", "replies", "quotes", "replies_RT", "quotes_RT"], key="ct_relation"
                )
                if st.button("Classify tweets"):
                    if not ct_prefix:
                        log_error("enter the Dataset")
                    else:
                        try:
                            classified_file = graphs_mod.classify_tweets(
                                project_dir, ct_prefix, ct_relation, log=log
                            )
                            log(f"Result in {classified_file}")
                            set_result(classified_file)
                        except FileNotFoundError as e:
                            log_error(str(e))
            with tab4:
                available_graphs = sorted(
                    p.name for p in project_dir.glob("*.gdf")
                ) + sorted(p.name for p in project_dir.glob("*.gexf"))
                if not available_graphs:
                    st.write("No graph files (.gdf/.gexf) in this project yet.")
                else:
                    vg_file = st.selectbox("Select graph", available_graphs, key="vg_file")
                    vg_max_labels = st.slider(
                        "Max labels per community", min_value=1, max_value=50, value=10, key="vg_max_labels"
                    )
                    vg_iterations = st.slider(
                        "ForceAtlas2 iterations", min_value=100, max_value=2000, value=300, step=50,
                        key="vg_iterations",
                        help="The layout is computed in the browser in seconds. With LinLog mode "
                             "communities separate within a few hundred iterations.",
                    )
                    if st.button("Visualize graph"):
                        try:
                            view_data, communities_shown = graphs_mod.graph_view_data(
                                project_dir, vg_file,
                                max_labels_per_community=vg_max_labels, log=log,
                            )
                            log(f"Communities shown: {', '.join(communities_shown)}")
                            set_result_graph_html(graphs_mod.render_graph_html(
                                view_data, vg_iterations, Path(vg_file).stem,
                            ))
                        except (FileNotFoundError, ValueError) as e:
                            log_error(str(e))

    elif section == "Charts":
        chart_type = st.radio("Chart type", ["Tweets", "Users"], horizontal=True)
        if chart_type == "Tweets":
            if not st.session_state.active_project:
                st.write("Select or create a project in 'Project' before generating charts.")
            else:
                tg_source_label = st.radio(
                    "Tweets of", ["Tweets", "Comments", "Quotes"], horizontal=True,
                    key="tg_source",
                    help="Tweets: {dataset}.csv. Comments / Quotes: the replies or quotes "
                         "downloaded for the dataset ({dataset}_replies.csv / "
                         "{dataset}_quotes.csv); charts and report are saved as "
                         "{dataset}_replies / {dataset}_quotes. With Show communities, each "
                         "comment or quote takes its author's community from Detect "
                         "communities (any relation).",
                )
                tg_source = {"Tweets": "tweets", "Comments": "replies",
                             "Quotes": "quotes"}[tg_source_label]
                col_prefix, col_title = st.columns(2)
                with col_prefix:
                    # los comentarios y citas se bajan también de datasets de User TL
                    tg_prefix = prefix_input(
                        "Dataset", "tg_prefix",
                        kinds=("search",) if tg_source == "tweets" else _ALL_KINDS)
                with col_title:
                    tg_title = st.text_input("Base title", key="tg_title")

                tg_tz = st.selectbox("Time zone", TIME_ZONES, key="tg_tz")

                st.markdown("Show influencers with values equal or higher")
                col_reach, col_rts = st.columns(2)
                with col_reach:
                    tg_reach = st.number_input("Min reach", min_value=0, value=10000, key="tg_reach")
                with col_rts:
                    tg_rts = st.number_input("Min RTs", min_value=0, value=1000, key="tg_rts")

                col_comm_chk, col_comm_rel = st.columns([1, 2])
                with col_comm_chk:
                    tg_communities = st.checkbox("Show communities", key="tg_communities")
                with col_comm_rel:
                    tg_comm_relation = st.selectbox(
                        "Communities relation", ["RT", "replies", "quotes", "replies_RT", "quotes_RT"],
                        key="tg_comm_relation", disabled=not tg_communities,
                        label_visibility="collapsed",
                    )

                tg_about = st.checkbox(
                    "Show about (account country)", key="tg_about",
                    help="Cumulative tweets by the country the author's account is based in "
                         "(top 10), with and without RT amplification, and writing vs. "
                         "amplification by country (colored by continent), and suspicious profiles "
                         "(>= 5 username changes: account age vs. followers). Requires "
                         "{dataset}_about.csv (Download > About).",
                )

                tg_translate = st.checkbox(
                    "Translate word clouds", key="tg_translate",
                    help="Translates the words the cloud draws into Spanish, using the "
                         "dataset's majority language as the source. Needs a connection "
                         "the first time; after that it reuses "
                         "{dataset}_word_translations.csv",
                )

                col_topics_chk, col_topics_file = st.columns([1, 2])
                with col_topics_chk:
                    tg_topics = st.checkbox("Show topics", key="tg_topics")
                with col_topics_file:
                    tg_topics_file = st.text_input(
                        "Topics file (CSV columns: topics, color)", key="tg_topics_file", disabled=not tg_topics,
                        label_visibility="collapsed", placeholder="Topics file (CSV columns: topics, color)",
                    )

                col_events_chk, col_events_file = st.columns([1, 2])
                with col_events_chk:
                    tg_events = st.checkbox("Show events", key="tg_events")
                with col_events_file:
                    tg_events_file = st.text_input(
                        "Events file (CSV columns: date, event)", key="tg_events_file", disabled=not tg_events,
                        label_visibility="collapsed", placeholder="Events file (CSV columns: date, event)",
                    )

                tg_zoom = st.checkbox("Zoom", key="tg_zoom")
                tg_zoom_min, tg_zoom_max = "", ""
                if tg_zoom:
                    col_zoom_min, col_zoom_max = st.columns(2)
                    with col_zoom_min:
                        tg_zoom_min = st.text_input(
                            "Min date zoom (yyyy-mm-dd HH:MM:SS)", key="tg_zoom_min"
                        )
                    with col_zoom_max:
                        tg_zoom_max = st.text_input(
                            "Max date zoom (yyyy-mm-dd HH:MM:SS)", key="tg_zoom_max"
                        )

                col_btn_charts, col_btn_report = st.columns(2)
                tg_do_charts = col_btn_charts.button("Generate Tweets chart")
                tg_do_report = col_btn_report.button("Generate Tweets HTML report")
                if tg_do_charts or tg_do_report:
                    if not tg_prefix:
                        log_error("enter the Dataset")
                    elif tg_zoom and (not tg_zoom_min.strip() or not tg_zoom_max.strip()):
                        log_error("fill in 'Min date zoom' and 'Max date zoom' or uncheck 'Zoom'")
                    else:
                        try:
                            import charts as charts_mod

                            project_dir = projects.select_project(st.session_state.active_project)
                            chart_args = dict(
                                min_reach=tg_reach, min_RTs=tg_rts,
                                show_topics=tg_topics, topics_file=tg_topics_file,
                                translate_words=tg_translate,
                                show_events=tg_events, events_file=tg_events_file,
                                show_communities=tg_communities, communities_relation=tg_comm_relation,
                                show_about=tg_about, source=tg_source,
                                min_date_zoom=tg_zoom_min if tg_zoom else None,
                                max_date_zoom=tg_zoom_max if tg_zoom else None,
                                log=log,
                            )
                            if tg_do_charts:
                                with st.spinner("Generating charts..."):
                                    figs, image_path = charts_mod.generate_tweet_charts(
                                        project_dir, tg_prefix, tg_title or tg_prefix, tg_tz,
                                        **chart_args,
                                    )
                                log(f"Tweet Graph generated: {len(figs)} charts in {image_path}")
                                set_result_charts(figs, image_path)
                            else:
                                with st.spinner("Generating HTML report..."):
                                    report_html, report_path = charts_mod.generate_tweet_report(
                                        project_dir, tg_prefix, tg_title or tg_prefix, tg_tz,
                                        **chart_args,
                                    )
                                set_result_report(report_html, report_path)
                        except (FileNotFoundError, ValueError) as e:
                            log_error(str(e))
        else:
            if not st.session_state.active_project:
                st.write("Select or create a project in 'Project' before generating charts.")
            else:
                col_prefix, col_username = st.columns(2)
                with col_prefix:
                    ug_prefix = prefix_input("Dataset", "ug_prefix", kinds=("users",))
                with col_username:
                    ug_username = st.text_input("Username", key="ug_username").strip()

                ug_title = st.text_input("Base title", key="ug_title")
                ug_tz = st.selectbox("Time zone", TIME_ZONES, key="ug_tz")

                ug_translate = st.checkbox(
                    "Translate word clouds", key="ug_translate",
                    help="Translates the words the cloud draws into Spanish, using the "
                         "dataset's majority language as the source. Needs a connection "
                         "the first time; after that it reuses "
                         "{dataset}_word_translations.csv",
                )

                col_topics_chk, col_topics_file = st.columns([1, 2])
                with col_topics_chk:
                    ug_topics = st.checkbox("Show topics", key="ug_topics")
                with col_topics_file:
                    ug_topics_file = st.text_input(
                        "Topics file (CSV columns: topics, color)", key="ug_topics_file", disabled=not ug_topics,
                        label_visibility="collapsed", placeholder="Topics file (CSV columns: topics, color)",
                    )

                col_events_chk, col_events_file = st.columns([1, 2])
                with col_events_chk:
                    ug_events = st.checkbox("Show events", key="ug_events")
                with col_events_file:
                    ug_events_file = st.text_input(
                        "Events file (CSV columns: date, event)", key="ug_events_file", disabled=not ug_events,
                        label_visibility="collapsed", placeholder="Events file (CSV columns: date, event)",
                    )

                col_btn_charts, col_btn_report = st.columns(2)
                ug_do_charts = col_btn_charts.button("Generate User chart")
                ug_do_report = col_btn_report.button("Generate User HTML report")
                if ug_do_charts or ug_do_report:
                    if not ug_prefix or not ug_username:
                        log_error("enter the Dataset and Username")
                    else:
                        try:
                            import charts as charts_mod

                            project_dir = projects.select_project(st.session_state.active_project)
                            chart_args = dict(
                                show_topics=ug_topics, topics_file=ug_topics_file,
                                translate_words=ug_translate,
                                show_events=ug_events, events_file=ug_events_file,
                                log=log,
                            )
                            if ug_do_charts:
                                with st.spinner("Generating charts..."):
                                    figs, image_path = charts_mod.generate_user_charts(
                                        project_dir, ug_prefix, ug_username, ug_title or ug_username, ug_tz,
                                        **chart_args,
                                    )
                                log(f"User Graph generated: {len(figs)} charts in {image_path}")
                                set_result_charts(figs, image_path)
                            else:
                                with st.spinner("Generating HTML report..."):
                                    report_html, report_path = charts_mod.generate_user_report(
                                        project_dir, ug_prefix, ug_username, ug_title or ug_username, ug_tz,
                                        **chart_args,
                                    )
                                set_result_report(report_html, report_path)
                        except (FileNotFoundError, ValueError) as e:
                            log_error(str(e))

    elif section == "Help":
        st.markdown("**User guide**")
        st.radio("Language", list(GUIDE_PATHS), horizontal=True, key="help_lang")
        guide_md = _load_guide(_guide_lang())
        if guide_md:
            chapters = _guide_chapters(guide_md)
            titles = [_FULL_GUIDE] + [t for t, _ in chapters]
            # los botones ◀/▶ del panel de lectura no pueden tocar help_chapter
            # directamente (el radio ya está instanciado en esa pasada): dejan
            # el valor en _pending y se aplica aquí, antes de crear el radio
            pending = st.session_state.pop("help_chapter_pending", None)
            pending_part = st.session_state.pop("help_part_pending", None)
            if pending in titles:
                st.session_state.help_chapter = pending
            if st.session_state.get("help_chapter") not in titles:
                st.session_state.help_chapter = _FULL_GUIDE
            st.radio("Section", titles, key="help_chapter")
            # capítulos con partes ('### '): segundo selector, misma mecánica
            choice = st.session_state.help_chapter
            parts = _guide_parts(dict(chapters).get(choice, "")) if choice != _FULL_GUIDE else []
            if len(parts) > 1:
                part_titles = [t for t, _ in parts]
                if pending_part in part_titles:
                    st.session_state.help_part = pending_part
                if st.session_state.get("help_part") not in part_titles:
                    st.session_state.help_part = part_titles[0]
                st.radio("Part", part_titles, key="help_part")
        st.caption("The guide is shown in the results panel.")
        st.markdown(f"[Open it on GitHub]({GUIDE_URLS[_guide_lang()]})")

with context_col:
    st.markdown("### Context")
    n_accounts = sum(1 for a in st.session_state.get("active_accounts", []) if a.get("active"))
    project_label = st.session_state.active_project or "ninguno"
    st.write(f"**Active accounts:** {n_accounts}")
    st.write(f"**Active project:** {project_label}")

    if st.session_state.active_project:
        project_dir = projects.select_project(st.session_state.active_project)
        prefixes = project_prefixes(project_dir)
        if prefixes:
            st.caption("Datasets and their context log:")
            # alto fijo con scroll propio: con muchos datasets la lista alargaba
            # toda la página y la consola quedaba lejísimos
            with st.container(height=420):
                for prefix in prefixes:
                    with st.expander(prefix):
                        log_df = context.get_log(project_dir, prefix)
                        if log_df is not None and not log_df.empty:
                            st.dataframe(log_df, use_container_width=True, hide_index=True)
                        else:
                            st.caption("No operations recorded.")

with right:
    if st.session_state.section == "Help":
        # La guía se muestra aquí en vez de los resultados; al volver a otra
        # sección los resultados anteriores siguen en session_state y reaparecen
        st.markdown("### User guide")
        guide_md = _load_guide(_guide_lang())
        if guide_md is None:
            st.error(f"Guide not found: {GUIDE_PATHS[_guide_lang()]}")
        else:
            choice = st.session_state.get("help_chapter", _FULL_GUIDE)
            chapters = _guide_chapters(guide_md)
            titles = [t for t, _ in chapters]
            if choice in titles:
                # secuencia plana de lectura: (capítulo, parte o None, texto);
                # ◀/▶ la recorren, cruzando de capítulo cuando se acaban las partes
                flat = []
                for t, chap in chapters:
                    ps = _guide_parts(chap)
                    if len(ps) > 1:
                        flat += [(t, pt, ptext) for pt, ptext in ps]
                    else:
                        flat.append((t, None, chap))
                parts = _guide_parts(chapters[titles.index(choice)][1])
                if len(parts) > 1:
                    ptitles = [t for t, _ in parts]
                    p = st.session_state.get("help_part")
                    pidx = ptitles.index(p) if p in ptitles else 0
                    cur = (choice, ptitles[pidx])
                    st.markdown(parts[pidx][1], unsafe_allow_html=True)
                else:
                    cur = (choice, None)
                    st.markdown(chapters[titles.index(choice)][1], unsafe_allow_html=True)
                fidx = [(c, p) for c, p, _ in flat].index(cur)

                def _flat_label(i):
                    c, p, _ = flat[i]
                    return f"{c} · {p}" if p else c

                def _flat_goto(i):
                    c, p, _ = flat[i]
                    st.session_state.help_chapter_pending = c
                    if p:
                        st.session_state.help_part_pending = p

                st.divider()
                col_prev, col_next = st.columns(2)
                if fidx > 0 and col_prev.button(f"◀ {_flat_label(fidx - 1)}", key="help_prev"):
                    _flat_goto(fidx - 1)
                    st.rerun()
                if fidx < len(flat) - 1 and col_next.button(f"{_flat_label(fidx + 1)} ▶", key="help_next"):
                    _flat_goto(fidx + 1)
                    st.rerun()
            else:
                st.markdown(guide_md, unsafe_allow_html=True)
        st.stop()
    st.markdown("### Results")
    error_msg = st.session_state.get("last_error")
    graph_html = st.session_state.get("graph_html")
    chart_figures = st.session_state.get("chart_figures")
    report_html = st.session_state.get("report_html")
    result_df = st.session_state.get("last_result_df")
    result_file = st.session_state.get("last_result_file")
    if error_msg or chart_figures or result_df is not None or graph_html or report_html or result_file:
        if st.button("Clear results"):
            clear_results()
            st.rerun()

    if error_msg:
        st.error(error_msg)
    elif report_html:
        report_path = st.session_state.get("report_path", "")
        st.caption(f"Report saved to: {report_path}")
        st.download_button(
            "Download HTML report", data=report_html,
            file_name=Path(report_path).name or "informe.html", mime="text/html",
        )
        st_components.html(report_html, height=800, scrolling=True)
    elif chart_figures:
        st.caption(f"Charts saved to: {st.session_state.get('chart_figures_path', '')}")
        # Carrusel: una gráfica cada vez, con botones para pasar de una a otra
        chart_names = list(chart_figures.keys())
        idx = st.session_state.get("chart_carousel_idx", 0) % len(chart_names)
        col_prev, col_title, col_next = st.columns([1, 6, 1])
        if col_prev.button("◀", key="chart_prev", disabled=len(chart_names) == 1):
            idx = (idx - 1) % len(chart_names)
            st.session_state.chart_carousel_idx = idx
        if col_next.button("▶", key="chart_next", disabled=len(chart_names) == 1):
            idx = (idx + 1) % len(chart_names)
            st.session_state.chart_carousel_idx = idx
        col_title.markdown(
            f"<div style='text-align: center'><b>{chart_names[idx]}</b> ({idx + 1}/{len(chart_names)})</div>",
            unsafe_allow_html=True,
        )
        st.pyplot(chart_figures[chart_names[idx]], width="content")
    elif result_df is not None:
        st.caption(st.session_state.get("last_result_df_title", ""))
        st.dataframe(result_df, use_container_width=True)
    elif graph_html:
        # Visor interactivo sigma.js; el botón "Descargar PNG" va dentro del propio visor
        st_components.html(graph_html, height=660)
    elif result_file and Path(result_file).exists():
        def _preview_file(path):
            st.caption(str(path))
            if Path(path).suffix.lower() == ".csv":
                with open(path, encoding="utf-8") as f:
                    n_rows = sum(1 for _ in f) - 1
                preview_df = pd.read_csv(path, nrows=50, encoding="utf-8")
                if n_rows > 50:
                    st.write(f"{n_rows} rows (showing first 50)")
                else:
                    st.write(f"{n_rows} rows")
                st.dataframe(preview_df, use_container_width=preview_df.shape[1] > 3)
            else:
                with open(path, encoding="utf-8") as f:
                    preview_lines = [next(f, "") for _ in range(50)]
                st.write("Non-tabular file (showing first 50 lines)")
                st.code("".join(preview_lines), language="text")

        _preview_file(result_file)
        result_file2 = st.session_state.get("last_result_file2")
        if result_file2 and Path(result_file2).exists():
            st.divider()
            _preview_file(result_file2)
    else:
        st.write("Tables, charts or generated files will appear here depending on the action.")
