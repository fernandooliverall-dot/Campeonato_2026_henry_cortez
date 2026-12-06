# Copa de Confraternidad Henry Cortez Ruiz — versión con base de datos Neon (PostgreSQL)

Toda la información (partidos, resultados, tarjetas, goleadores, jugadores, galería, bases, aviso del campeón y las fotos que subas)
se guarda en tu base de Neon (`neondb`). El servidor ya no usa ningún archivo local para los datos.

## 1. Cadena de conexión de Neon
En el panel de Neon: tu proyecto > **Connection details** (Dashboard > Connect). Copia la cadena, que se ve así:
`postgresql://usuario:clave@ep-xxxx.region.aws.neon.tech/neondb?sslmode=require`

## 2. Variables de entorno en Render (Environment)
- `DATABASE_URL` = la cadena de Neon
- `ADMIN_PASSWORD` = tu clave de administrador
- `SECRET_KEY` = una frase larga al azar
Build command: `pip install -r requirements.txt`   Start command: `gunicorn app:app`

## 3. Conservar los datos que ya cargaste (hazlo ANTES de publicar esta versión)
Opción A (la más simple): en la página actual, entra como administrador y abre `/api/state` en el navegador
(ej. https://campeonato-2026-henry-cortez.onrender.com/api/state); guarda el texto como `respaldo.json`.
Publica esta versión y luego, en **Admin > Respaldo > Restaurar desde un respaldo**, elige ese archivo.
Opción B: si tienes el archivo `campeonato.db` (descargado de la versión anterior), ejecuta en tu PC:
`DATABASE_URL="(cadena de Neon)" python migrar_sqlite_a_neon.py campeonato.db`
(requiere Python y `pip install -r requirements.txt`; copia también las fotos subidas).

Sin este paso, la primera vez que arranque se cargan solo los datos iniciales de `seed.json`.

## 4. Comprobar que se guarda en Neon
Entra como administrador > pestaña **Admin** > recuadro **Base de datos**: muestra el servidor y la base a la que está
conectada, la fecha del último guardado y cuántos partidos/jugadores tiene. En Neon, abre **Tables** o el **SQL Editor** y ejecuta
`select count(*) from matches;` para ver los mismos datos.

Tablas: championships, teams, players, matches, cards, scorers, gallery, files (fotos), settings.
Cada guardado hace una copia del estado anterior (se descarga en Admin > "Estado anterior al último guardado").

## Si la página tarda en cargar
- Comprueba la conexión: abre `https://TU-SERVICIO.onrender.com/api/salud`. Debe decir `"base_de_datos": "ok"`.
- En Render > Settings > Start Command usa: `gunicorn app:app --timeout 120`
- Plan gratuito de Render: tras ~15 min sin visitas el servidor se duerme y la primera visita tarda hasta ~50 s. Neon también se
  "duerme" tras unos minutos sin uso y tarda 1-2 s en despertar. Un servicio gratuito de monitoreo (por ejemplo UptimeRobot) que
  abra `/api/salud` cada 10 minutos evita el sueño de Render.
- Si falla: Render > Logs. Busca "WORKER TIMEOUT" o errores en rojo.
