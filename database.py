import sqlite3

def init_db(db_path='migration.db'):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    
    cur.execute('''
    CREATE TABLE IF NOT EXISTS tracks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        playlist TEXT,
        playlist_id TEXT,
        posicao INTEGER,
        musica TEXT,
        artistas TEXT,
        album TEXT,
        consulta_youtube TEXT,
        spotify_url TEXT
    )
    ''')
    
    cur.execute('''
    CREATE TABLE IF NOT EXISTS search_cache (
        query TEXT PRIMARY KEY,
        video_id TEXT,
        cand_title TEXT,
        cand_artists TEXT,
        cand_album TEXT,
        video_type TEXT,
        score REAL,
        status TEXT,
        raw_json TEXT
    )
    ''')
    
    cur.execute('''
    CREATE TABLE IF NOT EXISTS audit (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        playlist_original TEXT,
        playlist_destino_id TEXT,
        posicao_original INTEGER,
        musica_original TEXT,
        artista_original TEXT,
        album_original TEXT,
        spotify_url TEXT,
        youtube_video_id TEXT,
        youtube_url TEXT,
        youtube_titulo TEXT,
        youtube_artista TEXT,
        youtube_album TEXT,
        score REAL,
        status TEXT,
        data_processamento TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        erro TEXT
    )
    ''')
    
    cur.execute('''
    CREATE TABLE IF NOT EXISTS created_playlists (
        playlist_name TEXT PRIMARY KEY,
        spotify_id TEXT,
        ytm_playlist_id TEXT,
        total_tracks INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    cur.execute('''
    CREATE TABLE IF NOT EXISTS added_items (
        audit_id INTEGER PRIMARY KEY,
        ytm_playlist_id TEXT,
        video_id TEXT,
        added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    conn.commit()
    conn.close()
