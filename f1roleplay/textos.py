"""Textos que a LLM escreveu, guardados pelo jogador na corrida de que falam."""

from .prompts import FORMATOS


def listar(banco, uid):
    """Do mais novo para o mais antigo."""
    return [dict(l) for l in banco.execute(
        "SELECT id, formato, texto, criado, prompt != '' AS tem_prompt FROM textos "
        "WHERE uid=? ORDER BY id DESC", (uid,))]


def guardar(banco, uid, formato, texto, prompt=""):
    """`prompt` é o que gerou o texto; vazio quando não se sabe qual foi."""
    if formato not in FORMATOS:
        raise ValueError("Formato desconhecido.")
    if not texto.strip():
        raise ValueError("Cole o texto antes de guardar.")
    with banco:
        banco.execute("INSERT INTO textos (uid, formato, texto, prompt, criado) "
                      "VALUES (?, ?, ?, ?, datetime('now', 'localtime'))",
                      (uid, formato, texto.strip(), prompt))


def apagar(banco, uid, texto):
    with banco:
        banco.execute("DELETE FROM textos WHERE id=? AND uid=?", (texto, uid))
