"""
Spotify to YouTube Music Migration Engine
Framework modular de alto desempenho com persistência SQLite,
algoritmo de matching ponderado e integração ytmusicapi.
"""

import os
import sys
import time
import json
import sqlite3
import argparse
import pandas as pd
from concurrent.futures import ThreadPoolExecutor, as_completed
from ytmusicapi import YTMusic
from ytmusicapi.setup import setup_browser

from matcher import evaluate_candidate, normalize_text
from database import init_db

class SpotifyYTMigration:
    def __init__(self, db_path='migration.db', auth_file='browser.json'):
        self.db_path = db_path
        self.auth_file = auth_file
        init_db(self.db_path)
        self.ytm = YTMusic(auth_file) if os.path.exists(auth_file) else None

    def get_conn(self):
        return sqlite3.connect(self.db_path)

    def load_csv(self, csv_path):
        conn = self.get_conn()
        cur = conn.cursor()
        df = pd.read_csv(csv_path)
        print(f"Carregando {len(df)} faixas do CSV {csv_path}...")
        df.to_sql('tracks', conn, if_exists='append', index=False)
        conn.close()
        print("Carga concluída.")

    def search_track(self, row):
        q, musica, artistas, album = row
        ytm = YTMusic()
        try:
            results = ytm.search(q, filter='songs', limit=5)
            if not results:
                results = ytm.search(q, limit=5)
                results = [r for r in results if r.get('resultType') in ('song', 'video')]
            
            best = None
            if results:
                evals = [evaluate_candidate(musica, artistas, album, c) for c in results]
                evals.sort(key=lambda x: x['score'], reverse=True)
                best = evals[0]
                
            if best:
                return (q, best['video_id'], best['cand_title'], best['cand_artists'],
                        best['cand_album'], best['video_type'], best['score'], best['status'],
                        json.dumps(best))
            else:
                return (q, None, None, None, None, None, 0.0, 'NAO_ENCONTRADA', json.dumps({}))
        except Exception as e:
            return (q, None, None, None, None, None, 0.0, 'ERRO', json.dumps({}))

    def run_matching(self, max_workers=4):
        conn = self.get_conn()
        cur = conn.cursor()
        cur.execute('''
            SELECT DISTINCT consulta_youtube, musica, artistas, album 
            FROM tracks 
            WHERE consulta_youtube NOT IN (SELECT query FROM search_cache)
        ''')
        pending = cur.fetchall()
        total = len(pending)
        print(f"Total de consultas pendentes: {total}")
        if total == 0:
            conn.close()
            return

        batch_buffer = []
        processed = 0
        start_time = time.time()

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(self.search_track, row): row for row in pending}
            for future in as_completed(futures):
                res = future.result()
                batch_buffer.append(res)
                processed += 1
                if len(batch_buffer) >= 25 or processed == total:
                    cur.executemany('''
                        INSERT OR REPLACE INTO search_cache 
                        (query, video_id, cand_title, cand_artists, cand_album, video_type, score, status, raw_json)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', batch_buffer)
                    conn.commit()
                    batch_buffer.clear()
                    elapsed = time.time() - start_time
                    rate = processed / elapsed if elapsed > 0 else 0
                    print(f"Progresso: {processed}/{total} ({processed/total*100:.1f}%) | {rate:.1f} req/s", flush=True)
        conn.close()

    def sync_audit(self):
        conn = self.get_conn()
        cur = conn.cursor()
        cur.execute('''
            INSERT OR REPLACE INTO audit (
                playlist_original, playlist_destino_id, posicao_original,
                musica_original, artista_original, album_original, spotify_url,
                youtube_video_id, youtube_url, youtube_titulo, youtube_artista,
                youtube_album, score, status
            )
            SELECT 
                t.playlist,
                p.ytm_playlist_id,
                t.posicao,
                t.musica,
                t.artistas,
                t.album,
                t.spotify_url,
                c.video_id,
                CASE WHEN c.video_id IS NOT NULL THEN 'https://music.youtube.com/watch?v=' || c.video_id ELSE NULL END,
                c.cand_title,
                c.cand_artists,
                c.cand_album,
                c.score,
                c.status
            FROM tracks t
            LEFT JOIN created_playlists p ON t.playlist = p.playlist_name
            LEFT JOIN search_cache c ON t.consulta_youtube = c.query
            ORDER BY t.playlist, t.posicao ASC
        ''')
        conn.commit()
        conn.close()

    def create_playlists(self, privacy='PUBLIC'):
        if not self.ytm:
            raise RuntimeError("YouTube Music não autenticado. Forneça o arquivo auth_file.")
        conn = self.get_conn()
        cur = conn.cursor()
        cur.execute('SELECT playlist, playlist_id, COUNT(*) FROM tracks GROUP BY playlist, playlist_id')
        playlists = cur.fetchall()

        for name, sp_id, count in playlists:
            cur.execute('SELECT ytm_playlist_id FROM created_playlists WHERE playlist_name = ?', (name,))
            row = cur.fetchone()
            if row and row[0]:
                print(f"[EXISTE] {name} -> {row[0]}")
                continue
            print(f"Criando playlist '{name}' ({privacy})...", end=" ", flush=True)
            pl_id = self.ytm.create_playlist(
                title=name,
                description="Migrado do Spotify via Spotify-to-YTM framework.",
                privacy_status=privacy
            )
            cur.execute('''
                INSERT OR REPLACE INTO created_playlists (playlist_name, spotify_id, ytm_playlist_id, total_tracks)
                VALUES (?, ?, ?, ?)
            ''', (name, sp_id, pl_id, count))
            conn.commit()
            print(f"ID: {pl_id}")
            time.sleep(1.0)
        conn.close()

    def add_tracks(self, batch_size=25):
        if not self.ytm:
            raise RuntimeError("YouTube Music não autenticado.")
        self.sync_audit()
        conn = self.get_conn()
        cur = conn.cursor()
        cur.execute('SELECT playlist_name, ytm_playlist_id FROM created_playlists ORDER BY playlist_name')
        playlists = cur.fetchall()

        for pl_name, pl_id in playlists:
            cur.execute('''
                SELECT id, posicao_original, youtube_video_id 
                FROM audit 
                WHERE playlist_original = ? 
                  AND status IN ('ALTA_CONFIANCA', 'MEDIA_CONFIANCA')
                  AND youtube_video_id IS NOT NULL
                  AND id NOT IN (SELECT audit_id FROM added_items WHERE ytm_playlist_id = ?)
                ORDER BY posicao_original ASC
            ''', (pl_name, pl_id))
            pending = cur.fetchall()
            print(f"\nPlaylist '{pl_name}' | Pendentes: {len(pending)}")
            for i in range(0, len(pending), batch_size):
                chunk = pending[i:i + batch_size]
                vids = [item[2] for item in chunk]
                aids = [item[0] for item in chunk]
                self.ytm.add_playlist_items(pl_id, vids, duplicates=True)
                for aid, vid in zip(aids, vids):
                    cur.execute('INSERT OR REPLACE INTO added_items (audit_id, ytm_playlist_id, video_id) VALUES (?, ?, ?)', (aid, pl_id, vid))
                conn.commit()
                print(f"Adicionadas {i+len(chunk)}/{len(pending)} faixas...")
                time.sleep(0.3)
        conn.close()

    def export_reports(self):
        conn = self.get_conn()
        df_audit = pd.read_sql_query('SELECT * FROM audit ORDER BY playlist_original, posicao_original ASC', conn)
        df_audit.to_csv('relatorio_auditoria.csv', index=False, encoding='utf-8')
        
        df_summary = pd.read_sql_query('''
            SELECT 
                p.playlist_name as Playlist,
                p.total_tracks as Originais,
                SUM(CASE WHEN ai.audit_id IS NOT NULL THEN 1 ELSE 0 END) as Adicionadas,
                SUM(CASE WHEN a.status = 'NAO_ENCONTRADA' THEN 1 ELSE 0 END) as Nao_Encontradas,
                ROUND(CAST(SUM(CASE WHEN ai.audit_id IS NOT NULL THEN 1 ELSE 0 END) AS FLOAT) / p.total_tracks * 100, 1) as Cobertura_Pct,
                'https://music.youtube.com/playlist?list=' || p.ytm_playlist_id as Link_YTM
            FROM created_playlists p
            LEFT JOIN audit a ON p.playlist_name = a.playlist_original
            LEFT JOIN added_items ai ON a.id = ai.audit_id
            GROUP BY p.playlist_name, p.ytm_playlist_id, p.total_tracks
            ORDER BY p.playlist_name
        ''', conn)
        df_summary.to_csv('resumo_migracao.csv', index=False, encoding='utf-8')
        conn.close()
        print("Relatórios exportados: relatorio_auditoria.csv e resumo_migracao.csv")

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Spotify to YouTube Music Migration Framework")
    parser.add_argument('--import-csv', help="Caminho do CSV exportado do Spotify")
    parser.add_argument('--match', action='store_true', help="Executar busca concorrente e classificação")
    parser.add_argument('--create-playlists', action='store_true', help="Criar playlists no YouTube Music")
    parser.add_argument('--add-tracks', action='store_true', help="Adicionar faixas aprovadas")
    parser.add_argument('--report', action='store_true', help="Exportar relatórios")
    args = parser.parse_args()

    engine = SpotifyYTMigration()
    if args.import_csv:
        engine.load_csv(args.import_csv)
    if args.match:
        engine.run_matching()
    if args.create_playlists:
        engine.create_playlists()
    if args.add_tracks:
        engine.add_tracks()
    if args.report:
        engine.export_reports()
