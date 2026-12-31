"""Página local para ver as corridas, escrever notas e copiar os prompts."""

import json
import os
import re
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import banco as bd
from . import (busca, carreiras, consulta, corridas, importacao, lembrancas, memoria, pacotes, painel, prompts, respostas,
               resumo, textos)
from .ids import CARREIRAS, MODOS, PISTAS, nome
from .save import SaveIlegivel

PORTA_PADRAO = 8025
TAMANHO_MAXIMO = 1024 * 1024
# Compilado a partir de pagina/ com "npm run build". Fica no git para usar sem Node.
ESTATICO = Path(__file__).with_name("estatico")
TIPOS = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".woff2": "font/woff2"}


def _notas(banco, uid):
    linha = banco.execute("SELECT texto FROM notas WHERE uid=?", (uid,)).fetchone()
    return linha["texto"] if linha else ""


def _texto(corpo, campo):
    valor = corpo.get(campo, "")
    if not isinstance(valor, str):
        raise ValueError(f"\"{campo}\" precisa ser um texto.")
    return valor


def _lista_de_textos(corpo, campo):
    valor = corpo.get(campo, [])
    if not isinstance(valor, list) or not all(isinstance(v, str) for v in valor):
        raise ValueError(f"\"{campo}\" precisa ser uma lista de textos.")
    return valor


def _momento(corrida):
    """[temporada, etapa] como o jogador conta, a partir de 1."""
    return [n + 1 for n in corrida["momento"]] if corrida["momento"] else None


def _resumida(banco, corrida, carreira):
    """O que a lista da página mostra de uma corrida."""
    s, importada = corrida["sessao"], corrida["importada"]
    if s:
        eu = pacotes.ler_classificacao(consulta.pacote(banco, s["uid"], pacotes.CLASSIFICACAO))[s["jogador"]]
        largada, chegada, terminou = eu.grid, eu.posicao, eu.status == resumo.TERMINOU
        sessao, pista = consulta.nome_da_sessao(banco, s), s["pista"]
    else:
        jogador = importacao.origem(banco, importada["carreira_id"])["jogador"]
        _, largada, chegada, terminou, _ = importacao.linha_do_jogador(importada, jogador)
        sessao, pista = "Sprint" if importada["sprint"] else "Corrida", importada["pista"]
    return {
        "id": corrida["numero"],
        "sessao": sessao,
        "pista": nome(PISTAS, pista),
        "modo": nome(MODOS, s["modo"]) if s else None,
        "carreira": carreira,
        # Com temporada e sem carreira, o jogador ainda precisa escolher.
        "temporada": s["temporada_id"] if s and s["modo"] in CARREIRAS else None,
        "momento": _momento(corrida),
        "refeita": corrida.get("refeita", False),
        "data": consulta.trechos(banco, s)[0]["inicio"] if s else None,
        "largada": largada,
        "chegada": chegada,
        "terminou": terminou,
        "tem_notas": bool(_notas(banco, corrida["uid"]).strip()),
    }


def listar_corridas(banco, _corpo):
    """Da mais nova para a mais antiga; as das carreiras importadas, na ordem do save."""
    gravadas = [corridas.buscar(banco, s["id"]) for s in reversed(corridas.terminadas(banco))]
    lista, prontas = [], set()
    importadas = [l["carreira_id"] for l in banco.execute("SELECT carreira_id FROM importacoes")]
    for carreira in [corridas.carreira(banco, c) for c in gravadas] + importadas:
        if carreira in importadas and carreira not in prontas:
            prontas.add(carreira)
            lista += [_resumida(banco, c, carreira)
                      for c in reversed(corridas.da_carreira(banco, carreira))]
    return [_resumida(banco, c, dona) for c in gravadas
            if (dona := corridas.carreira(banco, c)) not in prontas] + lista


def _campeonato(banco, corrida):
    return importacao.campeonato(banco, corrida["importada"]) if corrida["importada"] else []


