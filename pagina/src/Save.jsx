import { useEffect, useState } from "react";
import { api } from "./api.js";
import Dialogo from "./Dialogo.jsx";
import { plural } from "./texto.js";

export default function Save({ carreiras, aoFechar, aoImportar }) {
  const [encontradas, setEncontradas] = useState(null);
  const [ocupada, setOcupada] = useState(false);
  const [erro, setErro] = useState("");

  useEffect(() => { api("save").then(setEncontradas).catch((e) => setErro(e.message)); }, []);

  async function importar(semente) {
    setOcupada(true);
    setErro("");
    try {
      const { id } = await api("save", { semente });
      await aoImportar(id);
    } catch (falha) {
      setErro(falha.message);
      setOcupada(false);
    }
  }

  return (
    <Dialogo titulo="Importar do save" aoFechar={aoFechar}>
      <p className="dica">Traz os resultados de todas as corridas, inclusive as simuladas. O save só é lido, nunca
        alterado, e suas notas são mantidas. Depois da primeira vez, a página atualiza sozinha ao abrir.</p>
      <p role="status">{!encontradas && !erro ? "Lendo o save…"
        : encontradas?.length === 0 ? "O save não tem nenhuma carreira de piloto." : ""}</p>
      {erro && <p className="erro" role="alert">{erro}</p>}
      <ul className="itens">{encontradas?.map((c) => {
        const aqui = carreiras.find((x) => x.id === c.carreira);
        return (
          <li key={c.semente}>
            <div>
              <strong>{c.nome}</strong>
              <small>{c.piloto}. Temporada {c.temporada}, P{c.posicao} com {plural(c.pontos, "ponto", "pontos")}</small>
              <small>{aqui && `Em "${aqui.nome}" aqui. `}{c.novas
                ? `${c.novas} de ${plural(c.corridas, "corrida", "corridas")} para importar` : "Tudo importado"}</small>
              {!c.conferida && <small>Atenção: os pontos lidos não batem com a classificação do jogo. Confira antes
                de usar.</small>}
            </div>
            <button disabled={ocupada} onClick={() => importar(c.semente)}>{aqui ? "Atualizar" : "Importar"}</button>
          </li>);
      })}</ul>
      <div className="acoes fim"><button onClick={aoFechar}>Fechar</button></div>
    </Dialogo>
  );
}
