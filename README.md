# Spotify to YouTube Music High-Precision Migration Framework

Framework em Python de alta fidelidade e desempenho para migração em lote de bibliotecas musicais e playlists do Spotify para o YouTube Music, com classificação heurística de correspondência, persistência em SQLite, processamento concorrente e prevenção contra covers e gravações incorretas.

---

## 🌟 Principais Recursos

- **Algoritmo de Correspondência Ponderado (Fuzzy Matching):**
  - **Título da Faixa (35%)**: Normalização rigorosa, remoção de caracteres especiais e tags (`feat.`, `ft.`, colchetes).
  - **Artista Principal e Secundários (30%)**: Correspondência de nomes e colaborações.
  - **Álbum (15%)**: Validação cruzada com a gravação de origem.
  - **Selo Oficial e ATV (15%)**: Priorização de faixas de catálogo oficial de estúdio (`MUSIC_VIDEO_TYPE_ATV` / `song`).
  - **Filtro de Versões (Penalidade de até -15%)**: Proteção contra versões acústicas, covers, gravações ao vivo não solicitadas, remixes e *slowed/reverb*.

- **Persistência Confiável & Retomada Incremental (SQLite):**
  - Checkpoints contínuos a cada lote.
  - Se a execução for interrompida, continua exatamente de onde parou sem refazer requisições nem duplicar faixas.
  - Cache de buscas para otimização de chamadas de API.

- **Processamento Concorrente com Rate-Limiting Amigável:**
  - `ThreadPoolExecutor` ajustado para contornar bloqueios de taxa de rede sem necessidade de proxies.

- **Rastreabilidade e Auditoria Total:**
  - Tabela completa de auditoria registrando IDs originais do Spotify, IDs do YouTube Music, scores e URLs geradas.
  - Exportação automática de relatórios em CSV com cobertura percentual por playlist.

---

## 📋 Estrutura da Planilha / CSV de Origem

O framework espera um arquivo CSV com as seguintes colunas (compatível com exportações de bibliotecas do Spotify):

| Coluna | Descrição |
|---|---|
| `playlist` | Nome da playlist de destino |
| `playlist_id` | Identificador original no Spotify |
| `posicao` | Posição original da música (ordem mantida na criação) |
| `musica` | Título da faixa |
| `artistas` | Artista ou artistas |
| `album` | Nome do álbum |
| `consulta_youtube` | Consulta preparada de busca (ex: `Música Artista`) |
| `spotify_url` | Link original do Spotify |

---

## 🚀 Instalação e Uso

### 1. Clonar o repositório e preparar o ambiente

```bash
git clone https://github.com/SEU_USUARIO/spotify-to-ytmusic-migrator.git
cd spotify-to-ytmusic-migrator

python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Autenticação no YouTube Music

O framework suporta autenticação direta via headers/cookies do navegador:

1. Acesse `https://music.youtube.com` no seu navegador logado.
2. Abra as Ferramentas do Desenvolvedor (`F12`), aba **Network / Rede**, filtre por `Fetch/XHR`.
3. Clique em uma requisição (ex: `browse`), copie os **Request Headers**.
4. Salve como `browser.json` (ou use a função interativa da biblioteca `ytmusicapi`).

### 3. Execução Passo a Passo

```bash
# 1. Carregar faixas do CSV para o banco SQLite
python migrator.py --import-csv faixas_spotify.csv

# 2. Executar a busca concorrente e classificação das faixas
python migrator.py --match

# 3. Criar as playlists públicas no YouTube Music
python migrator.py --create-playlists

# 4. Adicionar faixas aprovadas na ordem original
python migrator.py --add-tracks

# 5. Exportar relatórios de auditoria e pendências
python migrator.py --report
```

---

## 📊 Estrutura do Projeto

```
.
├── matcher.py        # Algoritmo de scoring e ponderação fuzzy
├── database.py       # Esquema SQLite e controle de checkpoints
├── migrator.py       # Engine principal CLI para execução das etapas
├── requirements.txt  # Dependências do projeto
└── README.md         # Documentação completa
```

---

## 📄 Licença

Distribuído sob a licença MIT. Consulte `LICENSE` para mais informações.
