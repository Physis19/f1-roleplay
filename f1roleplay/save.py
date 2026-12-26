"""Lê as carreiras de piloto do save do F1 25. Nunca escreve no arquivo.

O formato foi documentado pelo projeto Swofty Launcher:
https://github.com/Swofty-Developments/SwoftyLauncher/blob/main/docs/reference/save-format.md

O arquivo é cifrado. A chave não faz parte deste projeto e é lida de um arquivo
local. Dentro do save há uma árvore de "bags" (dicionários) e listas. A carreira aberta por último fica
solta nessa árvore; as outras ficam compactadas, cada uma no seu slot.
"""

import hashlib
import hmac
import os
import re
import shutil
import struct
import subprocess
import sys
import threading
from pathlib import Path

ARQUIVO_STEAM = "savegame@profile#NXDSMWW.BWW"
ARQUIVO_EA = "NXDSMWW.BWW"
ARQUIVO_DA_CHAVE = Path(__file__).resolve().parent.parent / "dados" / "chave-do-save.txt"
MODOS_DE_CARREIRA = re.compile(r"(driver_career_\d+)_SaveSlotGameModeComponent")

MARCA = bytes.fromhex("65ef008a")
MASCARA_DO_TAMANHO = 0xC3615F4E
MASCARA = bytes.fromhex("efa12f8a4e5f61c3f118cdad")
CABECALHO = bytes.fromhex("050000001000000004000000")  # os 4 bytes seguintes mudam entre Steam e EA

PONTOS = (25, 18, 15, 12, 10, 8, 6, 4, 2, 1)
PONTOS_SPRINT = (8, 7, 6, 5, 4, 3, 2, 1)
COMPLETA = 2           # estado de sessão e de temporada
PULADA = 1             # o jogador não participou; 0 é jogada e 2 é simulada
DURACAO_COMPLETA = 7


class SaveIlegivel(Exception):
    """O save não foi encontrado ou não está no formato conhecido."""


# --- Cifra: AES-256-CBC. A biblioteca padrão do Python não tem AES.

def _tabelas():
    exp, log = [0] * 512, [0] * 256
    x = 1
    for i in range(255):
        exp[i] = exp[i + 255] = x
        log[x] = i
        x ^= (x << 1) ^ (0x11B if x & 0x80 else 0)
    sbox = [0] * 256
    for i in range(256):
        b = exp[255 - log[i]] if i else 0
        sbox[i] = b ^ 0x63
        for giro in range(1, 5):
            sbox[i] ^= ((b << giro) | (b >> (8 - giro))) & 0xFF
    inversa = [0] * 256
    for i, valor in enumerate(sbox):
        inversa[valor] = i

    def vezes(a, b):
        return exp[log[a] + log[b]] if a and b else 0
    mistura = [[], [], [], []]
    for i in range(256):
        b = inversa[i]
        palavra = (vezes(b, 14) << 24) | (vezes(b, 9) << 16) | (vezes(b, 13) << 8) | vezes(b, 11)
        for tabela in mistura:
            tabela.append(palavra)
            palavra = (palavra >> 8) | ((palavra & 0xFF) << 24)
    return sbox, inversa, mistura


_SBOX, _INVERSA, _MISTURA = _tabelas()


def _expandir(chave):
    w = list(struct.unpack(">8I", chave))
    constante = 1
    for i in range(8, 60):
        t = w[-1]
        if i % 8 == 0:
            t = ((t << 8) | (t >> 24)) & 0xFFFFFFFF
        if i % 4 == 0:
            t = int.from_bytes(bytes(_SBOX[b] for b in t.to_bytes(4, "big")), "big")
        if i % 8 == 0:
            t ^= constante << 24
            constante <<= 1
        w.append(w[i - 8] ^ t)
    return w


