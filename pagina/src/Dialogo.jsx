import { useEffect, useRef } from "react";

export default function Dialogo({ titulo, aoFechar, children }) {
  const caixa = useRef(null);
  useEffect(() => {
    const atual = caixa.current;
    atual.showModal();
    return () => atual.close();
  }, []);
  return (
    <dialog ref={caixa} aria-label={titulo} onCancel={(e) => { e.preventDefault(); aoFechar(); }}>
      <h2>{titulo}</h2>
      {children}
    </dialog>
  );
}
