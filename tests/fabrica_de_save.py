"""Monta um save falso no formato do jogo, para os testes."""

import hashlib
import hmac
import struct

from f1roleplay import save

EU = 16386
CHAVE = bytes(range(32))  # inventada, só para os testes


def escrever(valor):
    if isinstance(valor, bool):
        return b"bool" + bytes([valor])
    if isinstance(valor, int):
        return b"ui64" + struct.pack("<Q", valor)
    if isinstance(valor, float):
        return b"fp64" + struct.pack("<d", valor)
    if isinstance(valor, bytes):
        return b"bffr" + struct.pack("<I", len(valor)) + valor
    if isinstance(valor, str):
        return b"sstr" + struct.pack("<H", len(valor.encode())) + valor.encode()
    if isinstance(valor, list):
        return b"plst" + struct.pack("<QQ", 1, len(valor)) + b"".join(map(escrever, valor))
    return b"pbag" + bag(valor)


def bag(valores):
    return struct.pack("<QQ", 1, len(valores)) + b"".join(
        bytes([len(chave.encode())]) + chave.encode() + escrever(valor) for chave, valor in valores.items())


def compactar(dados):
    """Quadro zstd válido, só com blocos sem compressão."""
    blocos = [dados[i:i + 100_000] for i in range(0, len(dados), 100_000)]
    return bytes.fromhex("28b52ffd0058") + b"".join(
        (len(b) << 3 | (i == len(blocos) - 1)).to_bytes(3, "little") + b for i, b in enumerate(blocos))


def _cifrar_bloco(chaves, bloco):
    dobro = lambda b: (b << 1) ^ (0x11B if b & 0x80 else 0)
    estado = bytes(a ^ b for a, b in zip(bloco, chaves[0]))
    for i, chave in enumerate(chaves[1:], 1):
        estado = [save._SBOX[estado[(j + 4 * (j % 4)) % 16]] for j in range(16)]
        if i < 14:
            colunas = []
            for c in range(0, 16, 4):
                a = estado[c:c + 4]
                colunas += [dobro(a[j]) ^ dobro(a[(j + 1) % 4]) ^ a[(j + 1) % 4] ^ a[(j + 2) % 4]
                            ^ a[(j + 3) % 4] for j in range(4)]
            estado = colunas
        estado = bytes(a ^ b for a, b in zip(estado, chave))
    return estado


def cifrar(arvore):
    corpo = save.CABECALHO + bytes(4) + compactar(bag(arvore))
    corpo += bytes([16 - len(corpo) % 16]) * (16 - len(corpo) % 16)
    palavras = struct.pack(">60I", *save._expandir(CHAVE))
    chaves = [palavras[i:i + 16] for i in range(0, 240, 16)]
    iv = anterior = bytes(range(16))
    cifrado = b""
    for i in range(0, len(corpo), 16):
        anterior = _cifrar_bloco(chaves, bytes(a ^ b for a, b in zip(corpo[i:i + 16], anterior)))
        cifrado += anterior
    autenticacao = hmac.new(CHAVE, iv + cifrado, hashlib.sha256).digest()
    tamanho = struct.pack("<I", (56 + len(cifrado)) ^ save.MASCARA_DO_TAMANHO)
    return save.MARCA + tamanho + save._mascarar(autenticacao) + save._mascarar(iv) + cifrado


def sessao(tipo, ordem, equipes, pulada=False, abandonos=()):
    """`ordem` traz os pilotos na ordem de chegada; o jogo guarda na ordem dos pilotos."""
    pilotos = sorted(ordem)
    return {"id": tipo, "completion": 2, "skip_state": int(pulada), "race_length": 7,
            "entrants": [n for piloto in pilotos for n in (piloto | equipes[piloto] << 16, 0, 0)],
            "results_list": [ordem.index(piloto) | (5 if piloto in abandonos else 0) << 10
                             for piloto in pilotos]}


def fim_de_semana(pista, sessoes, grid, grid_2=None):
    return {"data": {"track_stat_id": pista, "sessions": [s["id"] for s in sessoes],
                     "session_list": sessoes,
                     "race_starting_grids": {"race": grid, **({"race_2": grid_2} if grid_2 else {})}}}


def carreira(semente, temporadas):
    """`temporadas` é uma lista de listas de fins de semana."""
    return {"data": {"random_seed": semente}, "containers": {"championship_F1_teste": {
        "data": {"F1": {"season_index": len(temporadas) - 1}},
        "containers": {f"season_season_{n}": {
            "data": {"weekend_names": [str(i) for i in range(len(etapas))]},
            "containers": {f"weekend_{i}": etapa for i, etapa in enumerate(etapas)}}
            for n, etapas in enumerate(temporadas)}}}}


def slot(numero, nome, temporada, placar, dados=b"", copia=False):
    campos = {"slot_id": numero, "name": nome, "info_season": temporada, "info_date": 1000 + numero,
              "info_driver": EU, "type_flag": int(copia), "has_started": True, "standings_size": len(placar)}
    for i, (piloto, pontos) in enumerate(placar):
        campos |= {f"info_standings_driver_{i}": piloto, f"info_standings_points_{i}": pontos}
    return campos | ({"data": dados} if dados else {})


def arvore(slots, aberta=None):
    """`aberta` é (número do slot, carreira) da que o jogo deixa fora dos slots."""
    return {"save_game": {"containers": {
        "driver_career_25_SaveSlotGameModeComponent": {
            "data": {"slots": slots, "active_slot_id": aberta[0] if aberta else 999}},
        "gm_driver_career_25": aberta[1] if aberta else {},
        "entrants_system_entrants_system": {"data": {"drivers": {"list": [
            {"stat_id": EU, "first_name": "ANA", "last_name": "PRADO", "nationality": 9}]}}}}}}
