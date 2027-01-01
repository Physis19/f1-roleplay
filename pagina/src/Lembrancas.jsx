import { useState } from "react";
import { api } from "./api.js";
import Dobra from "./Dobra.jsx";
import { plural } from "./texto.js";

const MAXIMO = 5;
const chave = (corrida) => "trechos:" + corrida;

/** Os trechos escolhidos antes para a corrida, que continuam valendo ao voltar a ela. */
export function trechosSalvos(corrida) {
  try {
    const ids = JSON.parse(localStorage.getItem(chave(corrida)));
    return Array.isArray(ids) ? ids.filter((id) => typeof id === "string").slice(0, MAXIMO) : [];
  } catch { return []; }
}

function Trecho({ trecho: t, escolhido, cheio, alternar }) {
  return (
    <article className={escolhido ? "escolhido" : ""}>
      <h3>{t.onde} | {t.parte}</h3>
      <div className="guardado">{t.texto}</div>
      <button onClick={alternar} disabled={!escolhido && cheio}>{escolhido ? "Tirar do prompt" : "Usar no prompt"}</button>
    </article>);
}

/** Falas de corridas anteriores que o jogador escolhe levar para o prompt. */
export default function Lembrancas({ corrida, notas, ditos, aoMudar }) {
  const [pergunta, setPergunta] = useState("");
  const [achados, setAchados] = useState(null); // { trechos, aviso }
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState("");
  const escolhidos = ditos.trechos.map((t) => t.id);
  const outros = achados?.trechos.filter((t) => !escolhidos.includes(t.id));

  async function buscar(pedido) {
    setOcupado(true);
    setErro("");
    try {
      setAchados(await api(`corridas/${corrida}/lembrancas`, { pergunta: "", piloto: "", notas, ...pedido }));
    } catch (falha) { setErro(falha.message); } finally { setOcupado(false); }
  }

  function mudar(ids) {
    localStorage.setItem(chave(corrida), JSON.stringify(ids));
    aoMudar(ids);
  }

  return (
    <Dobra titulo="O que já foi dito" resumo={escolhidos.length
      ? `${plural(escolhidos.length, "trecho", "trechos")} no prompt` : "Traga falas de corridas anteriores"}>
      <div className="lembrancas">
        {ditos.trechos.map((t) => <Trecho key={t.id} trecho={t} escolhido
          alternar={() => mudar(escolhidos.filter((id) => id !== t.id))} />)}
        {ditos.pilotos.length > 0 && <div className="acoes" role="group" aria-label="Pilotos citados nas notas">
          {ditos.pilotos.map((p) => <button key={p} disabled={ocupado} onClick={() => buscar({ piloto: p })}>Sobre {p}</button>)}
        </div>}
        <form role="search" onSubmit={(e) => { e.preventDefault(); buscar({ pergunta }); }}>
          <input type="search" aria-label="Buscar em textos anteriores" value={pergunta}
            onChange={(e) => setPergunta(e.target.value)} placeholder="Outro assunto" />
          <button disabled={ocupado || !pergunta.trim()}>{ocupado ? "Buscando…" : "Buscar"}</button>
        </form>
        {erro && <p className="erro" role="alert">{erro}</p>}
        {achados?.aviso && <p className="suave">{achados.aviso}</p>}
        {escolhidos.length >= MAXIMO && <p className="suave">O limite é de {MAXIMO} trechos. Tire um para usar outro.</p>}
        <p className="suave" role="status">{outros && !outros.length && "Nada mais encontrado."}</p>
        {outros?.map((t) => <Trecho key={t.id} trecho={t} cheio={escolhidos.length >= MAXIMO}
          alternar={() => mudar([...escolhidos, t.id])} />)}
      </div>
    </Dobra>
  );
}
