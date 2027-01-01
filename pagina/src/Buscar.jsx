import { useState } from "react";
import { api } from "./api.js";
import { FORMATOS, plural } from "./texto.js";

/** O servidor marca com \x02 e \x03 as palavras encontradas. */
const marcar = (texto) => texto.split("\x02").flatMap((pedaco, i) => {
  if (!i) return [pedaco];
  const [achada, resto] = pedaco.split("\x03");
  return [<mark key={i}>{achada}</mark>, resto];
});

function Trecho({ trecho, numero, aoAbrir }) {
  const [titulo, texto] = trecho.marcado.split(/\n\n([^]*)/);
  return (
    <li>
      <h2>{numero && `[${numero}] `}{marcar(titulo)}</h2>
      <div className="guardado">{marcar(texto)}</div>
      <button className="link" onClick={() => aoAbrir(trecho.corrida)}>Abrir a corrida</button>
    </li>);
}

let ultima = {}; // para a busca continuar na tela depois de abrir uma corrida e voltar

export default function Buscar({ carreira, aoAbrir }) {
  const antes = ultima.carreira === carreira ? ultima : {};
  const [pergunta, setPergunta] = useState(antes.pergunta || "");
  const [formato, setFormato] = useState(antes.formato || "");
  const [achados, setAchados] = useState(antes.achados || null); // { pergunta, formato, trechos, aviso }
  const [resposta, setResposta] = useState(antes.resposta || null);
  const [ocupado, setOcupado] = useState(""); // "busca" ou "resposta"
  const [erro, setErro] = useState("");
  const [copia, setCopia] = useState("");

  async function pedir(o_que, tarefa) {
    setOcupado(o_que);
    setErro("");
    setCopia("");
    try {
      await tarefa();
    } catch (falha) { setErro(falha.message); } finally { setOcupado(""); }
  }

  const buscar = () => pedir("busca", async () => {
    setAchados(null);
    setResposta(null);
    const novos = { pergunta, formato, ...await api("busca", { carreira, pergunta, formato }) };
    ultima = { carreira, pergunta, formato, achados: novos };
    setAchados(novos);
  });

  // Responde ao que foi buscado, e não ao que estiver sendo digitado depois.
  const responder = () => pedir("resposta", async () => {
    const nova = await api("resposta", { carreira, pergunta: achados.pergunta, formato: achados.formato });
    ultima = { ...ultima, resposta: nova };
    setResposta(nova);
  });

  async function copiar() {
    try {
      await navigator.clipboard.writeText(resposta.prompt);
      setCopia("Copiado. Cole em outra LLM para comparar a resposta.");
    } catch { setCopia("O navegador não deixou copiar."); }
  }

  const lidos = resposta?.trechos.map((trecho, i) => ({ trecho, numero: i + 1 })) || [];
  const citados = lidos.filter((l) => resposta.citados.includes(l.numero));
  const outros = lidos.filter((l) => !resposta.citados.includes(l.numero));
  const listar = (itens) => <ol>{itens.map((l) => <Trecho key={l.numero} {...l} aoAbrir={aoAbrir} />)}</ol>;

  return (
    <main className="buscar">
      <h1>Buscar nos textos</h1>
      <form role="search" onSubmit={(e) => { e.preventDefault(); buscar(); }}>
        <input type="search" aria-label="O que buscar" value={pergunta} onChange={(e) => setPergunta(e.target.value)}
          placeholder="Um assunto ou uma pergunta" />
        <select aria-label="Formato" value={formato} onChange={(e) => setFormato(e.target.value)}>
          <option value="">Todos os formatos</option>
          {FORMATOS.map(([valor, nome]) => <option key={valor} value={valor}>{nome}</option>)}
        </select>
        <button className="principal" disabled={!!ocupado || !pergunta.trim()}>
          {ocupado === "busca" ? "Buscando…" : "Buscar"}</button>
      </form>
      {erro && <p className="erro" role="alert">{erro}</p>}
      {achados?.aviso && <p className="suave">{achados.aviso}</p>}
      {achados && !achados.aviso && !resposta && (
        <div className="responder">
          <button disabled={!!ocupado} onClick={responder}>{ocupado === "resposta" ? "Respondendo…" : "Responder à pergunta"}</button>
          <small role="status">{ocupado === "resposta"
            ? "O modelo está lendo os textos. Pode levar um minuto."
            : "Um modelo no seu computador lê os textos e escreve uma resposta."}</small>
        </div>)}
      {resposta && (
        <section className="resposta" aria-label="Resposta">
          <p role="status">{resposta.resposta}</p>
          <small>Escrita por um modelo pequeno, que pode errar. Confira nos trechos abaixo.</small>
          {resposta.prompt && (
            <div className="copiar"><button onClick={copiar}>Copiar pergunta e trechos</button>
              <span role="status" className="copia">{copia}</span></div>)}
        </section>)}
      {resposta ? <>
        {citados.length > 0 && <p className="suave">{citados.length > 1 ? "Trechos citados" : "Trecho citado"}</p>}
        {listar(citados)}
        {outros.length > 0 && (
          <details key={resposta.resposta}>
            <summary>{citados.length ? "Ver o resto do que o modelo leu" : "Ver o que o modelo leu"} ({outros.length})
              {resposta.onde && `, só de ${resposta.onde}`}</summary>
            {listar(outros)}
          </details>)}
      </> : achados && <>
        <p className="suave" role="status">{achados.trechos.length
          ? plural(achados.trechos.length, "trecho encontrado", "trechos encontrados") + ", do mais ao menos relevante"
          : achados.aviso ? "Nada encontrado. Sem o Ollama, a busca só acha palavras iguais." : "Nenhum texto guardado para buscar."}</p>
        <ol>{achados.trechos.map((t, i) => <Trecho key={i} trecho={t} aoAbrir={aoAbrir} />)}</ol>
      </>}
    </main>
  );
}
