import mysql.connector
from mysql.connector import Error
import config

_conn = None

def get_connection():
    global _conn
    try:
        if _conn is None or not _conn.is_connected():
            _conn = mysql.connector.connect(
                host=config.DB_HOST, port=config.DB_PORT,
                user=config.DB_USER, password=config.DB_PASSWORD,
                database=config.DB_NAME, autocommit=False)
    except Error as e:
        raise ConnectionError(f"Cannot connect to MySQL:\n{e}")
    return _conn

def fetchall(sql, params=()):
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute(sql, params)
    rows = cur.fetchall()
    cur.close()
    return rows

def fetchone(sql, params=()):
    rows = fetchall(sql, params)
    return rows[0] if rows else None

def execute(sql, params=()):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(sql, params)
    conn.commit()
    lid = cur.lastrowid
    cur.close()
    return lid

def close():
    global _conn
    if _conn and _conn.is_connected():
        _conn.close()
        _conn = None
