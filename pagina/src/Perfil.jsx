import { useEffect, useState } from "react";
import { api } from "./api.js";
import Dialogo from "./Dialogo.jsx";
import { dia, plural } from "./texto.js";

const EM_BRANCO = { titulo: "", nome: "", tratamento: "", nacionalidade: "", personalidade: "", historia: "", trajetoria: "" };

/** Temporadas que podem estar na carreira errada. As que o save confirma ficam de fora. */
function Temporadas({ id, corridas, aoSoltar }) {
  const minhas = corridas.filter((c) => c.carreira === id);
  const certas = minhas.filter((c) => c.momento).map((c) => c.temporada);
  const soltas = [...new Set(minhas.map((c) => c.temporada))].filter((t) => t !== null && !certas.includes(t));
  if (!soltas.length) return null;
  return (
    <div>
      <h3>Temporadas</h3>
      <p className="dica">Está na carreira errada? Solte a temporada, e a página pergunta de novo a qual ela
        pertence. As corridas e notas não se perdem.</p>
      <ul className="itens">{soltas.map((temporada) => {
        const lista = minhas.filter((c) => c.temporada === temporada);
        const primeira = lista.at(-1);
        return (
          <li key={temporada}>
            <span>Começa em {primeira.pista}, {dia(primeira.data)}, com {plural(lista.length, "corrida", "corridas")}</span>
            <button type="button" aria-label={`Soltar a temporada que começa em ${primeira.pista}`}
              onClick={() => aoSoltar(temporada)}>Soltar</button>
          </li>);
      })}</ul>
    </div>
  );
}

/** Edita a carreira `alvo.id` ou cria uma para `alvo.temporada`. */
export default function Perfil({ alvo, corridas, aoFechar, aoSalvar, aoArquivar, aoSoltar, aoApagar }) {
  const [valores, setValores] = useState(alvo.id ? null : EM_BRANCO);
  const [arquivada, setArquivada] = useState(false);
  const [erro, setErro] = useState("");
  const tentar = (acao) => acao().catch((e) => setErro(e.message));

  useEffect(() => {
    if (!alvo.id) return;
    tentar(async () => {
      const c = await api("carreiras/" + alvo.id);
      setValores({ ...EM_BRANCO, ...c.perfil, titulo: c.nome });
      setArquivada(c.arquivada);
    });
  }, []);

  const campo = (nome) => ({
    value: valores[nome], onChange: (e) => setValores({ ...valores, [nome]: e.target.value }),
  });

  function salvar(e) {
    e.preventDefault();
    tentar(async () => {
      let { id } = alvo;
      if (id) await api("carreiras/" + id, valores);
      else ({ id } = await api("carreiras", { ...valores, temporada: alvo.temporada }));
      aoSalvar(id);
    });
  }

  return (
    <Dialogo titulo={alvo.id ? "Editar carreira" : "Nova carreira"} aoFechar={aoFechar}>
      <form onSubmit={salvar}>
        {valores && <>
          <label className="campo">Nome da carreira<input maxLength="80" required autoComplete="off" {...campo("titulo")} /></label>
          <div><h3>Perfil do piloto</h3>
            <p className="dica">Tudo é opcional. Sem um nome aqui, o prompt usa o do jogo.</p></div>
          <label className="campo">Nome do piloto<input autoComplete="off" {...campo("nome")} /></label>
          <label className="campo">Tratamento nos textos
            <select {...campo("tratamento")}>
              <option value="">Não definir</option>
              <option value="masculino">Masculino (o piloto, ele)</option>
              <option value="feminino">Feminino (a piloto, ela)</option>
              <option value="gênero neutro">Neutro</option>
            </select></label>
          <label className="campo">Nacionalidade<input autoComplete="off" {...campo("nacionalidade")} /></label>
          <label className="campo">Personalidade<textarea rows="3" {...campo("personalidade")} /></label>
          <label className="campo">História<textarea rows="4" {...campo("historia")} /></label>
          <div><h3><label htmlFor="trajetoria">A história até aqui</label></h3>
            <p className="dica">O que marcou a carreira e os números não contam: contratos, brigas, promessas.
              Entra só no prompt da corrida mais recente, para não adiantar o futuro nas antigas.</p>
            <textarea id="trajetoria" rows="5" {...campo("trajetoria")} /></div>
          {alvo.id && <Temporadas id={alvo.id} corridas={corridas} aoSoltar={(temporada) => tentar(async () => {
            await api(`carreiras/${alvo.id}/soltar`, { temporada });
            await aoSoltar();
          })} />}
        </>}
        {erro && <p className="erro" role="alert">{erro}</p>}
        <div className="acoes fim">
          <button type="button" onClick={aoFechar}>Cancelar</button>
          <button className="principal" disabled={!valores}>Salvar</button>
        </div>
        {alvo.id && valores && <div className="acoes perigo">
          <button type="button" onClick={() => tentar(async () => {
            await api(`carreiras/${alvo.id}/arquivar`, { arquivada: !arquivada });
            // Ao arquivar, sai dela; ao tirar do arquivo, continua nela.
            aoArquivar(arquivada ? alvo.id : null);
          })}>{arquivada ? "Tirar do arquivo" : "Arquivar carreira"}</button>
          <button type="button" className="apagar" onClick={aoApagar}>Apagar carreira</button>
        </div>}
      </form>
    </Dialogo>
  );
}