def _decifrar(chave, iv, dados):
    """AES-256-CBC, sem tirar o preenchimento do fim."""
    m0, m1, m2, m3 = _MISTURA
    inv = _INVERSA
    w = _expandir(chave)
    rodadas = [w[i:i + 4] for i in range(56, -1, -4)]
    for i in range(1, 14):
        rodadas[i] = [m0[_SBOX[k >> 24]] ^ m1[_SBOX[k >> 16 & 255]] ^ m2[_SBOX[k >> 8 & 255]]
                      ^ m3[_SBOX[k & 255]] for k in rodadas[i]]
    (p0, p1, p2, p3), meio, (u0, u1, u2, u3) = rodadas[0], rodadas[1:14], rodadas[14]
    v0, v1, v2, v3 = struct.unpack(">4I", iv)
    saida = []
    for c0, c1, c2, c3 in struct.iter_unpack(">4I", dados):
        a, b, c, d = c0 ^ p0, c1 ^ p1, c2 ^ p2, c3 ^ p3
        for k0, k1, k2, k3 in meio:
            a, b, c, d = (
                m0[a >> 24] ^ m1[d >> 16 & 255] ^ m2[c >> 8 & 255] ^ m3[b & 255] ^ k0,
                m0[b >> 24] ^ m1[a >> 16 & 255] ^ m2[d >> 8 & 255] ^ m3[c & 255] ^ k1,
                m0[c >> 24] ^ m1[b >> 16 & 255] ^ m2[a >> 8 & 255] ^ m3[d & 255] ^ k2,
                m0[d >> 24] ^ m1[c >> 16 & 255] ^ m2[b >> 8 & 255] ^ m3[a & 255] ^ k3)
        saida += (
            (inv[a >> 24] << 24 | inv[d >> 16 & 255] << 16 | inv[c >> 8 & 255] << 8 | inv[b & 255]) ^ u0 ^ v0,
            (inv[b >> 24] << 24 | inv[a >> 16 & 255] << 16 | inv[d >> 8 & 255] << 8 | inv[c & 255]) ^ u1 ^ v1,
            (inv[c >> 24] << 24 | inv[b >> 16 & 255] << 16 | inv[a >> 8 & 255] << 8 | inv[d & 255]) ^ u2 ^ v2,
            (inv[d >> 24] << 24 | inv[c >> 16 & 255] << 16 | inv[b >> 8 & 255] << 8 | inv[a & 255]) ^ u3 ^ v3)
        v0, v1, v2, v3 = c0, c1, c2, c3
    return struct.pack(f">{len(saida)}I", *saida)


