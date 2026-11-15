import os
import sqlite3
import psycopg2

# 1. Conexión a tu SQLite local (cambia 'instance/local.db' o el nombre de tu .db)
sqlite_path = 'data/campeonato.db'  # Ajusta la ruta si está en la raíz (ej: 'local.db')
conn_sqlite = sqlite3.connect(sqlite_path)
cursor_sqlite = conn_sqlite.cursor()

# 2. Conexión a Neon (pega aquí tu Connection String de Neon)
neon_url = 'postgresql://neondb_owner:npg_1Cx0TRarskLm@ep-wild-rice-bc6e2rog-pooler.c-16.us-east-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require'
conn_neon = psycopg2.connect(neon_url)
cursor_neon = conn_neon.cursor()

print('¡Conexión exitosa a ambas bases de datos!')

# Ejemplo genérico: Si tienes una tabla llamada 'jugadores'
# cursor_sqlite.execute("SELECT * FROM jugadores")
# filas = cursor_sqlite.fetchall()
# for fila in filas:
#     cursor_neon.execute("INSERT INTO jugadores (id, nombre, ...) VALUES (%s, %s, ...)", fila)

# conn_neon.commit()
# print("¡Datos migrados con éxito!")

cursor_sqlite.close()
conn_sqlite.close()
cursor_neon.close()
conn_neon.close()