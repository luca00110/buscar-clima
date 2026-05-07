import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()

def get_db_connection():

    conn = psycopg2.connect(os.getenv('DATABASE_URL'))
    return conn

def inicializar_banco():
    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute('''
        CREATE TABLE IF NOT EXISTS historico_clima (
            id SERIAL PRIMARY KEY,
            cidade VARCHAR(255),
            data VARCHAR(50),
            umidade FLOAT,
            vento FLOAT,
            precipitacao FLOAT,
            temp_min FLOAT,
            temp_max FLOAT
        );
    ''')
    conn.commit()
    cur.close()
    conn.close()