import { useState } from "react";
import { api } from "./api.js";
import { FORMATOS, plural } from "./texto.js";

/** O servidor marca com \x02 e \x03 as palavras encontradas. */
const marcar = (texto) => texto.split("\x02").flatMap((pedaco, i) => {
  if (!i) return [pedaco];
  const [achada, resto] = pedaco.split("\x03");
  return [<mark key={i}>{achada}</mark>, resto];
});

function nota({ nota: valor, posicoes }, modo) {
  if (modo === "hibrida") {
    return [["palavras", "por palavras"], ["sentido", "por sentido"]].filter(([lado]) => posicoes[lado])
      .map(([lado, nome]) => `${posicoes[lado]}º ${nome}`).join(", ");
  }
  return `${modo === "sentido" ? "semelhança" : "nota"} ${String(valor).replace(".", ",")}`;
}

let ultima = {}; // para a busca continuar na tela depois de abrir uma corrida e voltar

export default function Buscar({ carreira, aoAbrir }) {
  const antes = ultima.carreira === carreira ? ultima : {};
  const [pergunta, setPergunta] = useState(antes.pergunta || "");
  const [formato, setFormato] = useState(antes.formato || "");
  const [modo, setModo] = useState(localStorage.getItem("busca") || "palavras");
  const [achados, setAchados] = useState(antes.achados || null);
  const [ocupado, setOcupado] = useState(""); // "busca" ou "resposta"
  const [erro, setErro] = useState("");
  const [copia, setCopia] = useState("");

  async function copiar() {
    try {
      await navigator.clipboard.writeText(achados.prompt);
      setCopia("Copiado. Cole em outra LLM para comparar a resposta.");
    } catch { setCopia("O navegador não deixou copiar."); }
  }

  async function pedir(o_que) {
    setOcupado(o_que);
    setErro("");
    setCopia("");
    setAchados(null);
    try {
      let novos;
      if (o_que === "resposta") {
        const { resposta, citados, trechos, onde, prompt } = await api("resposta", { carreira, pergunta, formato });
        novos = { modo: "hibrida", lista: trechos, resposta, citados, onde, prompt };
      } else {
        novos = { modo, lista: await api("busca", { carreira, pergunta, formato, modo }) };
      }
      ultima = { carreira, pergunta, formato, achados: novos };
      setAchados(ultima.achados);
    } catch (falha) {
      setErro(falha.message);
    } finally { setOcupado(""); }
  }

  return (
    <main className="buscar">
      <h1>Buscar nos textos</h1>
      <form role="search" onSubmit={(e) => { e.preventDefault(); pedir("busca"); }}>
        <input type="search" aria-label="O que buscar" value={pergunta} onChange={(e) => setPergunta(e.target.value)}
          placeholder="Ex.: toque com Verstappen em Jeddah" />
        <select aria-label="Modo de busca" value={modo} onChange={(e) => {
          setModo(e.target.value);
          localStorage.setItem("busca", e.target.value);
        }}>
          <option value="palavras">Por palavras</option>
          <option value="sentido">Por sentido</option>
          <option value="hibrida">As duas juntas</option>
        </select>
        <select aria-label="Formato" value={formato} onChange={(e) => setFormato(e.target.value)}>
          <option value="">Todos os formatos</option>
          {FORMATOS.map(([valor, nome]) => <option key={valor} value={valor}>{nome}</option>)}
        </select>
        <button className="principal" disabled={!!ocupado || !pergunta.trim()}>
          {ocupado === "busca" ? "Buscando…" : "Buscar"}</button>
        <button type="button" disabled={!!ocupado || !pergunta.trim()} onClick={() => pedir("resposta")}>
          {ocupado === "resposta" ? "Respondendo…" : "Responder"}</button>
      </form>
      {erro && <p className="erro" role="alert">{erro}</p>}
      {achados?.resposta && (
        <section className="resposta" aria-label="Resposta">
          <p>{achados.resposta}</p>
          <small>Escrita por um modelo pequeno, que pode errar. Confira nos trechos abaixo.</small>
          {achados.prompt && (
            <div className="copiar"><button onClick={copiar}>Copiar pergunta e trechos</button>
              <span role="status" className="copia">{copia}</span></div>)}
        </section>)}
      <p className="suave" role="status">{ocupado === "resposta"
        ? "O modelo está lendo os trechos. Pode levar um minuto; a pergunta seguinte sobre a mesma corrida é mais rápida."
        : achados && (achados.resposta && achados.lista.length ? "Trechos que o modelo leu" + (achados.onde && `, só de ${achados.onde}`) : achados.lista.length
        ? plural(achados.lista.length, "trecho encontrado", "trechos encontrados") + ", do mais ao menos relevante"
        : achados.modo === "palavras" ? "Nada encontrado. Esta busca só acha palavras iguais; tente outras ou busque por sentido."
          : "Nenhum texto guardado para buscar.")}</p>
      <ol>
        {achados?.lista.map((c, i) => {
          const [titulo, texto] = c.marcado.split(/\n\n([^]*)/);
          return (
            <li key={i}>
              <h2>{achados.resposta && `[${i + 1}] `}{marcar(titulo)}
                {achados.citados?.includes(i + 1) && <small> · citado na resposta</small>}</h2>
              <div className="guardado">{marcar(texto)}</div>
              <p><button className="link" onClick={() => aoAbrir(c.corrida)}>Abrir a corrida</button>
                <small>{nota(c, achados.modo)}</small></p>
            </li>);
        })}
      </ol>
    </main>
  );
}
