"""Carreiras do roleplay: cada uma tem suas temporadas, corridas e perfil.

O jogo identifica a temporada, não a carreira, e o jogador diz a qual carreira
cada temporada pertence.
"""

from .prompts import PERFIL

# A trajetória é escrita pelo jogador e entra na memória, não no perfil do prompt.
CAMPOS = (*PERFIL, "trajetoria")
NOME_MAXIMO = 80
TABELAS_DA_SESSAO = ("pacotes", "eventos", "posicoes", "condicoes", "danos", "notas", "textos")


class NaoExiste(Exception):
    pass


def _nome_valido(nome):
    nome = nome.strip()
    if not nome:
        raise ValueError("Dê um nome à carreira.")
    if len(nome) > NOME_MAXIMO:
        raise ValueError(f"O nome pode ter até {NOME_MAXIMO} letras.")
    return nome


def _buscar(banco, carreira):
    linha = banco.execute("SELECT * FROM carreiras WHERE id=?", (carreira,)).fetchone()
    if not linha:
        raise NaoExiste("Essa carreira não existe mais.")
    return linha


def listar(banco):
    return [{"id": c["id"], "nome": c["nome"], "arquivada": bool(c["arquivada"])}
            for c in banco.execute("SELECT * FROM carreiras ORDER BY id DESC")]


def escolher(banco, carreira=None):
    """Id da carreira pedida ou, sem nenhuma, da mais nova que não está arquivada."""
    todas = listar(banco)
    if carreira is None:
        escolhidas = [c["id"] for c in todas if not c["arquivada"]]
    else:
        escolhidas = [c["id"] for c in todas if c["id"] == carreira]
    if not escolhidas:
        existem = ", ".join(f"{c['id']} ({c['nome']})" for c in todas) or "nenhuma"
        raise NaoExiste(f"Não encontrei a carreira. As que existem: {existem}.")
    return escolhidas[0]


def ver(banco, carreira):
    c = _buscar(banco, carreira)
    return {"id": c["id"], "nome": c["nome"], "arquivada": bool(c["arquivada"]),
            "perfil": perfil(banco, carreira)}


def perfil(banco, carreira):
    salvo = {l["campo"]: l["valor"] for l in banco.execute(
        "SELECT campo, valor FROM perfis WHERE carreira_id=?", (carreira,))}
    return {campo: salvo.get(campo, "") for campo in CAMPOS}


def da_temporada(banco, temporada):
    """Id da carreira da temporada, ou None se o jogador ainda não escolheu."""
    linha = banco.execute("SELECT carreira_id FROM temporadas WHERE temporada_id=?",
                          (temporada,)).fetchone()
    return linha["carreira_id"] if linha else None


def _salvar_perfil(banco, carreira, valores):
    banco.executemany("INSERT OR REPLACE INTO perfis (carreira_id, campo, valor) VALUES (?, ?, ?)",
                      [(carreira, campo, valores.get(campo, "")) for campo in CAMPOS])


def criar(banco, nome, valores, temporada=None):
    nome = _nome_valido(nome)
    with banco:
        carreira = banco.execute("INSERT INTO carreiras (nome) VALUES (?)", (nome,)).lastrowid
        _salvar_perfil(banco, carreira, valores)
        if temporada is not None:
            _ligar(banco, temporada, carreira)
    return carreira


def editar(banco, carreira, nome, valores):
    nome = _nome_valido(nome)
    _buscar(banco, carreira)
    with banco:
        banco.execute("UPDATE carreiras SET nome=? WHERE id=?", (nome, carreira))
        _salvar_perfil(banco, carreira, valores)


def arquivar(banco, carreira, arquivada):
    _buscar(banco, carreira)
    with banco:
        banco.execute("UPDATE carreiras SET arquivada=? WHERE id=?", (int(arquivada), carreira))


def _ligar(banco, temporada, carreira):
    if not banco.execute("SELECT 1 FROM sessoes WHERE temporada_id=?", (temporada,)).fetchone():
        raise NaoExiste("Essa temporada não foi gravada.")
    banco.execute("INSERT OR REPLACE INTO temporadas (temporada_id, carreira_id) VALUES (?, ?)",
                  (temporada, carreira))


def ligar_temporada(banco, temporada, carreira):
    _buscar(banco, carreira)
    with banco:
        _ligar(banco, temporada, carreira)


def soltar_temporada(banco, temporada, carreira):
    """Desfaz a escolha: a temporada volta a ser nova, sem perder corridas nem notas."""
    # O id de cada temporada é a semente da carreira mais 10000 por temporada passada.
    if banco.execute("SELECT 1 FROM importacoes WHERE carreira_id=? AND ? - semente IN "
                     "(0, 10000, 20000, 30000, 40000, 50000, 60000, 70000, 80000, 90000) UNION "
                     "SELECT 1 FROM importadas JOIN sessoes USING (uid) "
                     "WHERE carreira_id=? AND temporada_id=?",
                     (carreira, temporada, carreira, temporada)).fetchone():
        raise ValueError("O save confirma que essa temporada é desta carreira.")
    with banco:
        soltou = banco.execute("DELETE FROM temporadas WHERE temporada_id=? AND carreira_id=?",
                               (temporada, carreira)).rowcount
    if not soltou:
        raise NaoExiste("Essa temporada não está nesta carreira.")


def apagar(banco, carreira, confirmacao):
    """Apaga a carreira e tudo o que foi gravado nela. Exige o nome como confirmação."""
    if confirmacao.strip() != _buscar(banco, carreira)["nome"]:
        raise ValueError("O nome digitado não é o da carreira. Nada foi apagado.")
    da_carreira = ("SELECT uid FROM sessoes WHERE temporada_id IN "
                   "(SELECT temporada_id FROM temporadas WHERE carreira_id=?)")
    with banco:
        for tabela in ("notas", "textos"):
            banco.execute(f"DELETE FROM {tabela} WHERE uid IN (SELECT 'save:' || id FROM importadas "
                          "WHERE carreira_id=?)", (carreira,))
        for tabela in TABELAS_DA_SESSAO:
            banco.execute(f"DELETE FROM {tabela} WHERE uid IN ({da_carreira})", (carreira,))
        banco.execute("DELETE FROM sessoes WHERE temporada_id IN "
                      "(SELECT temporada_id FROM temporadas WHERE carreira_id=?)", (carreira,))
        for tabela in ("temporadas", "perfis", "importadas", "importacoes"):
            banco.execute(f"DELETE FROM {tabela} WHERE carreira_id=?", (carreira,))
        banco.execute("DELETE FROM carreiras WHERE id=?", (carreira,))
        banco.execute("DELETE FROM embeddings")  # é só um cache, e pode ter algo dela
