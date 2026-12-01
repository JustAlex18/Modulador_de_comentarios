import sqlite3
from pathlib import Path
from moderador_ia import analizar_toxicidad

DB_PATH = Path(__file__).resolve().parent / "forotech.db"
conexion = sqlite3.connect(DB_PATH)
cursor = conexion.cursor()

try:
    while True:
        comentario = input("\nIntroduce un comentario (o 'salir'): ")

        if comentario.strip().lower() == "salir":
            print("Cerrando el moderador. ¡Hasta pronto!")
            break

        if not comentario.strip():
            print("Por favor, introduce un comentario no vacío.")
            continue

        try:
            puntuacion = analizar_toxicidad(comentario)
        except Exception as error:
            print(f"No se pudo analizar el comentario: {error}")
            continue

        print(f"Puntuación de toxicidad: {puntuacion}")

        if puntuacion < 0.40:
            print("hermoso comentario chaval, tenkiu")
            estado = "Bueno"
        elif puntuacion <= 0.70:
            print("comentario dudoso detectado, cuidaito chamo")
            estado = "Dudoso"
        else:
            print("comentario toxico detectado, fuera de aqui mano")
            estado = "Toxico"

        # Guardamos en la base de datos
        cursor.execute(
            "INSERT INTO comentarios (comentario_escrito) VALUES (?)",
            (comentario,),
        )
        id_comentario = cursor.lastrowid

        cursor.execute(
            "INSERT INTO moderaciones (tipo_comentario, id_comentario, puntuacion) VALUES (?, ?, ?)",
            (estado, id_comentario, puntuacion),
        )
        conexion.commit()
finally:
    conexion.close()
