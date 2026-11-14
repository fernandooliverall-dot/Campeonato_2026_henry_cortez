# Copa de Confraternidad Henry Cortez Ruiz — página con base de datos

Contiene: `app.py` (servidor Flask), `data/campeonato.db` (base de datos SQLite, se crea sola la primera vez con los datos actuales), `uploads/` (fotos y video), `static/index.html` (la página).

Tablas: championships, teams, players, matches, cards, scorers, gallery, settings.

## Probar en tu PC
1. Instala Python 3 y ejecuta: `pip install flask`
2. En esta carpeta: `python app.py` y abre http://localhost:5000
(Ese enlace solo funciona en tu PC; para que otros lo vean hay que publicarla en un servidor.)

## Publicar en internet (ejemplo: PythonAnywhere, plan gratuito)
1. Crea una cuenta en pythonanywhere.com (tu usuario será parte del enlace).
2. Pestaña **Files**: sube el .zip a tu carpeta /home/TU_USUARIO.
3. Pestaña **Consoles** > Bash: `unzip campeonato.zip -d campeonato`
4. Pestaña **Web** > Add a new web app > **Manual configuration** > elige Python 3.x.
5. En **Source code** escribe: /home/TU_USUARIO/campeonato
6. Abre el archivo WSGI (enlace en la misma pestaña), borra su contenido y pega:

```
import sys, os
p = '/home/TU_USUARIO/campeonato'
if p not in sys.path: sys.path.insert(0, p)
os.environ['ADMIN_PASSWORD'] = 'ELIGE-UNA-CLAVE'
os.environ['SECRET_KEY'] = 'una-frase-larga-al-azar'
from app import app as application
```
7. Pulsa **Reload**. Tu página queda en https://TU_USUARIO.pythonanywhere.com — ese es el enlace público para el grupo.

## Administrar
- Entra a la página y pulsa **Acceso administrador** (arriba), escribe tu clave.
- Carga resultados, tarjetas, goleadores, jugadores y fotos, y pulsa **Guardar cambios**.
- El público no ve los teléfonos de los jugadores.

## Respaldo
Copia periódicamente `data/campeonato.db` y la carpeta `uploads/`.

Otros servidores (Render, Railway, un hosting con Python) también sirven, pero necesitan disco persistente para guardar la base de datos y las fotos.
