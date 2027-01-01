"""Servidor MCP: deixa uma LLM consultar a carreira com as ferramentas de ferramentas.py.

O cliente (Antigravity, Gemini CLI...) abre este programa e conversa por stdio: cada linha da entrada é um
pedido em JSON-RPC, e cada linha da saída, uma resposta. Aqui fica só o protocolo.

Há duas gerações dele. Até 2025-11-25, o cliente se apresenta com "initialize" antes de tudo. Desde 2026-07-28, não
há apresentação: cada pedido diz em "_meta" a versão que usa. Este servidor atende às duas.
https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning
"""

import contextlib
import json
import sys
import traceback

from . import ferramentas

ATUAL = "2026-07-28"
# A 2025-03-26 fica de fora: só ela exige aceitar vários pedidos na mesma linha.
COM_APRESENTACAO = ("2025-11-25", "2025-06-18", "2024-11-05")
SERVIDOR = {"name": "f1-roleplay", "version": "1.1.0"}
CAPACIDADES = {"tools": {}}
CACHE = {"ttlMs": 300_000, "cacheScope": "private"}  # por quanto tempo o cliente pode guardar a lista
_META = "io.modelcontextprotocol/"

JSON_INVALIDO, PEDIDO_INVALIDO, SEM_METODO, PARAMETROS_INVALIDOS, ERRO_INTERNO = -32700, -32600, -32601, -32602, -32603
VERSAO_NAO_ATENDIDA = -32022


class _Erro(Exception):
    """O pedido está errado. Erros que a LLM pode corrigir são ferramentas.Recusa."""

    def __init__(self, codigo, mensagem, dados=None):
        super().__init__(mensagem)
        self.codigo, self.dados = codigo, dados


class Servidor:
    def __init__(self, banco, carreira):
        self.banco, self.carreira = banco, carreira
        self.apresentado = False  # o cliente mandou "initialize"

    def atender(self, mensagem):
        """A resposta à mensagem, ou None quando ela não pede uma."""
        if not isinstance(mensagem, dict) or not isinstance(mensagem.get("method"), str):
            return _falha(mensagem.get("id") if isinstance(mensagem, dict) else None, PEDIDO_INVALIDO,
                          "Pedido inválido.")
        if "id" not in mensagem:
            return None  # é um aviso, como "notifications/initialized"
        numero = mensagem["id"]
        try:
            parametros = mensagem.get("params", {})
            if not isinstance(parametros, dict):
                raise _Erro(PARAMETROS_INVALIDOS, "params precisa ser um objeto.")
            return {"jsonrpc": "2.0", "id": numero, "result": self._resultado(mensagem["method"], parametros)}
        except _Erro as erro:
            return _falha(numero, erro.codigo, str(erro), erro.dados)
        except Exception:
            traceback.print_exc()  # vai para o stderr: a resposta não pode levar caminhos do computador
            return _falha(numero, ERRO_INTERNO, "Erro interno do servidor.")

    def _resultado(self, metodo, parametros):
        if metodo == "initialize":
            self.apresentado = True
            pedida = parametros.get("protocolVersion")
            return {"protocolVersion": pedida if pedida in COM_APRESENTACAO else COM_APRESENTACAO[0],
                    "capabilities": CAPACIDADES, "serverInfo": SERVIDOR, "instructions": ferramentas.INSTRUCOES}
        meta = parametros.get("_meta")
        meta = meta if isinstance(meta, dict) else {}
        sem_apresentacao = f"{_META}protocolVersion" in meta or not self.apresentado
        if sem_apresentacao:
            _conferir(meta)
        if metodo == "server/discover" and sem_apresentacao:
            resultado = {"supportedVersions": [ATUAL], "capabilities": CAPACIDADES,
                         "instructions": ferramentas.INSTRUCOES, **CACHE}
        elif metodo == "ping" and not sem_apresentacao:
            resultado = {}
        elif metodo == "tools/list":
            resultado = {"tools": ferramentas.descrever(), **(CACHE if sem_apresentacao else {})}
        elif metodo == "tools/call":
            resultado = self._chamar(parametros)
        else:
            raise _Erro(SEM_METODO, f"Método desconhecido: {metodo}")
        if sem_apresentacao:
            resultado |= {"resultType": "complete", "_meta": {f"{_META}serverInfo": SERVIDOR}}
        return resultado

    def _chamar(self, parametros):
        nome, argumentos = parametros.get("name"), parametros.get("arguments") or {}
        if not isinstance(nome, str) or nome not in ferramentas.TODAS:
            raise _Erro(PARAMETROS_INVALIDOS, f"Ferramenta desconhecida: {nome}")
        try:
            texto, recusou = ferramentas.chamar(self.banco, self.carreira, nome, argumentos), False
        except ferramentas.Recusa as erro:
            texto, recusou = str(erro), True  # a LLM lê o motivo e tenta de novo
        return {"content": [{"type": "text", "text": texto}], "isError": recusou}


def _conferir(meta):
    versao = meta.get(f"{_META}protocolVersion")
    if not isinstance(versao, str) or not isinstance(meta.get(f"{_META}clientCapabilities"), dict):
        raise _Erro(PARAMETROS_INVALIDOS, "Faltam em _meta a versão do protocolo e as capacidades do cliente.")
    if versao != ATUAL:
        raise _Erro(VERSAO_NAO_ATENDIDA, "Versão do protocolo não atendida.",
                    {"supported": [ATUAL], "requested": versao})


def _falha(numero, codigo, mensagem, dados=None):
    erro = {"code": codigo, "message": mensagem} | ({"data": dados} if dados else {})
    return {"jsonrpc": "2.0", "id": numero, "error": erro}


def servir(banco, carreira, entrada=None, saida=None):
    """Atende até o cliente fechar a entrada."""
    entrada, saida = entrada or sys.stdin.buffer, saida or sys.stdout.buffer
    servidor = Servidor(banco, carreira)
    # Qualquer outra coisa na saída quebraria a conversa: um print esquecido vai para o stderr.
    with contextlib.redirect_stdout(sys.stderr):
        for linha in entrada:
            if not linha.strip():
                continue
            try:
                resposta = servidor.atender(json.loads(linha))
            except ValueError:
                resposta = _falha(None, JSON_INVALIDO, "A linha não é um JSON válido.")
            if resposta:
                saida.write(json.dumps(resposta, ensure_ascii=False).encode() + b"\n")
                saida.flush()
