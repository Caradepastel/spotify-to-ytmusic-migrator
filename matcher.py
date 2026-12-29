import unicodedata
import re
from rapidfuzz import fuzz

def normalize_text(text: str) -> str:
    if not text:
        return ""
    text = str(text).lower()
    text = unicodedata.normalize('NFKD', text).encode('ASCII', 'ignore').decode('utf-8')
    text = re.sub(r'[\(\[\{].*?[\)\]\}]', ' ', text)
    text = re.sub(r'\b(feat|ft|featuring)\b\.?', ' ', text)
    text = re.sub(r'[^a-z0-9\s]', ' ', text)
    return " ".join(text.split())

def evaluate_candidate(orig_title, orig_artist, orig_album, candidate):
    cand_title = candidate.get('title', '')
    cand_artists = " ".join([a.get('name', '') for a in candidate.get('artists', []) if a.get('name')])
    album_obj = candidate.get('album')
    cand_album = album_obj.get('name', '') if isinstance(album_obj, dict) else (album_obj or '')
    
    norm_orig_t = normalize_text(orig_title)
    norm_cand_t = normalize_text(cand_title)
    
    norm_orig_a = normalize_text(orig_artist)
    norm_cand_a = normalize_text(cand_artists)
    
    norm_orig_alb = normalize_text(orig_album)
    norm_cand_alb = normalize_text(cand_album)
    
    # 1. Correspondência de Título (max 35)
    t_ratio = fuzz.token_set_ratio(norm_orig_t, norm_cand_t)
    score_title = (t_ratio / 100.0) * 35.0
    
    # 2. Correspondência de Artista (max 30)
    a_ratio = fuzz.token_set_ratio(norm_orig_a, norm_cand_a) if norm_orig_a else 80.0
    score_artist = (a_ratio / 100.0) * 30.0
    
    # 3. Correspondência de Álbum (max 15)
    if norm_orig_alb and norm_cand_alb:
        alb_ratio = fuzz.token_set_ratio(norm_orig_alb, norm_cand_alb)
        score_album = (alb_ratio / 100.0) * 15.0
    else:
        score_album = 10.0 if norm_orig_alb else 15.0
        
    # 4. Fonte Oficial (max 15)
    video_type = candidate.get('videoType', '')
    result_type = candidate.get('resultType', '')
    if video_type == 'MUSIC_VIDEO_TYPE_ATV' or result_type == 'song':
        score_source = 15.0
    elif video_type == 'MUSIC_VIDEO_TYPE_OFFICIAL_SOURCE_MUSIC':
        score_source = 12.0
    else:
        score_source = 8.0
        
    # 5. Penalidade para versões incompatíveis (max 5)
    score_version = 5.0
    penalty_terms = ['live', 'ao vivo', 'concert', 'unplugged', 'acoustic', 'cover', 'karaoke', 
                     'tribute', 'slowed', 'sped up', 'nightcore', 'remix', 'instrumental']
    
    orig_lower = (str(orig_title) + " " + str(orig_album)).lower()
    cand_lower = (str(cand_title) + " " + str(cand_album)).lower()
    
    for term in penalty_terms:
        if term in cand_lower and term not in orig_lower:
            score_version -= 15.0
            break
            
    total_score = max(0.0, min(100.0, score_title + score_artist + score_album + score_source + score_version))
    
    if total_score >= 88.0:
        status = 'ALTA_CONFIANCA'
    elif total_score >= 75.0:
        status = 'MEDIA_CONFIANCA'
    else:
        status = 'REVISAO'
        
    return {
        'score': round(total_score, 1),
        'status': status,
        'video_id': candidate.get('videoId'),
        'cand_title': cand_title,
        'cand_artists': cand_artists,
        'cand_album': cand_album,
        'video_type': video_type
    }