def ver_corrida(banco, _corpo, numero):
    corrida = corridas.buscar(banco, numero)
    fatos = corridas.fatos(banco, corrida)
    carreira = corridas.carreira(banco, corrida)
    campeonato = _campeonato(banco, corrida)
    return {
        "memoria": memoria.montar(banco, numero, carreira)["secoes"] if carreira else [],
        "sessao": fatos["sessao"], "pista": fatos["pista"], "data": fatos["data"],
        "momento": _momento(corrida),
        "gravada": fatos["gravada"],
        "piloto": fatos["piloto"], "equipe": fatos["equipe"], "carreira": fatos["carreira"],
        "largada": fatos["resultado"]["largada"], "chegada": fatos["resultado"]["chegada"],
        "terminou": corridas.terminou(fatos), "voltas": fatos["voltas"],
        "secoes": ([("Campeonato", campeonato)] if campeonato else []) + resumo.secoes(fatos),
        "notas": _notas(banco, corrida["uid"]),
        "textos": textos.listar(banco, corrida["uid"]),
    }


def salvar_notas(banco, corpo, numero):
    with banco:
        banco.execute("INSERT OR REPLACE INTO notas (uid, texto) VALUES (?, ?)",
                      (corridas.buscar(banco, numero)["uid"], _texto(corpo, "texto")))
    return {}


def guardar_texto(banco, corpo, numero):
    uid = corridas.buscar(banco, numero)["uid"]
    textos.guardar(banco, uid, _texto(corpo, "formato"), _texto(corpo, "texto"), _texto(corpo, "prompt"))
    return textos.listar(banco, uid)


def apagar_texto(banco, _corpo, numero, texto):
    uid = corridas.buscar(banco, numero)["uid"]
    textos.apagar(banco, uid, texto)
    return textos.listar(banco, uid)


def gerar_prompt(banco, corpo, numero):
    # As notas vêm da tela, para o prompt acompanhar o que está sendo digitado.
    corrida = corridas.buscar(banco, numero)
    carreira = corridas.carreira(banco, corrida)
    perfil = carreiras.perfil(banco, carreira) if carreira else {}
    historico, campeonato, ditos, trechos = None, [], [], []
    if carreira and _texto(corpo, "memoria") != "nao":
        campeonato = _campeonato(banco, corrida)
        historico = memoria.montar(banco, numero, carreira)
        # A trajetória é de hoje: numa corrida antiga, ela contaria o futuro.
        historico["trajetoria"] = perfil["trajetoria"] if historico["mais_recente"] else ""
        ditos = lembrancas.anteriores(banco, numero, carreira)
        trechos = lembrancas.escolhidas(ditos, _lista_de_textos(corpo, "trechos"))
    return {"tem_textos": bool(ditos), "pilotos": lembrancas.pilotos(ditos, _texto(corpo, "notas")),
            "trechos": trechos, "prompt": prompts.montar(
        corridas.fatos(banco, corrida), _texto(corpo, "notas"), perfil,
        {campo: _texto(corpo, campo) for campo in ("formato", "idioma", "tom", "veiculo",
                                                   "entrevista")}, historico, campeonato, trechos)}


def buscar_lembrancas(banco, corpo, numero):
    carreira = corridas.carreira(banco, corridas.buscar(banco, numero))
    if not carreira:
        raise ValueError("Esta corrida não é de uma carreira.")
    return lembrancas.buscar(banco, lembrancas.anteriores(banco, numero, carreira),
                             *(_texto(corpo, campo) for campo in ("pergunta", "piloto", "notas")))


def listar_save(banco, _corpo):
    return importacao.disponiveis(banco, Servidor.caminho_do_save)


def importar_save(banco, corpo):
    semente = _numero(corpo, "semente")
    if semente is None:
        raise ValueError("Escolha uma carreira do save.")
    return importacao.importar(banco, semente, Servidor.caminho_do_save)


