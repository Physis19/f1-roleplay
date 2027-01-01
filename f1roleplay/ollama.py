"""Conversa com o Ollama, um programa à parte que roda os modelos no computador do jogador.

Ele é opcional: o resto do projeto funciona sem ele.
"""

import json
import urllib.error
import urllib.request

ENDERECO = "http://127.0.0.1:11434"
# Um proxy configurado no sistema não pode receber os textos.
_abrir = urllib.request.build_opener(urllib.request.ProxyHandler({})).open


class SemOllama(ValueError):
    pass


def pedir(caminho, corpo, para_que, limite=120):
    """`para_que` completa o aviso: "<para_que> precisa do Ollama ligado." `limite` em segundos."""
    pedido = urllib.request.Request(f"{ENDERECO}/api/{caminho}", json.dumps(corpo).encode(),
                                    {"Content-Type": "application/json"})
    try:
        with _abrir(pedido, timeout=limite) as resposta:
            return json.load(resposta)
    except urllib.error.HTTPError as erro:
        if erro.code == 404:
            raise SemOllama(f"O modelo não está no Ollama. Baixe com: ollama pull {corpo['model']}") from None
        raise SemOllama(f"O Ollama respondeu com o erro {erro.code}.") from None
    except TimeoutError:
        raise SemOllama("O Ollama demorou demais para responder.") from None
    except OSError:
        raise SemOllama(f"{para_que} precisa do Ollama ligado.") from None
