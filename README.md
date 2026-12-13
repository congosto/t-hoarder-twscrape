<p align="center">
  <img src="logo_t-hoarder.png" alt="t-hoarder_twscraper" width="90">
</p>

<h1 align="center">t-hoarder-twscrape</h1>

<p align="center">
  App de <a href="https://streamlit.io">Streamlit</a> para recoger, explorar y
  analizar datos de Twitter/X con <a href="https://github.com/vladkens/twscrape">twscrape</a>.
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: GPL-3.0" src="https://img.shields.io/badge/License-GPLv3-blue.svg"></a>
</p>

<p align="center">
  <b>Español</b> · <a href="README.en.md">English</a>
</p>

---

## Qué es

**t-hoarder-twscrape** es una interfaz gráfica para descargar tweets y perfiles de
Twitter/X mediante [twscrape](https://github.com/vladkens/twscrape) y trabajar con
esos datos sin salir de la app: organizarlos por proyectos, explorarlos en un
dashboard interactivo, generar gráficas de actividad y construir grafos de
retweets/menciones con detección de comunidades.

Es la evolución de la familia de herramientas **t-hoarder**, adaptada al scraping
con twscrape.

## Características

La app se organiza en secciones (barra superior):

✅ **Project** — crea y selecciona el proyecto de trabajo; cada proyecto agrupa sus datasets.  
✅ **Download** — descargas con twscrape: búsqueda histórica (*Search*), timeline de usuario (*User TL*), retweets y respuestas de un dataset, y la página *About* de los perfiles (país de la cuenta, desde dónde se conecta, cambios de nombre de usuario, verificación de identidad) de sus autores.  
✅ **Dashboard** — dashboard interactivo (HTML autocontenido) para explorar un dataset: KPIs, ritmo de publicación, mapa de calor de métricas y tabla filtrable.  
✅ **Tools** — *Merge datasets* (unir y deduplicar), *Clean dataset* (limpieza por idioma/criterios), *Restore dataset* (volver a una versión anterior), *Compare datasets*, *Import dataset* (de otras herramientas), *Location* (geocodificación offline de los perfiles) y *About accounts* (añadir los datos *About* al dataset), con contexto append-only que conserva el historial.  
✅ **Graphs** — detección de comunidades, generación de grafos (GDF/GEXF) con atributos de nodo (comunidad, metadatos de usuario, idioma y localización), clasificación de tweets por comunidad y visor interactivo con ForceAtlas2 en el navegador.  
✅ **Charts** — gráficas de análisis para tweets y para perfiles de usuario.  
✅ **Settings** — gestión de cuentas de twscrape (alta, activas, borrado).

## Guía de uso

La guía completa, sección por sección (estructura de la app, proyectos,
descargas, dashboard, herramientas, grafos, gráficas y cuentas), está en
**[docs/guia-de-uso.md](docs/guia-de-uso.md)** — y también dentro de la
propia app, en el botón **Help**.

## Requisitos

- **Python 3.11+** (desarrollada sobre 3.13).
- Una o varias **cuentas de Twitter/X** para que twscrape pueda autenticarse.

## Instalación

Esta guía está pensada para que la pueda seguir cualquier persona, sin dar por
sabido el uso de la terminal. Son cuatro pasos: instalar Python, descargar la
app, instalar sus dependencias y arrancarla.

> 🎬 **¿Prefieres verlo?** Estos vídeos recorren la instalación paso a paso. Pulsa la imagen para reproducirlo.

<table>
  <tr>
    <td align="center" width="50%">
      <a href="https://congosto.github.io/media/instalacion_windows.mp4"><img src="docs/img/videos/instalacion_windows.jpg" alt="Instalación en Windows" width="400"></a><br>
      <sub><b>Instalación en Windows</b> · 3:07</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://congosto.github.io/media/instalacion_mac.mp4"><img src="docs/img/videos/instalacion_mac.jpg" alt="Instalación en macOS" width="400"></a><br>
      <sub><b>Instalación en macOS</b> · 4:06</sub>
    </td>
  </tr>
</table>

### Paso 1 · Instalar Python

La app funciona con **Python 3.11 o superior**.

1. Ve a [python.org/downloads](https://www.python.org/downloads/) y descarga el instalador para tu sistema.
2. Ejecuta el instalador.
3. **⚠️ Muy importante (Windows):** en la primera pantalla del instalador, marca la casilla **«Add python.exe to PATH»** antes de pulsar «Install Now». Si no la marcas, los comandos siguientes no funcionarán.
4. Termina la instalación.
5. **macOS:** una vez instalado, abre la carpeta `/Aplicaciones/Python 3.13/` (o la
   de la versión que hayas instalado) y haz doble clic en
   **`Install Certificates.command`**. Sin ese paso pueden aparecer errores de
   SSL o de certificados al instalar las dependencias.

Para comprobar que quedó bien instalado, abre una terminal (ver Paso 3) y escribe:

```bash
python --version
```

Debe responder algo como `Python 3.13.x`. (En macOS/Linux puede que tengas que
escribir `python3` en lugar de `python`.)

> **⚠️ macOS:** en el Mac el comando es `python3`, y no hay `pip` a secas
> (o, si lo hay, puede ser de otro Python). Por eso, en los pasos siguientes
> se usa siempre `python3 -m ...`: así pip y Streamlit van con el mismo Python
> que acabas de comprobar. Ese Python debe ser **3.10 o superior**; si
> `python3 --version` responde 3.9, es el que trae el Mac de serie, y hay que
> instalar uno nuevo desde python.org.

### Paso 2 · Descargar la app

Tienes dos maneras. Si no usas git, elige la **Opción A**.

**Opción A · Descargar el ZIP (la más sencilla, sin git)**

1. Abre la [página del proyecto en GitHub](https://github.com/congosto/t-hoarder-twscrape).
2. Pulsa el botón verde **« Code »** y luego **« Download ZIP »**.
3. Descomprime el archivo `.zip` donde quieras tenerlo. Se creará una carpeta llamada algo como `t-hoarder-twscrape-main`.

> **⚠️ Importante — dónde colocar la carpeta:** elige una ruta cuyas carpetas
> **no contengan espacios, ni acentos, ni caracteres especiales** (`ñ`, `á`,
> `#`, `&`…). Rutas con esos caracteres dan problemas al ejecutar la app. Por
> ejemplo, evita `C:\Users\José Ramón\Escritorio\...` y usa algo como
> `C:\apps\t-hoarder-twscrape`.

**Opción B · Clonar con git** (si ya usas git)

```bash
git clone https://github.com/congosto/t-hoarder-twscrape.git
```

### Paso 3 · Abrir una terminal dentro de la carpeta de la app

Necesitas abrir una terminal **situada en la carpeta** que acabas de descargar
(la que contiene las carpetas `app` y `scripts`).

- **Windows:** abre esa carpeta en el Explorador de archivos, haz clic en la barra de direcciones (arriba), escribe `powershell` y pulsa Enter. Se abrirá una terminal ya colocada en esa carpeta.
- **macOS:** abre la app **Terminal**, escribe `cd ` (con un espacio al final) y arrastra la carpeta sobre la ventana de Terminal; pulsa Enter.
- **Linux:** haz clic derecho dentro de la carpeta y elige «Abrir un terminal aquí» (o usa `cd` hasta la carpeta).

### Paso 4 · Instalar las dependencias

En la misma terminal del Paso 3, copia y pega este comando:

```bash
pip install -r requirements.txt
```

**En macOS**, usa en su lugar:

```bash
python3 -m pip install -r requirements.txt
```

> Si pip responde `No matching distribution found for twscrape`, no es que la
> librería no exista: estás instalando con un Python anterior a 3.10 (ver la
> nota del Paso 1). Si responde `externally-managed-environment` (Python de
> Homebrew), crea antes un entorno virtual con `python3 -m venv .venv` y
> actívalo con `source .venv/bin/activate`; después repite la instalación.

Esto descarga e instala las librerías que la app necesita (Streamlit, pandas,
matplotlib, twscrape…). Tarda un poco la primera vez; solo hay que hacerlo una
vez. Son librerías habituales, así que no interfieren con otros programas.

> Las stopwords de NLTK (usadas en las nubes de palabras) se descargan solas la
> primera vez que se generan esas gráficas.

## Ejecución

En la terminal (situada en la carpeta de la app, Paso 3), arranca la app:

```bash
streamlit run app/app.py
```

**En macOS**, arráncala con el mismo Python con el que instalaste las
dependencias:

```bash
python3 -m streamlit run app/app.py
```

(Si al arrancar aparece `No module named 'twscrape'`, la app se está
ejecutando con otro Python distinto del de la instalación.)

Se abrirá sola en tu navegador (si no, entra a `http://localhost:8501`). Para
**parar** la app, vuelve a la terminal y pulsa `Ctrl + C`.

Cada vez que quieras volver a usarla, repite solo este último paso: abre la
terminal en la carpeta de la app (Paso 3) y ejecuta `streamlit run app/app.py`.

> **Atajo en Windows:** el repositorio incluye `restart_app.ps1`, que cierra
> cualquier instancia previa y arranca la app. Haz clic derecho sobre él →
> «Ejecutar con PowerShell».

### Crear un acceso directo con icono (opcional)

Para no tener que abrir la terminal cada vez, puedes crear un acceso directo con
el icono de t-hoarder y arrancar la app con un doble clic.

> 🎬 En vídeo:

<table>
  <tr>
    <td align="center" width="50%">
      <a href="https://congosto.github.io/media/icono_windows.mp4"><img src="docs/img/videos/icono_windows.jpg" alt="Acceso directo en Windows" width="400"></a><br>
      <sub><b>Acceso directo en Windows</b> · 1:45</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://congosto.github.io/media/icono_mac.mp4"><img src="docs/img/videos/icono_mac.jpg" alt="Acceso directo en macOS" width="400"></a><br>
      <sub><b>Acceso directo en macOS</b> · 1:58</sub>
    </td>
  </tr>
</table>

**Windows**

1. Clic derecho en el Escritorio (o donde quieras) → **Nuevo → Acceso directo**.
2. En «Escribe la ubicación del elemento», pega lo siguiente, sustituyendo `RUTA` por la ruta real de tu carpeta:
   ```
   powershell.exe -ExecutionPolicy Bypass -File "RUTA\restart_app.ps1"
   ```
3. Ponle un nombre (por ejemplo `t-hoarder-twscrape`) y pulsa «Finalizar».
4. Clic derecho en el acceso directo → **Propiedades** → botón **«Cambiar icono…»** → **«Examinar…»** → selecciona el archivo **`t-hoarder.ico`** de la carpeta de la app → Aceptar.

**macOS**

1. Abre Terminal en la carpeta de la app (Paso 3 de la instalación) y pega
   estas dos líneas. La primera crea el archivo `t-hoarder.command`, que
   arranca la app; la segunda le da permiso de ejecución:
   ```bash
   printf '#!/bin/bash\ncd "$(dirname "$0")"\npython3 -m streamlit run app/app.py\n' > t-hoarder.command
   chmod +x t-hoarder.command
   ```
   Ya puedes arrancar la app con doble clic sobre `t-hoarder.command`: se abre
   una ventana de Terminal (no la cierres mientras uses la app) y después el
   navegador. (Mejor no crearlo con TextEdit: lo guarda como texto enriquecido
   o con extensión `.txt`, y entonces no funciona.)
2. Para el icono: abre `logo_t-hoarder.png` en Vista Previa y cópialo
   (**Cmd + C**). Selecciona `t-hoarder.command` en el Finder, pulsa
   **Cmd + I** (Obtener información), haz clic en el icono pequeño de arriba a
   la izquierda de esa ventana y pega (**Cmd + V**).
3. Para tenerlo en el Escritorio: clic derecho sobre `t-hoarder.command` →
   **Crear alias** y arrastra el alias al Escritorio. Conserva el icono.

**Linux**

1. En la carpeta de la app, crea un archivo `t-hoarder.desktop` con este contenido, sustituyendo `RUTA` por la ruta real de tu carpeta:
   ```ini
   [Desktop Entry]
   Type=Application
   Name=t-hoarder-twscrape
   Exec=bash -c "cd 'RUTA' && streamlit run app/app.py"
   Icon=RUTA/logo_t-hoarder.png
   Terminal=true
   ```
2. Márcalo como ejecutable (clic derecho → Propiedades → Permisos → «Permitir ejecutar como programa», o `chmod +x t-hoarder.desktop`). Según el escritorio, puede que la primera vez tengas que confirmar «Permitir lanzar».

## Configuración de cuentas

twscrape necesita al menos una cuenta **autenticada y con cookies** para poder
descargar datos. Si se dan de alta más cuentas, las irá rotando para repartir la
cuota de peticiones. Recomendaciones:

- Un **pool de 5 cuentas o más**.
- **No usar tu cuenta personal**, por si en algún momento hubiera un bloqueo por parte de Twitter/X.
- Es preferible que las cuentas tengan **cierta antigüedad y actividad**.
- **Cada cuenta con su propia sesión**: si dos cuentas se dan de alta con las mismas cookies, para X son la misma y comparten cuota, así que el pool rinde menos de lo que parece. Al copiar las cookies de una cuenta, **no cierres la sesión** en el navegador después (basta con cerrar la ventana, mejor si es privada): cerrar sesión invalida esas cookies.

El paso a paso para obtener las cookies y dar de alta las cuentas está en la
[guía de uso](docs/guia-de-uso.md#settings), y también en este vídeo:

<p align="center">
  <a href="https://congosto.github.io/media/cookies_cuentas.mp4"><img src="docs/img/videos/cookies_cuentas.jpg" alt="Obtener las cookies y dar de alta una cuenta" width="400"></a><br>
  <sub><b>Obtener las cookies y dar de alta una cuenta</b> · 3:20</sub>
</p>

### Si tienes la app en Dropbox / OneDrive (error «disk I/O error»)

La base de datos de cuentas es un fichero SQLite (`accounts.db`). Si la carpeta
de la app está dentro de un **sincronizador de archivos** (Dropbox, OneDrive,
Google Drive…), este puede bloquear el fichero justo mientras la app escribe en
él. En descargas con muchas escrituras seguidas —sobre todo **Retweets**— eso
provoca el error:

```
sqlite3.OperationalError: disk I/O error
```

**Solución:** guardar `accounts.db` en una carpeta que **no** se sincronice. Para
ello, define la variable de entorno **`THOARDER_ACCOUNTS_DB`** con la **carpeta**
(no el fichero) donde quieres que viva la base de datos; la app creará
`accounts.db` dentro. Si la variable no existe, la base de datos se queda en la
carpeta principal de la app (`accounts.db`, junto a `README.md`).

En **Windows** (PowerShell), una vez:

```powershell
setx THOARDER_ACCOUNTS_DB "C:\Users\TU_USUARIO\t-hoarder_twscraper"
```

En **macOS / Linux**, añade a `~/.bashrc` o `~/.zshrc`:

```bash
export THOARDER_ACCOUNTS_DB="$HOME/t-hoarder_twscraper"
```

Cierra y vuelve a abrir la terminal (y la app) para que tome el cambio. Si ya
tenías cuentas dadas de alta, copia tu `accounts.db` anterior a esa carpeta para
no tener que volver a añadirlas.

> **Si arrancabas la app desde la carpeta `app\`:** las versiones anteriores
> guardaban entonces las cuentas en `app\accounts.db`. Ahora la app las mueve
> sola a la carpeta principal la primera vez que arranca. Si ya había un
> `accounts.db` en la carpeta principal, la app usa ese y muestra un aviso con la
> ruta del antiguo, por si te falta alguna cuenta.

## Estructura del repo

```
app/          App Streamlit (app.py)
scripts/      Módulos de scraping y lógica (accounts, download, scraping,
              projects, context, graphs, charts, dashboard, utils…)
docs/         Guía de uso (español e inglés)
requirements.txt   Dependencias de Python
logo_t-hoarder.png / t-hoarder.ico   Marca de la app
```

Los datos recogidos (`data/`), las credenciales de twscrape (`accounts.db`) y las
notas internas de desarrollo no forman parte del repositorio.

## Agradecimientos

- [**vladkens**](https://github.com/vladkens) por su librería [twscrape](https://github.com/vladkens/twscrape).
- **Agustín Nieto** ([@agusnieto77](https://github.com/agusnieto77)) por su librería [twscraper](https://github.com/agusnieto77/twscraper), que me sirvió de base para el uso de twscrape.
- **Marcelino Madrigal** ([@soymmadrigal](https://github.com/soymmadrigal)) y **Javier Barriuso** ([@barripdmx](https://github.com/barripdmx)) por servirme de base sus diseños de dashboards y por toda su ayuda.

## Licencia

Distribuido bajo la **GNU General Public License v3.0**. Ver [LICENSE](LICENSE).

Copyright (C) 2026 María Luz Congosto ([@congosto](https://github.com/congosto)).

> **Uso responsable:** esta herramienta hace scraping de Twitter/X, lo que puede
> ir en contra de los términos de servicio de la plataforma. Úsala de forma
> responsable, para investigación y análisis, y bajo tu propia responsabilidad.
