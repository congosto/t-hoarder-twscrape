<p align="center">
  <img src="../logo_t-hoarder.png" alt="t-hoarder-twscrape" width="90">
</p>

<h1 align="center">Guía de uso</h1>

<p align="center">
  <b>Español</b> · <a href="user-guide.en.md">English</a>
</p>

---

**Índice** ·
[Estructura](#estructura-de-t-hoarder-twscrape) ·
[Project](#project) ·
[Download](#download) ·
[Dashboard](#dashboard) ·
[Tools](#tools) ·
[Graphs](#graphs) ·
[Charts](#charts) ·
[Settings](#settings)

## Estructura de t-hoarder-twscrape

La pantalla de la app se organiza en cinco zonas fijas, iguales en todas las
secciones. Una vez entendida esta estructura, todas las funciones se manejan de
la misma manera: se elige la función arriba, se rellena el formulario a la
izquierda, se lanza la operación y el resultado aparece en el centro.

```
┌──────────────────────────────────────────────────────────────────────────────┐
│  logo · t-hoarder-twscrape                                                   │
│  [Project] [Download] [Dashboard] [Tools] [Graphs] [Charts] [Settings] [Help]│
├────────────────┬────────────────────────────────────────────┬────────────────┤
│  Sub-funciones │                                            │  Contexto de   │
│  Formulario    │                 Resultados                 │  ejecución     │
│  de datos      │                                            │                │
│  [Ejecutar]    │                                            │                │
├────────────────┴────────────────────────────────────────────┴────────────────┤
│  Consola de ejecución                                                        │
└──────────────────────────────────────────────────────────────────────────────┘
```

![La app con sus cinco zonas: menú superior, formulario a la izquierda, resultados en el centro (un dashboard), contexto a la derecha y consola abajo](img/app_overview.png)

### Parte superior · Menú de funciones

Una fila de botones da acceso a las funciones de la app:

- **Project** — crear y seleccionar el proyecto de trabajo.
- **Download** — descargas de datos con twscrape.
- **Dashboard** — dashboard interactivo de un dataset.
- **Tools** — utilidades sobre datasets (unir, limpiar, comparar…).
- **Graphs** — grafos de relaciones y detección de comunidades.
- **Charts** — gráficas de análisis de tweets y de perfiles.
- **Settings** — gestión de las cuentas de twscrape.
- **Help** — esta guía de uso, mostrada dentro de la propia app.

Al arrancar, la sección seleccionada es **Project**: lo primero es siempre
elegir (o crear) el proyecto sobre el que se va a trabajar.

### Parte izquierda · Sub-funciones y formulario

Cada función se divide en **sub-funciones** (por ejemplo, Download ofrece
Search, User TL, Retweets, Comments, Quotes y About). Al elegir una
sub-función, esta zona muestra su **formulario de entrada de datos** y, al
final, el **botón que lanza la operación**.

### Parte central · Resultados

Aquí aparece el resultado de la operación ejecutada: una tabla con los datos
generados, las gráficas de Charts (en modo carrusel, una cada vez), el
dashboard o los informes HTML embebidos, o el visor interactivo de grafos.
Cuando el resultado es un fichero, se muestra una vista previa y, si procede,
un botón para descargarlo. El botón **«Borrar resultados»** limpia el panel.

### Parte derecha · Contexto de ejecución

Resume la situación de trabajo actual:

- Las **cuentas activas** de twscrape.
- El **proyecto activo**.
- Las **descargas con contexto guardado** del proyecto: una entrada por
  dataset, expandible para ver el detalle de su descarga (query o usuarios,
  fechas, producto, frecuencia).

### Parte inferior · Consola de ejecución

Muestra el progreso de la operación en curso, un mensaje por línea, según se
va ejecutando. Los errores se resaltan en rojo. En las operaciones largas
(descargas), es la forma de seguir por dónde va el proceso.

## Project

Para organizar los datos, la app propone el concepto de **proyecto**: un
proyecto agrupa un conjunto de datasets relacionados (por ejemplo, todas las
descargas sobre un mismo tema o evento). En disco, cada proyecto es
simplemente una carpeta dentro de `data/` con su nombre, y todos los ficheros
de sus datasets viven ahí.

El número de datasets por proyecto no está limitado, aunque si hay demasiados
puede resultar incómodo trabajar con ellos. Queda al criterio de cada uno la
forma de organizarse.

**Lo primero, siempre**: la app arranca en esta sección porque, antes de
descargar o analizar nada, hay que tener un proyecto activo — crear uno nuevo
o seleccionar uno existente.

- **Select project** — selecciona el proyecto de trabajo en un desplegable
  con los proyectos activos, ordenados por actividad (el que tuvo movimiento
  más recientemente, primero). Al seleccionarlo, en la ventana de Contexto
  (parte derecha) aparecen, además del número de cuentas activas, el proyecto
  activo y sus datasets con su contexto (cada uno expandible para ver el
  detalle de sus descargas). A partir de ese momento se trabaja **solo con
  los datos de ese proyecto**: los desplegables de Dataset del resto de
  secciones listan únicamente sus datasets.

- **New project** — crea un proyecto nuevo, lo que equivale a crear la
  carpeta `data/{nombre}`. El proyecto recién creado queda además **activado
  como proyecto de trabajo**, así que se puede ir directamente a Download a
  llenarlo de datos. El nombre no puede estar vacío ni contener caracteres no
  válidos para una carpeta (`\ / : * ? " < > |`); si ya existe un proyecto
  con ese nombre (activo o desactivado), la consola avisa del error.

- **Active projects** — muestra en el panel de resultados la lista de los
  proyectos existentes (los activos).

- **Deactivate project** — permite **archivar** un proyecto que no se está
  usando con frecuencia, para que la lista de proyectos activos no crezca
  demasiado. **Nunca borra nada**: solo mueve la carpeta del proyecto de
  `data/{proyecto}` a `data/desactivated/{proyecto}`, con todos sus datos
  intactos. Si el proyecto archivado era el activo, deja de estarlo (habrá
  que seleccionar otro o reactivarlo).

- **Reactivate project** — el camino de vuelta: pasa un proyecto desactivado
  al grupo de proyectos activos (mueve su carpeta de `data/desactivated/` de
  nuevo a `data/`) y lo deja **seleccionado como proyecto de trabajo**.

## Download

Esta sección descarga datos de Twitter/X mediante twscrape. Antes de entrar
en las opciones conviene entender cuatro conceptos que explican por qué las
descargas funcionan como funcionan.

### Conceptos previos

- **Rate limit** — X limita las peticiones que acepta de cada cuenta, por
  operación y en ciclos de **15 minutos**. En la búsqueda, la cuota ronda las
  50 peticiones por ciclo y cada petición trae una página de ~20 tweets: unos
  **900–1.000 tweets por cuenta cada 15 minutos**. No es una cifra fija ni
  documentada: X la anuncia en cada respuesta y puede cambiarla; twscrape
  simplemente la obedece. Por eso la app pide como máximo ~900 tweets por
  consulta y espacia las peticiones: medio segundo entre las páginas de una
  consulta y un segundo entre consultas. Quemar la cuota en ráfaga solo
  consigue que X devuelva respuestas vacías o que Cloudflare bloquee la IP
  (error 429). Si aun así llega un bloqueo, la consulta se reintenta tras 1
  y 2 minutos; si persiste, la descarga se para sin dar la ventana por
  completa y se reanuda al relanzarla.

- **Pool de cuentas** — cuando una cuenta agota su cuota para una operación,
  twscrape la deja en reserva hasta que X la desbloquea y **continúa con otra
  cuenta activa** del pool, de forma transparente. Cuantas más cuentas dadas
  de alta (ver *Settings*), más caudal de descarga; con un pool de 5 o más se
  trabaja con comodidad.

- **Por qué las descargas van delimitadas entre fechas** — el buscador de X
  no devuelve todo lo que existe de una consulta: cada búsqueda tiene una
  profundidad limitada. Para no perder tweets, la app trocea el periodo
  pedido en **ventanas de tiempo** (la *frequency*: mes, semana, día, horas…)
  y lanza una consulta por ventana. Si aun así una ventana devuelve tantos
  tweets que roza el techo del buscador (500 o más), ese tramo puede estar
  incompleto: es lo que llamamos **overflow**, y la app lo detecta y lo
  gestiona (cómo, depende del modo de descarga; ver *Search*).

- **Product: Top y Latest** — X ofrece dos productos de búsqueda, los mismos
  que las pestañas de su buscador web:
  - **Top** (destacados): una selección curada de los tweets más relevantes.
  - **Latest** (recientes): el flujo cronológico.

  **Top solo es fiable en caliente.** Su índice denso cubre los últimos 7
  días naturales (UTC): el día D-7 aún se recupera completo y el D-8
  desaparece de golpe (las ventanas de menos de un día pasan a devolver
  ~0). Pasados unos días, Top se vuelve errático y lo que devuelve es
  basura: tweets fuera del rango pedido, irrelevantes o simplemente nada.
  Latest no tiene esa caída tan brusca: sigue proporcionando tweets,
  aunque en menos cantidad que si se recolectaran en la última semana. Por
  eso la **descarga optimizada** usa siempre Latest (siguiente apartado) y
  Top queda solo en el modo manual, para quien capture en caliente y sepa
  lo que hace.

### Descarga optimizada

La descarga optimizada usa **siempre *Latest*** y automatiza lo único que
de verdad hace falta decidir: **el tamaño de la ventana**.

1. Según la longitud del periodo pedido, elige la frecuencia inicial
   (menos de 1 semana → ventanas de 1 día; menos de 1 mes → de 1 semana;
   más → de 1 mes). Las ventanas son anchas a propósito: si una desborda,
   se completa desde la frontera (paso 2) sin repetir nada, así que trocear
   de antemano solo añadiría consultas en los tramos tranquilos. Las
   ventanas de un día o más se alinean a medianoche UTC, porque Latest
   trunca al día la hora del `until:`.
2. Si una ventana desborda (500 tweets o más: puede estar incompleta), la
   **continúa** en vez de volver a descargarla entera. Latest entrega los
   tweets, a grandes rasgos, del más nuevo al más antiguo, así que lo
   recibido ya cubre el final de la ventana: basta pedir lo que falta,
   desde el inicio de la ventana hasta la **frontera** de lo recibido, y
   repetir hasta que una consulta no desborde. La frontera es la mediana
   de las fechas de la última página recibida y no el tweet más antiguo,
   porque el orden de Latest no es estricto: entre los tweets se cuelan
   algunos más antiguos sueltos, y tomar el más antiguo dejaría huecos.
   Solo si la frontera no avanza se subdivide la ventana con la siguiente
   frecuencia de la escalera mes → semana → día → 6 h → 3 h → 1 h → 30 min.

   X a veces deja de paginar mucho antes de su techo, sin dar error: en el
   debate electoral del 19-11-2026 una consulta devolvió 441 tweets, todos
   de los últimos tres minutos de un día que tenía decenas de miles. Por
   eso la continuación sigue también cuando llegan 100 tweets o más aunque
   no desborde, y la ventana solo se da por completa cuando una consulta
   trae menos de 100. En una ventana que de verdad estaba completa, esa
   consulta extra vuelve casi vacía.
3. En las ventanas de menos de un día y en las continuaciones (que acaban
   a una hora concreta), la consulta usa `since_time:` / `until_time:` en
   epoch, que es la forma de que Latest respete la hora; el recorte fino al
   rango pedido lo hace la app en local, al rematar la descarga, junto con
   la eliminación de duplicados.

El método respeta la pausa entre todas las consultas, también las de las
continuaciones, para no quemar la cuota en ráfaga.

> **Cambio (17-10-2026): continuar en vez de subdividir.** Hasta esta
> versión, una ventana que desbordaba se volvía a descargar entera en
> ventanas más pequeñas, repitiendo todo lo ya recibido (casi la mitad de
> lo descargado eran duplicados, según el análisis de Marcelino Madrigal).
> Ahora se continúa desde la frontera. En una prueba real con una consulta
> de unos 3.000 tweets por hora, la continuación recuperó el 98 % de una
> hora con 4 consultas y las mismas peticiones que ventanas de 10 minutos
> hechas a mano. En una simulación de tres horas, la subdivisión, que
> llegaba a ventanas de 30 minutos que seguían desbordando, se quedaba en
> torno al 60 % con un coste parecido.

> **Cambio (3-9-2026): fuera Top de la descarga optimizada.** Hasta esta
> versión, la descarga optimizada cambiaba a *Top* en las ventanas
> intradía de menos de una semana y lanzaba además una **petición extra
> con Top** en las ventanas viejas de un día o más, para rescatar el
> residuo viral. Ambas cosas se han quitado: el comportamiento errático de
> Top con datos de más de unos días aportaba sobre todo ruido y gastaba
> cuota en peticiones que no compensaban. Si necesitas Top, úsalo desde el
> modo **Manual**.

### Diagrama de la descarga optimizada

![Diagrama de la descarga optimizada](img/descarga-optimizada.png)

### Dos tipos de descargas

- Las **principales** — *Search* y *User TL*. Son las que crean un dataset:
  descargan tweets delimitados entre dos fechas, a partir de una query o de
  una lista de usuarios.
- Las **complementarias** — *Retweets*, *Comments*, *Quotes* y *About*. Parten de un dataset ya descargado y lo enriquecen:
  quién retuiteó sus tweets, qué respuestas y citas recibieron y qué dice X
  de sus autores. Retweets, Comments y Quotes son la
  materia prima de los grafos de la sección *Graphs*.
  *About* también puede partir de un CSV con nombres de usuario.

Todas las descargas son **reanudables**: si se interrumpen (o se cortan a
propósito), basta relanzarlas con el mismo dataset y continúan donde se
quedaron, gracias al contexto que se guarda con cada dataset.

Las descargas de tweets (*Search* y *User TL*) anotan además lo que han
costado, para comparar alternativas (modo, frecuencia, número de cuentas…).
Al terminar, la fila `end_download` del log de contexto guarda el tiempo
real (`elapsed`, con las pausas y las esperas por rate limit), el número de
consultas (`queries`) y los tweets recibidos en bruto (`tweets_received`),
junto al total sin duplicados (`total_tweets`). Si la descarga se corta, se
anota una fila `interrupted_download` con lo gastado hasta ese momento, y al
terminarla la fila `end_download` suma todas las sesiones (`sessions`). Si
se mata el proceso o se apaga el ordenador, el tiempo de esa sesión se
pierde.

### Las opciones, una a una

- **Search** — búsqueda histórica de tweets a partir de una query. Campos:
  - *Dataset*: uno existente (para continuar o ampliar una descarga) o
    «➕ nuevo dataset…» para crear uno.
  - *Load context*: si el dataset ya tiene descargas, rellena el formulario
    con los parámetros guardados de la última.
  - *Query*: la consulta, con la misma sintaxis que el buscador de X
    (admite operadores avanzados: `"frase exacta"`, `OR`, `from:usuario`,
    `lang:es`, `filter:replies`…).
  - *From / To*: el periodo, en formato `YYYY-mm-dd HH:MM:SS`.
  - *Mode*: la decisión clave del formulario.
    - **Optimized** (recomendado): no pide nada más. Aplica el **método
      optimizado** descrito en los conceptos previos: siempre Latest, la
      app elige sola la frecuencia y continúa las ventanas que desbordan
      hasta capturar cada tramo completo.
    - **Manual**: pide además *Product* (Top | Latest) y *Frequency*, y los
      usa tal cual. El overflow aquí solo se avisa en consola y se anota en
      `{dataset}_overflow.csv`; con ese fichero, el usuario decide
      re-descargar los tramos incompletos con una frecuencia más fina (a un
      dataset nuevo) y unirlos después con *Tools → Merge datasets*. Si se
      pide *Top* sobre un rango que rebasa su memoria de 7 días, la app lo
      respeta pero lo avisa en consola.
  - Ficheros que genera: `{dataset}.csv` (los tweets del periodo, sin
    duplicados), `{dataset}_raw.csv` (todo lo recolectado, sin recortar), el
    log de contexto y, si lo hubo, el log de overflow.

- **User TL** — descarga los tweets de uno o varios usuarios (lista
  separada por comas, sin `@`). El resto del formulario es como el de
  Search: fechas, *Load context* y los mismos dos modos; en Optimized, el
  criterio se aplica **usuario a usuario**. En lugar de pedir el timeline
  del usuario (que X limita a los ~3.200 tweets más recientes), se hace una
  búsqueda `from:usuario`, lo que permite descargar **todos sus tweets
  originales** sin ese límite. La contrapartida es que **no se descargan los
  retweets que hizo el usuario** (la búsqueda no los devuelve).

- **Retweets** — para cada tweet del dataset con al menos *Min RTs*
  retweets, descarga **los perfiles de los usuarios que lo retuitearon** (no
  los retweets como tweets): username, seguidores, fecha de creación de la
  cuenta, localización declarada… Genera `{dataset}_RTs.csv`, con una fila
  por retuiteador y tweet. El umbral *Min RTs* sirve para centrarse en los
  tweets con difusión y no gastar cuota en los que apenas se retuitearon.
  Es la base de los grafos de RTs de *Graphs*.
  Con *Retweets of* se elige de dónde salen los tweets: **Tweets** (los del
  dataset, la opción de siempre) o las respuestas y citas ya descargadas
  (**Comments** o **Quotes**). En estos dos casos parte de
  `{dataset}_replies.csv` o `{dataset}_quotes.csv` y genera
  `{dataset}_replies_RTs.csv` o `{dataset}_quotes_RTs.csv`. Cada origen se
  reanuda por separado. Como esos ficheros no contienen el tweet original,
  sus retuiteadores no se mezclan con los de las respuestas o citas.

- **Comments** — para cada tweet del dataset con al menos *Min Replies*
  respuestas, descarga esas respuestas (que son tweets completos) usando el
  buscador: busca su conversación (`conversation_id`) con Latest en una sola
  ventana, desde la fecha del tweet hasta *Last* días después. Si la
  conversación desborda el buscador, sigue pidiendo desde donde llegaron los
  resultados, igual que la descarga optimizada, así que la mayoría de los
  tweets se resuelven en una consulta y llega a todas las respuestas también
  en conversaciones con miles de ellas. Genera `{dataset}_replies.csv`, con
  la columna `url_replied` (la url del tweet respondido) y sin el tweet
  original, y anota cada desbordamiento en `{dataset}_replies_overflow.csv`.
  El buscador cuela a veces tweets que solo mencionan al autor; se descartan
  los que no pertenecen a la conversación del tweet, pero se conservan las
  respuestas a otras respuestas, así que los hilos no se pierden. Lo
  descartado queda en `{dataset}_replies_raw.csv` por si se quiere revisar.
  Al terminar guarda también `{dataset}_replies_summary.csv`, con una fila
  por tweet buscado: el contador de respuestas de X (`reply_count`), las
  respuestas directas descargadas (`replies_direct`), todas las de la
  conversación con los hilos (`replies_total`) y el porcentaje de cada una
  sobre el contador (`pct_direct`, `pct_total`). El contador de X se parece
  más al total de la conversación que a las directas, así que `pct_total` es
  el que dice cuánto se ha descargado. Puede pasar del 100 % porque el
  contador es de cuando se descargó el dataset.

- **Quotes** — para cada tweet del dataset con al menos *Min Quotes* citas,
  descarga los tweets que lo citan. Funciona igual que Comments,
  pero busca `quoted_tweet_id`: Latest, una sola ventana desde la fecha del
  tweet hasta *Last* días después y continuación si desborda. Genera
  `{dataset}_quotes.csv`, con la columna `url_quoted` (la url del tweet
  citado) y sin el tweet original, y anota los desbordamientos en `{dataset}_quotes_overflow.csv`.
  Se descartan los resultados que no citan ese tweet (quedan en
  `{dataset}_quotes_raw.csv`). Guarda también `{dataset}_quotes_summary.csv`
  con, por tweet, el contador de citas (`quote_count`), las descargadas
  (`quotes_downloaded`) y su porcentaje (`pct_downloaded`).

- **About** — para cada autor del dataset descarga lo que X muestra en la
  página *About this account* de su perfil (`x.com/{usuario}/about`): el
  **país en el que está la cuenta** (y si X lo considera preciso), **desde
  dónde se conecta** (p. ej. «Spain Android App», «Spain App Store»), cuántas
  veces **cambió de nombre de usuario** y cuándo fue la última, si tiene la
  **identidad verificada** y desde cuándo, y la cuenta afiliada si la hay.
  Genera `{dataset}_about.csv`, con una fila por usuario y la columna
  `about_status`: `ok`, `not_found` (la cuenta ya no existe), `unavailable`
  (suspendida) o `renamed` (el nombre de usuario pertenece ahora a otra
  cuenta, así que no se le asignan datos ajenos).
  - Es **una petición por usuario** y X limita esta consulta a unas **50 por
    cuenta cada 15 minutos**: con varias cuentas se avanza a unos cientos de
    usuarios por hora, así que en datasets grandes es una descarga larga.
    Cuando todas las cuentas agotan su cupo, la consola lo avisa y la
    descarga espera sola a que se liberen. Para no lanzar ráfagas desde la
    misma IP (que Cloudflare corta con un error 429, y que no se arregla
    cambiando de cuenta), las peticiones se espacian con una pausa ajustable
    (*Pause between requests*, 1 segundo por defecto). Reducirla no acelera
    la descarga: el ritmo lo marca el límite de las cuentas.
  - Es **reanudable**: el contexto (`{dataset}_about_context.csv`) guarda el
    último usuario descargado, y al relanzarla solo se piden los autores que
    aún no están en `{dataset}_about.csv` (también los nuevos, si el dataset
    se ha ampliado después).
  - Si X deja de responder, reintenta el mismo usuario y, si sigue sin
    respuesta, se detiene sin anotarlo, para no confundir un bloqueo temporal
    con una cuenta inexistente; basta relanzarla más tarde.
  - Para tener estos datos como columnas del dataset, se usa después
    *Tools → About accounts*.
  - **Users file**: en vez de los autores de un dataset, se puede pedir el
    about de una lista de usuarios subiendo un **CSV con sus nombres de
    usuario**. Si el CSV tiene varias columnas (por ejemplo, el de
    co-retweeters), se elige en *Username column* la que tiene los nombres;
    viene ya marcada si se llama `Profile`, `username`, `usuario` o parecido.
    Si tiene una sola columna, la cabecera es opcional. La @ inicial se
    quita. El dataset solo da nombre al fichero de salida
    (`{dataset}_about.csv`), así que puede ser uno nuevo sin tweets. Al
    relanzarla se saltan los usuarios que ya están en `{dataset}_about.csv`,
    de modo que se pueden ir añadiendo usuarios al CSV. Aquí no hay
    `renamed`: el identificador de usuario es el que devuelve X para ese
    nombre.

## Dashboard

El dashboard se documenta solo: dado un dataset, genera una vista interactiva
con los **principales KPIs** (tweets, visualizaciones, retweets, respuestas,
citas, y el día y hora de máxima actividad), una **gráfica de actividad**
(el ritmo de publicación a lo largo del periodo) y los **tweets más
relevantes**, ordenables por distintos criterios (visualizaciones, retweets,
respuestas, likes, seguidores del autor, fecha…).

Toda la vista se puede **filtrar** — por rango de fechas, tipo de tweet
(original, respuesta, cita), idioma o **palabras del texto** — y los KPIs,
la gráfica y la tabla se recalculan al instante. La selección filtrada puede
exportarse a CSV.

Manejo: se elige el *Dataset* (y un título opcional), se pulsa **Show
dashboard** y el resultado aparece en el panel central. El dashboard es un
**HTML autocontenido** (`{dataset}_dashboard.html` en la carpeta del
proyecto) que funciona sin conexión y sin instalar nada: con el botón de
descarga se puede guardar y **compartir como un único archivo**, que
cualquiera puede abrir en su navegador. Si el dataset no ha cambiado desde
la última vez, se reutiliza el ya generado en vez de recalcularlo.

Con **Dashboard of** se elige de qué tweets se hace: *Tweets* (los del
dataset), *Comments* o *Quotes* (los comentarios o las citas descargados
para el dataset, `{dataset}_replies.csv` / `{dataset}_quotes.csv`). Los de
comentarios y citas se guardan como `{dataset}_replies_dashboard.html` /
`{dataset}_quotes_dashboard.html`.

## Tools

Herramientas para manejar los datasets del proyecto activo. Dos de ellas
(Merge y Clean) sobrescriben datasets, así que conviene saber desde ya la
regla de la casa: **t-hoarder-twscrape nunca borra ningún dato**. Cuando el
resultado de una operación se deja en un dataset que ya existía, la versión
anterior se guarda antes con un sufijo con la fecha de la operación
(`{dataset}_prev_<fecha>.csv`), y siempre se puede volver a ella.

- **Merge datasets** — une datasets **del mismo tipo** (todos de búsqueda o
  todos de timeline) que estén en el proyecto activo, eliminando los tweets
  duplicados. Su uso típico: completar una descarga manual en la que hubo
  overflow — se re-descargan los tramos incompletos con una frecuencia más
  fina en un dataset aparte y se unen aquí con el original. Si el dataset
  destino es uno de los de origen, su versión anterior queda guardada con el
  sufijo de fecha.

- **Clean dataset** — hay que ser conscientes de que el buscador de X
  devuelve un pequeño porcentaje de tweets que no se corresponden con la
  query pedida. Esta utilidad filtra el dataset por tres criterios
  combinables: **idiomas** (los que se conservan), **palabras positivas** (el
  tweet se mantiene si contiene alguna) y **falsas positivas** (se descartan
  los tweets que las contengan); las comparaciones ignoran mayúsculas y
  acentos. Como resultado proporciona el dataset filtrado y muestra además
  **los tweets eliminados**, ordenados por retweets, para poder comprobar de
  un vistazo que el filtro fue correcto y no se llevó por delante tweets
  válidos. Igual que en Merge, si el destino ya existía, la versión anterior
  queda guardada con el sufijo de fecha.

- **Restore dataset** — el arrepentimiento tiene arreglo: si un filtro (o un
  merge) no convence, esta opción devuelve el dataset a una versión
  anterior, elegida por la fecha de su sufijo en un desplegable (que muestra
  fecha y tamaño de cada una). La restauración también guarda antes la
  versión actual, así que es reversible en ambos sentidos.

- **Compare datasets** — muestra las diferencias entre dos o más datasets.
  Es útil, por ejemplo, para comparar descargas de la misma query hechas con
  distintas frecuencias o productos. Genera un informe HTML autocontenido
  con tres bloques: el resumen de cada dataset (periodo, número de tweets y
  suma de sus impactos: views, RTs, respuestas, citas), los **tweets
  compartidos** entre todos ellos (en número y porcentaje), y una **gráfica
  temporal** con los tweets recogidos por cada descarga, con la unidad de
  tiempo ajustable (hora, día, semana, mes).

- **Import dataset** — trae al proyecto activo un dataset extraído con **otra
  herramienta** (por ejemplo el de Barri) y lo convierte al formato de
  t-hoarder-twscrape para poder trabajarlo con la app. Se le da la **ruta** del
  fichero (`.csv` o `.csv.gz`) y un **nombre destino**. Exige al menos las
  columnas básicas (id, fecha, usuario, texto, contadores, user\_id y url) y
  rellena el resto del esquema con valores por defecto; normaliza las fechas y
  **comprueba que los identificadores de tweet y de usuario sean texto numérico**
  (descarta los corruptos por *float*/notación científica). Detecta solo si son
  **tweets** (usuarios salpicados) o un **timeline de usuario** (usuarios en
  bloques), aunque se puede forzar con el desplegable *Type*. El resultado se
  guarda como `{destino}.csv` en el proyecto (con el mismo respaldo de la
  versión anterior si ya existía).

- **Location** — analiza la localización declarada en el perfil de los
  autores del dataset y la estructura en **país, región y ciudad** (para
  España, la región es la comunidad autónoma). La geocodificación es offline
  (no consume cuota) y genera `{dataset}_loc.csv`. Es útil, sobre todo, para
  añadir la localización como atributo de los nodos en los grafos de
  *Graphs*.

- **About accounts** — añade al dataset, como columnas `about_*` al final de
  cada tweet, los datos de su autor descargados en *Download → About*
  (`{dataset}_about.csv`), unidos por el identificador de usuario. Los
  autores que aún no se han descargado quedan vacíos; se puede repetir
  cuando la descarga avance y las columnas se sustituyen. Como Merge y
  Clean, guarda antes la versión anterior del dataset con el sufijo de fecha
  y anota la operación (`add_about`) en su contexto.

## Graphs

Esta sección construye y visualiza **grafos de relaciones entre usuarios**:
quién retuitea o responde a quién. Son la herramienta clásica para ver la
estructura de una conversación — los polos que se forman, quiénes son los
usuarios centrales de cada uno y cómo se conectan (o no) entre sí.

### Conceptos previos

- **La relación** — el grafo se construye a partir de una de las descargas
  complementarias de *Download*: **RT** (quién retuiteó a quién, del fichero
  de Retweets), **replies** (quién respondió a quién, de Comments) o
  **quotes** (quién citó a quién, de
  Quotes: la arista va de quien cita al autor del tweet citado). Con los
  RTs de los comentarios y de las citas (*Retweets of* → Comments o Quotes)
  hay además **replies_RT** y **quotes_RT**: funcionan como RT, del
  retuiteador al autor del comentario o de la cita, y en el zoom cuentan por
  la fecha del comentario o de la cita retuiteados. Cada usuario es un
  nodo; cada relación,
  una arista dirigida cuyo peso es el número de veces que se repite.

- **Las comunidades** — grupos de usuarios más conectados entre sí que con
  el resto, detectados con el algoritmo de **Louvain**. En un grafo de RTs
  suelen corresponder a los polos de opinión de la conversación. El
  algoritmo no es determinista (cada ejecución puede dar comunidades algo
  distintas), por eso el resultado se guarda en disco y los pasos siguientes
  reutilizan siempre el mismo en vez de recalcularlo.

- **La relevancia de un usuario** se mide por su **weighted indegree**: el
  número de RTs (o respuestas, o citas) que recibió. Es lo que determina el tamaño de
  cada nodo en el visor.

El flujo típico es: **Detect communities** → **Generate graph** →
**Visualize graph** (y, si se quieren analizar los tweets por comunidad en
*Charts*, también **Classify tweets**).

### Las opciones, una a una

- **Detect communities** — se necesitan las **relaciones** (RT, replies,
  quotes, replies_RT o quotes_RT), así que es imprescindible haberlas descargado
  previamente en *Download*. Dado un dataset y una relación, construye el
  grafo, se queda con su **componente gigante** (la parte conexa más grande)
  y detecta las comunidades con el algoritmo de **Louvain**. Como resultado
  proporciona la tabla de comunidades con su tamaño en porcentaje de nodos
  (`{dataset}_{relation}_communities.csv`) y la asignación de cada usuario a
  su comunidad, con sus grados de entrada y salida
  (`{dataset}_users_{relation}_communities.csv`).

- **Generate graph** — dado un dataset y una relación, genera el grafo en
  formato **GDF o GEXF**, listo para el visor de la app o para abrirlo en
  [Gephi](https://gephi.org). Cada nodo lleva como atributos el perfil de su
  usuario: antigüedad de la cuenta (año de creación), verificación, y sus
  métricas — seguidores, seguidos, tweets, favoritos y listas — en escala
  logarítmica. Dos casillas permiten añadir además la **comunidad** (de
  Detect communities) y la **localización** (de Tools → Location), muy
  útiles para colorear o filtrar el grafo.
  Con *Zoom (time window)* se genera el grafo de solo un periodo, entre las
  fechas *From* y *To* (en UTC; si *To* es una fecha sin hora, incluye el día
  entero). Los RTs no tienen fecha propia —X no dice cuándo se hizo cada RT—,
  así que se filtran por la **fecha del tweet retuiteado**; las respuestas
  y las citas, por la suya. Las comunidades son las del grafo completo, de modo que los
  colores coinciden entre zooms y se puede comparar qué comunidades están
  activas en cada momento. El fichero lleva el periodo en el nombre
  (`{dataset}_RT_from-…_to-….gdf`) y no sobrescribe el grafo completo.

- **Classify tweets** — requiere haber ejecutado previamente *Detect
  communities*. Dado un dataset y una relación, clasifica cada tweet con la
  comunidad de su autor y genera `{dataset}_{relation}_classified.csv`. Es
  el fichero que usa *Charts* para las gráficas por comunidad (qué dice
  cada polo de la conversación). Con replies_RT y quotes_RT clasifica los
  tweets retuiteados, es decir, los comentarios o las citas, así que las
  gráficas por comunidad de *Charts* muestran esa conversación.

- **Visualize graph** — renderiza un grafo del proyecto (.gdf/.gexf) con el
  layout **ForceAtlas2** (el mismo de Gephi), calculado en vivo en el
  navegador: el grafo se ve desplegarse, y se puede pausar y relanzar. En el
  formulario se especifican el **máximo de etiquetas por comunidad** y el
  **número de iteraciones**; ya en el visor se pueden ajustar los parámetros
  del layout (*Scaling*, *Gravity*, *LinLog*, *Dissuade hubs*). Cada
  comunidad tiene un color (las menores del 2% se agrupan en gris como
  «Otros») y el tamaño de cada nodo refleja su weighted indegree. Qué se
  puede hacer:
  - **Explorar**: zoom y desplazamiento; al pasar el ratón por un nodo se
    resalta su vecindario y un tooltip muestra sus atributos; el clic abre
    un panel con sus métricas y el enlace a su perfil en x.com; hay un
    buscador de nodos con zoom al usuario encontrado.
  - **Filtrar**: la leyenda de comunidades es clicable para ocultar o
    mostrar cada una, y un filtro por grado (indegree mínimo) permite
    quedarse con los usuarios relevantes.
  - **Medir**: la barra de estado muestra densidad, reciprocidad y
    modularidad del grafo.
  - **Exportar**: a **PNG** en alta resolución (respetando los filtros
    activos, con la leyenda incluida) o a **GEXF** con posiciones y colores,
    para seguir trabajando en Gephi.

## Charts

Gráficas de análisis en profundidad, listas para usar en un informe o una
publicación. Se generan dos conjuntos, uno por cada tipo de dataset:

- **Tweets** — para los datasets de *Search*: tweets relacionados con una
  búsqueda de palabras clave o hashtags, donde interactúan perfiles muy
  diversos. Las gráficas miran la conversación en conjunto: actividad e
  impacto (alcance, RTs), los **influencers** que la mueven, palabras más
  frecuentes, menciones a medios…

  Se especifica el *Dataset*, el prefijo del título que llevarán todas las
  gráficas, la zona horaria y los valores mínimos de alcance y de RTs a
  partir de los cuales se etiqueta a los influencers en las gráficas.
  Con *Tweets of* se elige qué tweets se grafican: **Tweets** (los del
  dataset), **Comments** o **Quotes** (las respuestas o citas descargadas,
  `{dataset}_replies.csv` o `{dataset}_quotes.csv`). Con comentarios o citas,
  las gráficas y el informe se guardan como `{dataset}_replies` o
  `{dataset}_quotes` (`{dataset}_replies_graficas/`…), y para las
  comunidades no hace falta *Classify tweets*: cada comentario o cita toma la
  comunidad de su autor de *Detect communities*, con cualquier relación
  (lo natural es replies_RT o quotes_RT).
  Opcionalmente se puede:
  - **Incluir las comunidades** (hay que haberlas calculado antes en
    *Graphs*, con *Detect communities* y *Classify tweets*): añade las
    gráficas por comunidad — cuánto publica y qué palabras usa cada polo de
    la conversación.
  - **Añadir un fichero de topics**, para seguir la presencia de esos temas
    en los tweets. Los temas se escriben **en tu idioma**: si los tweets están
    en otro, la app traduce cada tema al idioma mayoritario del dataset para
    buscarlo, y sigue etiquetando las gráficas en el tuyo. Las traducciones se
    guardan en `{dataset}_topics_aliases.csv`, así que se traducen una sola vez
    y el fichero queda a la vista para corregir a mano lo que el traductor no
    acierte —los topónimos y los nombres propios son justo lo que peor lleva—.
    Si prefieres escribir tú las variantes, el fichero de topics admite una
    tercera columna opcional, `aliases`, con sinónimos separados por `|`
    (`Argelia,#F50202,الجزائر|algérie`); un tema que ya la trae no se traduce.
    La traducción necesita la librería `deep-translator`: sin ella los temas se
    buscan tal como estén escritos. En árabe la búsqueda tiene en cuenta que el
    artículo, las conjunciones y los sufijos van pegados a la palabra, de modo
    que *Marruecos* encuentra también «marroquí».
  - **Añadir un fichero de events**, para anotar las gráficas en posiciones
    específicas del tiempo (el «qué pasó ese día» que explica un pico).
  - **Hacer zoom**: restringir todas las gráficas al tramo entre dos fechas
    dadas, en vez de usar todo el periodo. Las gráficas y el informe con zoom
    llevan el periodo en el nombre, como los grafos
    (`{dataset}_graficas_from-…_to-…/`, `{dataset}_informe_tweets_from-…_to-….html`),
    así que no sobrescriben los del periodo completo.
  - **Show about**: añade dos gráficas con los tweets acumulados según el
    **país de la cuenta** del autor (`about_account_based_in`, de
    *Download → About*), para los 10 países con más tweets: una cuenta solo
    los tweets y la otra suma los RTs que recibieron (amplificación). Las dos
    muestran los mismos países con los mismos colores, para compararlas una
    al lado de la otra. Añade además una gráfica de dispersión **escritura
    vs. amplificación**: cada país es un punto, con sus tweets en el eje X y
    los RTs recibidos por tweet en el eje Y (ambos en escala logarítmica), y
    las medianas parten el plano en cuatro cuadrantes («escribe mucho / poco,
    se amplifica mucho / poco»). Los puntos se colorean por continente; los
    huecos son regiones, cuando X da una zona («Europe», «West Asia»…) en vez
    de un país. Solo entran los países con al menos 10 tweets. Y una cuarta,
    de **perfiles sospechosos**: los autores con 5 o más cambios de nombre de
    usuario, con la antigüedad de la cuenta en el eje X, los seguidores en el
    Y (escala logarítmica: 1K, 10K, 1M…), el tamaño según los cambios de
    nombre y el color según el país (los mismos colores que en las gráficas
    de acumulados). De fondo, en gris, todos los autores, para ver qué es lo
    normal. Se sombrea la zona «joven y con muchos seguidores» (menos de 3
    años y 5.000 seguidores o más) y se rotulan sus cuentas, las más
    seguidas y las que más han cambiado de nombre. Es una pista, no una
    prueba: cambiar mucho de nombre es típico de cuentas compradas o
    reconvertidas, pero también de quien cambia de apodo a menudo.
    Los datos se toman del fichero de tweets si ya tiene las columnas about
    (*Tools → About accounts*) y, si no, de `{dataset}_about.csv`.

- **Users** — para los datasets de *User TL*: los tweets de uno o más
  perfiles. Las gráficas se generan **para un solo perfil cada vez**, así
  que además del *Dataset* hay que indicar el usuario, junto al prefijo del
  título y la zona horaria. Retratan el comportamiento de la cuenta: su
  **rutina diaria** (a qué horas publica, y desde qué aplicación), su ritmo
  semanal y mensual, el impacto y engagement de sus tweets, la evolución por
  idioma y por fuente, y sus palabras más frecuentes. También admite los
  ficheros de topics y de events.

En ambos casos hay dos botones: **generar las gráficas**, que se muestran en
el panel de resultados en modo carrusel y se guardan como PNG en
`data/{proyecto}/{dataset}_graficas/`, o **generar un informe HTML
autocontenido** con todas ellas (imágenes embebidas, cabecera e índice): un
único archivo que se puede compartir y abrir en cualquier navegador.

Las **nubes de palabras** descartan las palabras vacías (artículos,
preposiciones, pronombres…) en inglés, español, catalán, francés y árabe. El
árabe se transcribe al alfabeto latino, letra a letra y sin vocales cortas
(*al-Maghrib* sale como *mghrb*), porque la librería que dibuja las nubes no
sabe unir ni ordenar de derecha a izquierda la escritura árabe: en su grafía
original saldría en letras sueltas, del revés y sin fuente que las represente.
De paso se le quita el artículo *al-* —y sus formas contraídas *wa-l-*,
*bi-l-*, *li-l-*—, que si no reparten la misma palabra por la nube en cuatro
variantes distintas.

Con la casilla **Translate word clouds**, las palabras que la nube dibuja se
traducen al español antes de pintarlas: una nube de una cuenta árabe pasa de
decir *mghrbyh, qwat, mlkyh* a decir *marroquí, fuerzas, militar*. No se
traducen los tweets —serían cientos de miles— sino las cien palabras que salen
en la imagen, y el resultado se guarda en `{dataset}_word_translations.csv`,
así que solo hace falta conexión la primera vez. Las variantes que coinciden al
traducir suman sus frecuencias, de modo que la nube gana peso en vez de
repartirlo. El CSV de frecuencias conserva la columna `word_src` con la palabra
original, para poder comprobar de dónde sale cada término; y como toda
traducción automática de palabras sueltas, tiene fallos de contexto: en esa
misma nube الملكية («reales», de *Fuerzas Armadas Reales*) sale como
*propiedad*. Se corrigen editando el fichero de traducciones.

## Settings

Gestión de las cuentas de twscrape. Es lo primero que hay que configurar
tras instalar la app — y, una vez configurado, lo que menos se toca (por eso
el botón va al final del menú).

twscrape necesita al menos una cuenta **autenticada y con cookies** para
poder descargar datos. Si se dan de alta más cuentas, las irá rotando para
repartir la cuota de peticiones (el *pool de cuentas* explicado en
*Download*). Recomendaciones:

- Un **pool de 5 cuentas o más**.
- **No usar tu cuenta personal**, por si en algún momento hubiera un bloqueo
  por parte de Twitter/X.
- Es preferible que las cuentas tengan **cierta antigüedad y actividad**.

### ¿Cómo obtener las cookies de una cuenta?

1. Abre **Chrome** e inicia sesión en [https://x.com](https://x.com) con la
   cuenta que vayas a dar de alta.
2. Pulsa **F12** (Herramientas para desarrolladores) → pestaña
   **Application** → **Cookies** → `https://x.com`.
3. Copia los valores de **`auth_token`** y **`ct0`**.
4. **No cierres la sesión** después: cerrar sesión invalida esas cookies y la
   cuenta dejará de funcionar en la app. Para pasar a la siguiente cuenta, lo
   más cómodo es usar una **ventana privada** por cuenta y cerrarla sin más.
   Cada cuenta debe tener sus propias cookies: si dos cuentas se dan de alta
   con las mismas, para X son una sola y comparten la cuota.

### Las opciones

- **New Account** — da de alta una cuenta. Se cumplimenta:
  - *Username* — nombre de usuario de la cuenta
  - *Password* — contraseña de la cuenta
  - *Email* — email asociado a la cuenta
  - *Email Password* — contraseña de ese email
  - *Auth Token* — cookie `auth_token` obtenida arriba
  - *ct0* — cookie `ct0` obtenida arriba

- **Active Accounts** — muestra la lista de cuentas dadas de alta y su
  estado, para comprobar de un vistazo con cuántas se está descargando. Si
  twscrape ha desactivado una cuenta, la columna *error_msg* dice por qué.

- **Test Accounts** — prueba las cuentas elegidas (por defecto, todas). Cada
  una hace ella sola una búsqueda corta (20 tweets, Latest), sin pasar el
  trabajo a otra, y la consola y la tabla de resultados dicen qué le pasa:
  - *OK* — funciona.
  - *Busy* — la está usando una descarga en curso o está descansando tras
    un límite de X; no se prueba para no gastarle cuota. Solo aparece con
    *Clear rate limits before testing* desmarcado.
  - *Rate limited* — ha agotado su cuota; vuelve a estar disponible a la hora
    indicada.
  - *Restricted* — X le niega la búsqueda (cuenta restringida); se desactiva.
  - *Locked by X* — X la ha bloqueado temporalmente. Entra en x.com con esa
    cuenta para desbloquearla y vuelve a pasar el test.
  - *Suspended?* — X responde 404 a sus búsquedas, lo habitual en una cuenta
    suspendida.
  - *Session expired* / *No session* — X ya no acepta sus cookies, o no
    tiene; hay que volver a darla de alta en **New Account** con cookies
    nuevas.
  - *Blocked* — Cloudflare ha cortado la petición; es la IP, no la cuenta.
    Espera unos minutos.
  - *twscrape error* — twscrape no sabe firmar las peticiones porque X ha
    cambiado su web; hay que actualizar twscrape.

  Con *Reactivate inactive accounts that pass the test* marcado, las cuentas
  inactivas que superan la prueba vuelven al pool. Tarda unos 10 segundos por
  cuenta.

  Con *Clear rate limits before testing* marcado, se quita la espera anotada
  en cada cuenta antes de probarla. No salta el límite de X: si sigue vigente,
  la cuenta sale como *Rate limited* con la hora en que se libera.
  Desmárcalo si hay una descarga en curso, para no tocar sus cuentas.

- **Delete Account** — elimina una cuenta del pool (por ejemplo, si X la ha
  bloqueado y ya no aporta cuota).
