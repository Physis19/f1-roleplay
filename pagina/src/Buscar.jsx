import { useState } from "react";
import { api } from "./api.js";
import { FORMATOS, plural } from "./texto.js";

/** O servidor marca com \x02 e \x03 as palavras encontradas. */
const marcar = (texto) => texto.split("\x02").flatMap((pedaco, i) => {
  if (!i) return [pedaco];
  const [achada, resto] = pedaco.split("\x03");
  return [<mark key={i}>{achada}</mark>, resto];
});

let ultima = {}; // para a busca continuar na tela depois de abrir uma corrida e voltar

export default function Buscar({ carreira, aoAbrir }) {
  const antes = ultima.carreira === carreira ? ultima : {};
  const [pergunta, setPergunta] = useState(antes.pergunta || "");
  const [formato, setFormato] = useState(antes.formato || "");
  const [achados, setAchados] = useState(antes.achados || null);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState("");

  async function buscar(e) {
    e.preventDefault();
    setOcupado(true);
    setErro("");
    try {
      const novos = await api("busca", { carreira, pergunta, formato });
      ultima = { carreira, pergunta, formato, achados: novos };
      setAchados(novos);
    } catch (falha) {
      setAchados(null);
      setErro(falha.message);
    } finally { setOcupado(false); }
  }

  return (
    <main className="buscar">
      <h1>Buscar nos textos</h1>
      <form role="search" onSubmit={buscar}>
        <input type="search" aria-label="O que buscar" value={pergunta} onChange={(e) => setPergunta(e.target.value)}
          placeholder="Ex.: toque com Verstappen em Jeddah" />
        <select aria-label="Formato" value={formato} onChange={(e) => setFormato(e.target.value)}>
          <option value="">Todos os formatos</option>
          {FORMATOS.map(([valor, nome]) => <option key={valor} value={valor}>{nome}</option>)}
        </select>
        <button className="principal" disabled={ocupado || !pergunta.trim()}>Buscar</button>
      </form>
      {erro && <p className="erro" role="alert">{erro}</p>}
      <p className="suave" role="status">{achados && (achados.length
        ? plural(achados.length, "trecho encontrado", "trechos encontrados") + ", do mais ao menos relevante"
        : "Nada encontrado. A busca só acha palavras iguais; tente outras.")}</p>
      <ol>
        {achados?.map((c, i) => {
          const [titulo, texto] = c.marcado.split(/\n\n([^]*)/);
          return (
            <li key={i}>
              <h2>{marcar(titulo)}</h2>
              <div className="guardado">{marcar(texto)}</div>
              <p><button className="link" onClick={() => aoAbrir(c.corrida)}>Abrir a corrida</button>
                <small>nota {c.nota.toFixed(2).replace(".", ",")}</small></p>
            </li>);
        })}
      </ol>
    </main>
  );
}