def _chave():
    """A chave não vem com o projeto: cada um põe a sua em um arquivo que o git ignora."""
    try:
        chave = bytes.fromhex(ARQUIVO_DA_CHAVE.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise SaveIlegivel("Para importar do save, falta o arquivo dados/chave-do-save.txt. O README explica. "
                           "O resto da página funciona sem ele.") from None
    except ValueError:
        chave = b""
    if len(chave) != 32:
        raise SaveIlegivel("O arquivo dados/chave-do-save.txt precisa ter só a chave, com 64 dígitos "
                           "hexadecimais.")
    return chave


def _mascarar(dados):
    return bytes(b ^ MASCARA[i % 12] for i, b in enumerate(dados))


def _descompactar(dados):
    try:
        from compression import zstd  # Python 3.14 ou mais novo
    except ImportError:
        if not shutil.which("zstd"):
            raise SaveIlegivel("Para ler o save, instale o Python 3.14 ou mais novo.") from None
        feito = subprocess.run(["zstd", "-dcq"], input=dados, capture_output=True)
        if feito.returncode:
            raise SaveIlegivel("Uma parte do save não abriu.") from None
        return feito.stdout
    try:
        return zstd.decompress(dados)
    except zstd.ZstdError as erro:
        raise SaveIlegivel("Uma parte do save não abriu.") from erro


def abrir(dados):
    """Decifra o arquivo do save e devolve a árvore que está dentro."""
    if len(dados) < 72 or dados[:4] != MARCA:
        raise SaveIlegivel("Esse arquivo não é um save do F1 25.")
    if struct.unpack_from("<I", dados, 4)[0] ^ MASCARA_DO_TAMANHO != len(dados) or len(dados) % 16 != 8:
        raise SaveIlegivel("O save está incompleto. O jogo pode estar salvando agora; tente de novo.")
    chave = _chave()
    # A autenticação confirma, antes de decifrar, que a chave e o formato são os esperados.
    autenticacao, iv, corpo = _mascarar(dados[8:40]), _mascarar(dados[40:56]), dados[56:]
    if not hmac.compare_digest(hmac.new(chave, iv + corpo, hashlib.sha256).digest(), autenticacao):
        raise SaveIlegivel("A chave não abre este save. Confira dados/chave-do-save.txt; se ela está certa, "
                           "o jogo pode ter sido atualizado.")
    aberto = _decifrar(chave, iv, corpo)
    if not aberto.startswith(CABECALHO):
        raise SaveIlegivel("O formato do save não é o conhecido. O jogo pode ter sido atualizado.")
    return ler_bag(_descompactar(aberto[16:-aberto[-1]]))


# --- Árvore de bags e listas

_NUMEROS = {tipo: struct.Struct("<" + formato) for tipo, formato in {
    b"si08": "b", b"ui08": "B", b"si16": "h", b"ui16": "H", b"si32": "i", b"ui32": "I",
    b"si64": "q", b"ui64": "Q", b"auid": "Q", b"fp32": "f", b"fp64": "d", b"blwt": "f",
    b"bool": "?"}.items()}
_BYTES = {b"rgba": 4, b"vec2": 8, b"vec3": 12, b"vec4": 16, b"quat": 16, b"mat4": 64,
          b"shnm": 16, b"woid": 16, b"matp": 16}
_TEXTOS = {b"st32": 1, b"st64": 1, b"s128": 1, b"s256": 2, b"sstr": 2, b"dstr": 4, b"uist": 4,
           b"bffr": 4}


def ler_bag(dados):
    p = 0

    def pegar(n):
        nonlocal p
        if n > len(dados) - p:
            raise SaveIlegivel("O save terminou antes da hora.")
        p += n
        return dados[p - n:p]

    def inteiro(n):
        return int.from_bytes(pegar(n), "little")

    def valor():
        tipo = pegar(4)
        if tipo == b"pbag":
            return bag()
        if tipo == b"plst":
            pegar(8)
            return [valor() for _ in range(inteiro(8))]
        if tipo in _NUMEROS:
            return _NUMEROS[tipo].unpack(pegar(_NUMEROS[tipo].size))[0]
        if tipo in _TEXTOS:
            texto = pegar(inteiro(_TEXTOS[tipo]))
            return texto if tipo == b"bffr" else texto.decode("utf-8", "replace")
        if tipo in _BYTES:
            return pegar(_BYTES[tipo])
        if tipo == b"dbrf":
            return [inteiro(4) for _ in range(inteiro(1))] if inteiro(1) else None
        raise SaveIlegivel("O save tem um tipo de dado desconhecido. O jogo pode ter sido atualizado.")

    def bag():
        pegar(8)
        return {pegar(inteiro(1)).decode("utf-8", "replace"): valor() for _ in range(inteiro(8))}

    try:
        return bag()
    except RecursionError:
        raise SaveIlegivel("O save não está no formato conhecido.") from None


# --- Carreiras

def pontos(posicao, sprint):
    tabela = PONTOS_SPRINT if sprint else PONTOS
    return tabela[posicao - 1] if posicao <= len(tabela) else 0


def tabela(corridas):
    """Campeonato depois das corridas: [(piloto, pontos)], do líder ao último.

    O desempate é pelas melhores posições, sem contar as sprints.
    """
    somas, chegadas = {}, {}
    for corrida in corridas:
        for piloto, _, _, chegada, _, ganhos in corrida["dados"]["classificacao"]:
            somas[piloto] = somas.get(piloto, 0) + ganhos
            contagem = chegadas.setdefault(piloto, [0] * 32)
            if not corrida["sprint"]:
                contagem[chegada] -= 1
    return sorted(somas.items(), key=lambda item: (-item[1], chegadas[item[0]]))


def _resultado(sessao):
    """[(piloto, equipe, situação)] na ordem de chegada.

    Cada piloto ocupa 3 números em "entrants". Os resultados estão na mesma ordem
    dos pilotos: 5 bits de posição, 5 de posição pela volta mais rápida e a situação.
    """
    pilotos = sessao["entrants"][::3]
    ordem = sorted((r & 31, r >> 10, piloto) for r, piloto in zip(sessao["results_list"], pilotos))
    return [(piloto & 0xFFFF, piloto >> 16 & 0xFFFF, situacao) for _, situacao, piloto in ordem]


def _corridas_do_fim_de_semana(temporada, etapa, dados):
    sessoes = {s["id"]: s for s in dados["session_list"] if s["completion"] == COMPLETA}
    tem_sprint = 16 in dados["sessions"]
    corridas = []
    for tipo in (15, 16):
        if tipo not in sessoes:
            continue
        sprint = tem_sprint and tipo == 15
        grid = dados.get("race_starting_grids", {}).get("race_2" if tipo == 16 else "race", [])
        anteriores = dados["sessions"][:dados["sessions"].index(tipo)]
        corridas.append({
            "temporada": temporada, "etapa": etapa, "sprint": sprint,
            "pista": dados["track_stat_id"],
            "dados": {
                "classificacao": [
                    [piloto, equipe, grid.index(piloto) + 1 if piloto in grid else 0, chegada,
                     situacao == 0, pontos(chegada, sprint)]
                    for chegada, (piloto, equipe, situacao) in enumerate(_resultado(sessoes[tipo]), 1)],
                "sessoes": [{"tipo": i, "pulada": sessoes[i]["skip_state"] == PULADA,
                             "ordem": [piloto for piloto, _, _ in _resultado(sessoes[i])]}
                            for i in anteriores if i in sessoes],
                "encurtada": sessoes[tipo]["race_length"] != DURACAO_COMPLETA,
            }})
    return corridas


def _calendario(temporada, etapas):
    """Pista de cada etapa, inclusive as que faltam; vazio se o save não disser todas."""
    pistas = [temporada["containers"].get(f"weekend_{etapa}", {}).get("data", {}).get("track_stat_id")
              for etapa in range(etapas)]
    return [] if None in pistas else pistas


def _montar_carreira(modo, slot, estado, pilotos):
    campeonato = next(c for nome, c in estado["containers"].items() if nome.startswith("championship_F1_"))
    atual = next(iter(campeonato["data"].values()))["season_index"]
    if atual != slot["info_season"]:
        raise SaveIlegivel("A carreira aberta no jogo não é a do slot.")
    temporadas, corridas = [], []
    for n in range(atual + 1):
        temporada = campeonato["containers"][f"season_season_{n}"]
        etapas = len(temporada["data"]["weekend_names"])
        for etapa in range(etapas):
            corridas += _corridas_do_fim_de_semana(
                n, etapa, temporada["containers"][f"weekend_{etapa}"]["data"])
        temporadas.append({"etapas": etapas, "pistas": _calendario(temporada, etapas),
                           "completa": any(c["temporada"] == n and c["etapa"] == etapas - 1
                                           and not c["sprint"] for c in corridas)})
    jogador = slot["info_driver"]
    criado = pilotos.get(jogador, {})
    do_jogo = {slot[f"info_standings_driver_{i}"]: slot[f"info_standings_points_{i}"]
               for i in range(slot["standings_size"])}
    calculada = dict(tabela([c for c in corridas if c["temporada"] == atual]))
    return {
        # O gravador recebe este mesmo número como id da primeira temporada.
        "semente": estado["data"]["random_seed"],
        "modo": modo,
        "nome": slot["name"],
        "salva_em": slot["info_date"],
        "jogador": jogador,
        "piloto": f"{criado.get('first_name', '')} {criado.get('last_name', '')}".strip(),
        "nacionalidade": criado.get("nationality", 0),
        "temporadas": temporadas,
        "corridas": corridas,
        # Refazer a classificação do jogo a partir das corridas prova que a leitura está certa.
        "conferida": all(calculada.get(piloto, 0) == total for piloto, total in do_jogo.items()),
    }


def _mais_atual(do_slot, modo, slot, aberto, pilotos):
    """A carreira aberta no jogo, que o slot pode guardar com uma corrida de atraso."""
    try:
        aberta = _montar_carreira(modo, slot, aberto, pilotos)
    except (SaveIlegivel, LookupError, TypeError, StopIteration):
        if do_slot:
            return do_slot
        raise
    if do_slot and (aberta["semente"] != do_slot["semente"]
                    or (aberta["conferida"], len(aberta["corridas"]))
                    < (do_slot["conferida"], len(do_slot["corridas"]))):
        return do_slot
    return aberta


def _ler_carreiras(arvore):
    conteudo = arvore["save_game"]["containers"]
    pilotos = {p["stat_id"]: p for p in
               conteudo["entrants_system_entrants_system"]["data"]["drivers"]["list"]}
    carreiras = {}
    for nome, componente in conteudo.items():
        achou = MODOS_DE_CARREIRA.fullmatch(nome)
        if not achou:
            continue
        modo = achou[1]
        aberto = conteudo.get(f"gm_{modo}")
        for slot in componente["data"]["slots"]:
            if slot["type_flag"] or not slot["has_started"]:  # cópias que o jogo faz antes da corrida
                continue
            carreira = None
            if slot.get("data"):
                estado = ler_bag(_descompactar(slot["data"]))[f"gm_{modo}"]
                carreira = _montar_carreira(modo, slot, estado, pilotos)
            if slot["slot_id"] == componente["data"]["active_slot_id"]:
                carreira = _mais_atual(carreira, modo, slot, aberto, pilotos)
            if not carreira:
                continue
            anterior = carreiras.get(carreira["semente"])
            # A mesma carreira pode estar salva em mais de um slot: vale a mais nova.
            if not anterior or anterior["salva_em"] < carreira["salva_em"]:
                carreiras[carreira["semente"]] = carreira
    return sorted(carreiras.values(), key=lambda c: -c["salva_em"])


# --- Onde o save fica

def _pastas_da_steam():
    if sys.platform == "win32":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as chave:
                yield Path(winreg.QueryValueEx(chave, "SteamPath")[0])
        except OSError:
            pass
        yield Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Steam"
    else:
        yield Path.home() / ".local/share/Steam"


def procurar():
    """O save usado por último, entre os da Steam e do EA app."""
    achados = {arquivo for pasta in _pastas_da_steam()
               for arquivo in pasta.glob(f"userdata/*/3059520/remote/{ARQUIVO_STEAM}")}
    if os.environ.get("LOCALAPPDATA"):
        achados.add(Path(os.environ["LOCALAPPDATA"]) / "F1 25/savegame/ea/profile" / ARQUIVO_EA)
    achados = [a for a in achados if a.is_file()]
    if not achados:
        raise SaveIlegivel("Não encontrei o save do F1 25 neste computador.")
    return max(achados, key=lambda a: a.stat().st_mtime)


_trava = threading.Lock()
_lido = (None, None)  # (arquivo e data, carreiras)


def carreiras(caminho=None):
    """Carreiras de piloto do save, da jogada por último para a mais antiga."""
    global _lido
    try:
        caminho = Path(caminho) if caminho else procurar()
        with _trava:
            estado = caminho.stat()
            marca = (str(caminho), estado.st_mtime_ns, estado.st_size)
            if _lido[0] != marca:
                _lido = (marca, _ler_carreiras(abrir(caminho.read_bytes())))
            return _lido[1]
    except OSError as erro:
        raise SaveIlegivel(f"Não consegui ler o save: {erro.strerror}.") from erro
    except (LookupError, TypeError, StopIteration, struct.error) as erro:
        raise SaveIlegivel("O formato do save não é o conhecido. O jogo pode ter sido atualizado.") from erro