def atualizar_do_save(banco, _corpo):
    return {"mudaram": importacao.atualizar(banco, Servidor.caminho_do_save)}


def _perfil_enviado(corpo):
    return {campo: _texto(corpo, campo) for campo in carreiras.CAMPOS}


def _numero(corpo, campo):
    valor = corpo.get(campo)
    if valor is not None and (not isinstance(valor, int) or isinstance(valor, bool)
                              or not 0 <= valor < 2 ** 32):
        raise ValueError(f"\"{campo}\" precisa ser um número.")
    return valor


def buscar_nos_textos(banco, corpo):
    return busca.na_carreira(banco, _numero(corpo, "carreira"), _texto(corpo, "pergunta"), _texto(corpo, "formato"),
                             _texto(corpo, "modo"))


def responder(banco, corpo):
    return respostas.responder(banco, _numero(corpo, "carreira"), _texto(corpo, "pergunta"), _texto(corpo, "formato"))


def listar_carreiras(banco, _corpo):
    return carreiras.listar(banco)


def ver_carreira(banco, _corpo, numero):
    return carreiras.ver(banco, numero)


def ver_painel(banco, _corpo, numero):
    carreiras.ver(banco, numero)  # avisa se ela não existe mais
    return painel.montar(banco, numero)


def criar_carreira(banco, corpo):
    return {"id": carreiras.criar(banco, _texto(corpo, "titulo"), _perfil_enviado(corpo),
                                  _numero(corpo, "temporada"))}


def editar_carreira(banco, corpo, numero):
    carreiras.editar(banco, numero, _texto(corpo, "titulo"), _perfil_enviado(corpo))
    return {}


def arquivar_carreira(banco, corpo, numero):
    if not isinstance(corpo.get("arquivada"), bool):
        raise ValueError("Diga se a carreira fica arquivada.")
    carreiras.arquivar(banco, numero, corpo["arquivada"])
    return {}


def _temporada(corpo):
    temporada = _numero(corpo, "temporada")
    if temporada is None:
        raise ValueError("Falta a temporada.")
    return temporada


def ligar_temporada(banco, corpo, numero):
    carreiras.ligar_temporada(banco, _temporada(corpo), numero)
    return {}


def soltar_temporada(banco, corpo, numero):
    carreiras.soltar_temporada(banco, _temporada(corpo), numero)
    return {}


def apagar_carreira(banco, corpo, numero):
    carreiras.apagar(banco, numero, _texto(corpo, "confirmacao"))
    return {}


ROTAS = [
    ("GET", r"/api/corridas", listar_corridas),
    ("GET", r"/api/corridas/(-?\d{1,9})", ver_corrida),
    ("POST", r"/api/corridas/(-?\d{1,9})/notas", salvar_notas),
    ("POST", r"/api/corridas/(-?\d{1,9})/prompt", gerar_prompt),
    ("POST", r"/api/corridas/(-?\d{1,9})/lembrancas", buscar_lembrancas),
    ("POST", r"/api/corridas/(-?\d{1,9})/textos", guardar_texto),
    ("POST", r"/api/corridas/(-?\d{1,9})/textos/(\d{1,9})/apagar", apagar_texto),
    ("POST", r"/api/busca", buscar_nos_textos),
    ("POST", r"/api/resposta", responder),
    ("GET", r"/api/save", listar_save),
    ("POST", r"/api/save", importar_save),
    ("POST", r"/api/save/atualizar", atualizar_do_save),
    ("GET", r"/api/carreiras", listar_carreiras),
    ("POST", r"/api/carreiras", criar_carreira),
    ("GET", r"/api/carreiras/(\d{1,9})", ver_carreira),
    ("GET", r"/api/carreiras/(\d{1,9})/painel", ver_painel),
    ("POST", r"/api/carreiras/(\d{1,9})", editar_carreira),
    ("POST", r"/api/carreiras/(\d{1,9})/arquivar", arquivar_carreira),
    ("POST", r"/api/carreiras/(\d{1,9})/temporadas", ligar_temporada),
    ("POST", r"/api/carreiras/(\d{1,9})/soltar", soltar_temporada),
    ("POST", r"/api/carreiras/(\d{1,9})/apagar", apagar_carreira),
]


