import { useEffect, useRef, useState } from "react";
import { api } from "./api.js";

/** Notas da corrida aberta, salvas sozinhas pouco depois de parar de digitar. */
export function useNotas({ aoSalvar, avisar }) {
  const [texto, setTexto] = useState("");
  const [estado, setEstado] = useState("");
  const aberta = useRef(null);
  const pendente = useRef(null); // { id, texto } ainda não salvo
  const espera = useRef(null);

  async function salvar() {
    clearTimeout(espera.current);
    const enviada = pendente.current;
    if (!enviada) return;
    const mostrar = (novo) => { if (aberta.current === enviada.id) setEstado(novo); };
    try {
      await api(`corridas/${enviada.id}/notas`, { texto: enviada.texto });
    } catch (erro) {
      mostrar("erro");
      throw erro;
    }
    if (pendente.current === enviada) pendente.current = null;
    mostrar(pendente.current ? "salvando" : "salvo");
    aoSalvar(enviada.id, enviada.texto);
  }

  function escrever(novo) {
    pendente.current = { id: aberta.current, texto: novo };
    setTexto(novo);
    setEstado("salvando");
    clearTimeout(espera.current);
    espera.current = setTimeout(() => salvar().then(() => avisar(null), avisar), 800);
  }

  function abrir(id, salvas) {
    aberta.current = id;
    const minha = pendente.current?.id === id;
    setTexto(minha ? pendente.current.texto : salvas);
    setEstado(minha ? "salvando" : "");
  }

  useEffect(() => {
    const segurar = (e) => { if (pendente.current) e.preventDefault(); };
    addEventListener("beforeunload", segurar);
    return () => removeEventListener("beforeunload", segurar);
  }, []);

  return { texto, estado, escrever, salvar, abrir };
}
