"""Banco SQLite com as sessões gravadas."""

import sqlite3
from pathlib import Path

CAMINHO_PADRAO = Path(__file__).resolve().parent.parent / "dados" / "f1roleplay.db"

ESQUEMA = """
CREATE TABLE IF NOT EXISTS sessoes (
    id               INTEGER PRIMARY KEY,
    uid              TEXT NOT NULL UNIQUE,  -- uint64 em hexadecimal: não cabe no INTEGER
    inicio           TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    jogador          INTEGER,
    tipo             INTEGER,
    pista            INTEGER,
    modo             INTEGER,
    temporada_id     INTEGER,
    fim_de_semana_id INTEGER,
    sessao_id        INTEGER
);

-- Versão mais recente de cada pacote, sem interpretar: se a leitura de algum
-- campo estiver errada, basta corrigir o código, sem precisar correr de novo.
CREATE TABLE IF NOT EXISTS pacotes (
    uid   TEXT NOT NULL,
    tipo  INTEGER NOT NULL,
    carro INTEGER NOT NULL,                 -- -1 quando vale para todos
    dados BLOB NOT NULL,
    PRIMARY KEY (uid, tipo, carro)
);

-- "desfeito" marca o que aconteceu num trecho apagado por flashback.
CREATE TABLE IF NOT EXISTS eventos (
    id       INTEGER PRIMARY KEY,
    uid      TEXT NOT NULL,
    tempo    REAL NOT NULL,
    codigo   TEXT NOT NULL,
    dados    BLOB NOT NULL,
    desfeito INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS eventos_uid ON eventos (uid, tempo);

-- Uma linha sempre que posição, volta, pit ou status de um carro muda.
CREATE TABLE IF NOT EXISTS posicoes (
    id       INTEGER PRIMARY KEY,
    uid      TEXT NOT NULL,
    tempo    REAL NOT NULL,
    carro    INTEGER NOT NULL,
    posicao  INTEGER NOT NULL,
    volta    INTEGER NOT NULL,
    pit      INTEGER NOT NULL,
    status   INTEGER NOT NULL,
    desfeito INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS posicoes_uid ON posicoes (uid, tempo);

-- Uma linha sempre que algum dano de um carro muda (0 a 100; falhas são 0 ou 1).
-- É assim que uma batida no muro aparece: o evento COLL só existe entre carros.
CREATE TABLE IF NOT EXISTS danos (
    id                INTEGER PRIMARY KEY,
    uid               TEXT NOT NULL,
    tempo             REAL NOT NULL,
    carro             INTEGER NOT NULL,
    asa_dianteira_esq INTEGER NOT NULL,
    asa_dianteira_dir INTEGER NOT NULL,
    asa_traseira      INTEGER NOT NULL,
    assoalho          INTEGER NOT NULL,
    difusor           INTEGER NOT NULL,
    lateral           INTEGER NOT NULL,
    falha_drs         INTEGER NOT NULL,
    falha_ers         INTEGER NOT NULL,
    cambio            INTEGER NOT NULL,
    motor             INTEGER NOT NULL,
    motor_estourado   INTEGER NOT NULL,
    motor_travado     INTEGER NOT NULL,
    desfeito          INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS danos_uid ON danos (uid, tempo);

-- Uma linha sempre que o clima ou o safety car muda.
CREATE TABLE IF NOT EXISTS condicoes (
    id         INTEGER PRIMARY KEY,
    uid        TEXT NOT NULL,
    tempo      REAL NOT NULL,
    clima      INTEGER NOT NULL,
    safety_car INTEGER NOT NULL,
    temp_pista INTEGER NOT NULL,
    temp_ar    INTEGER NOT NULL,
    desfeito   INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS condicoes_uid ON condicoes (uid, tempo);

-- Notas do jogador. O uid é o do primeiro trecho da sessão, que não muda se ela
-- for retomada depois.
CREATE TABLE IF NOT EXISTS notas (
    uid   TEXT PRIMARY KEY,
    texto TEXT NOT NULL
);

-- O que a LLM escreveu sobre a corrida. O uid é o mesmo das notas.
CREATE TABLE IF NOT EXISTS textos (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    uid     TEXT NOT NULL,
    formato TEXT NOT NULL,
    texto   TEXT NOT NULL,
    prompt  TEXT NOT NULL,                  -- o que gerou o texto; vazio se não se sabe
    criado  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS textos_uid ON textos (uid);

-- Os chunks dos textos em números, para a busca por sentido. É só um cache: o que faltar
-- é calculado de novo.
CREATE TABLE IF NOT EXISTS embeddings (
    modelo TEXT NOT NULL,
    chunk  TEXT NOT NULL,                   -- SHA-256 do texto do chunk
    vetor  BLOB NOT NULL,                   -- floats de 32 bits
    PRIMARY KEY (modelo, chunk)
);

CREATE TABLE IF NOT EXISTS carreiras (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    nome      TEXT NOT NULL,
    arquivada INTEGER NOT NULL DEFAULT 0
);

-- A que carreira pertence cada temporada do jogo, por escolha do jogador.
CREATE TABLE IF NOT EXISTS temporadas (
    temporada_id INTEGER PRIMARY KEY,
    carreira_id  INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS perfis (
    carreira_id INTEGER NOT NULL,
    campo       TEXT NOT NULL,
    valor       TEXT NOT NULL,
    PRIMARY KEY (carreira_id, campo)
);

-- De que carreira do save veio cada carreira importada. A semente é o número que
-- o jogo sorteia ao criar a carreira e também manda como temporada_id na telemetria.
CREATE TABLE IF NOT EXISTS importacoes (
    carreira_id INTEGER PRIMARY KEY,
    semente     INTEGER NOT NULL UNIQUE,
    dados       TEXT NOT NULL               -- JSON: jogador, piloto e temporadas
);

-- Corridas lidas do save. O uid liga à gravação da mesma corrida, se houver: é o
-- do primeiro trecho, como nas notas.
CREATE TABLE IF NOT EXISTS importadas (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    carreira_id INTEGER NOT NULL,
    temporada   INTEGER NOT NULL,           -- a partir de 0, como a etapa
    etapa       INTEGER NOT NULL,
    sprint      INTEGER NOT NULL,
    pista       INTEGER NOT NULL,
    uid         TEXT,
    dados       TEXT NOT NULL,              -- JSON: classificação e sessões
    UNIQUE (carreira_id, temporada, etapa, sprint)
);
CREATE INDEX IF NOT EXISTS importadas_uid ON importadas (uid);
"""


def abrir(caminho=CAMINHO_PADRAO):
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    conexao = sqlite3.connect(caminho, timeout=10)  # o gravador pode estar escrevendo
    conexao.row_factory = sqlite3.Row
    conexao.execute("PRAGMA journal_mode = WAL")
    conexao.execute("PRAGMA synchronous = NORMAL")
    conexao.executescript(ESQUEMA)
    return conexao


def abrir_para_leitura(caminho=CAMINHO_PADRAO):
    """Conexão que o próprio SQLite impede de escrever. Não cria nem atualiza o banco."""
    conexao = sqlite3.connect(f"{Path(caminho).resolve().as_uri()}?mode=ro", timeout=10, uri=True)
    conexao.row_factory = sqlite3.Row
    # A busca por sentido grava o que calcula. A tabela temporária tem o mesmo nome, fica no lugar da outra e some
    # com a conexão.
    conexao.executescript("""
        CREATE TEMP TABLE embeddings (modelo TEXT, chunk TEXT, vetor BLOB, PRIMARY KEY (modelo, chunk));
        INSERT INTO temp.embeddings SELECT modelo, chunk, vetor FROM main.embeddings;
    """)
    return conexao