class _Pedido(BaseHTTPRequestHandler):
    def do_GET(self):
        self._atender("GET")

    def do_POST(self):
        self._atender("POST")

    def _atender(self, metodo):
        # Impede que outro site aberto no navegador use a página por trás.
        porta = self.server.server_address[1]
        if self.headers.get("Host") not in (f"127.0.0.1:{porta}", f"localhost:{porta}"):
            return self._erro(403, "Endereço não permitido.")
        if metodo == "GET" and not self.path.startswith("/api/"):
            return self._arquivo("index.html" if self.path == "/" else self.path[1:])
        corpo = {}
        if metodo == "POST":
            if self.headers.get_content_type() != "application/json":
                return self._erro(415, "Envie JSON.")
            try:
                tamanho = int(self.headers.get("Content-Length", 0))
                if not 0 <= tamanho <= TAMANHO_MAXIMO:
                    return self._erro(413, "Texto grande demais.")
                corpo = json.loads(self.rfile.read(tamanho))
            except ValueError:
                return self._erro(400, "JSON inválido.")
            if not isinstance(corpo, dict):
                return self._erro(400, "JSON inválido.")
        for metodo_rota, caminho, funcao in ROTAS:
            achou = re.fullmatch(caminho, self.path)
            if achou and metodo_rota == metodo:
                break
        else:
            return self._erro(404, "Página não encontrada.")
        banco = bd.abrir(self.server.caminho_do_banco)
        try:
            resposta = funcao(banco, corpo, *map(int, achou.groups()))
        except (resumo.SemResumo, carreiras.NaoExiste) as erro:
            return self._erro(404, str(erro))
        except (ValueError, SaveIlegivel) as erro:
            return self._erro(400, str(erro))
        finally:
            banco.close()
        self._responder(200, json.dumps(resposta).encode(), "application/json")

    def _arquivo(self, nome_):
        # Só serve o que está na pasta: o caminho pedido nunca chega ao disco.
        arquivos = {a.name: a for a in ESTATICO.iterdir() if a.suffix in TIPOS}
        if nome_ not in arquivos:
            return self._erro(404, "Página não encontrada.")
        self._responder(200, arquivos[nome_].read_bytes(), TIPOS[arquivos[nome_].suffix])

    def _erro(self, codigo, mensagem):
        self.close_connection = True
        self._responder(codigo, json.dumps({"erro": mensagem}).encode(), "application/json")

    def _responder(self, codigo, conteudo, tipo):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(conteudo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(conteudo)

    def log_message(self, *_):
        pass


class Servidor(ThreadingHTTPServer):
    daemon_threads = True
    caminho_do_save = None  # None procura nas pastas do jogo
    # No Windows, reusar o endereço deixaria duas páginas abertas na mesma porta.
    allow_reuse_address = os.name != "nt"

    def __init__(self, caminho_do_banco, porta=PORTA_PADRAO):
        self.caminho_do_banco = caminho_do_banco
        super().__init__(("127.0.0.1", porta), _Pedido)


def servir(caminho_do_banco, porta=PORTA_PADRAO, abrir_navegador=True, caminho_do_save=None):
    Servidor.caminho_do_save = caminho_do_save
    with Servidor(caminho_do_banco, porta) as servidor:
        endereco = f"http://127.0.0.1:{porta}"
        print(f"Página aberta em {endereco}. Aperte Ctrl+C para encerrar.", flush=True)
        if abrir_navegador:
            webbrowser.open(endereco)
        try:
            servidor.serve_forever()
        except KeyboardInterrupt:
            pass
