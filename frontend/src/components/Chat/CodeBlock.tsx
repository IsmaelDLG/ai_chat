import { useEffect, useRef, useState } from "react";
import { Check, Copy } from "lucide-react";
import { reportError } from "../../state/toastStore";

// Tiempo que se muestra "Copiado" tras pulsar el botón
const COPIED_DURATION_MS = 2000;

// Bloque de código del markdown (<pre>) con botón para copiar su contenido.
// El resaltado lo añade rehype-highlight con clases CSS (ver index.css).
const CodeBlock: React.FC<React.ComponentProps<"pre">> = ({ children }) => {
  const preRef = useRef<HTMLPreElement>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!copied) return;
    const timeout = setTimeout(() => setCopied(false), COPIED_DURATION_MS);
    return () => clearTimeout(timeout);
  }, [copied]);

  const handleCopy = async () => {
    try {
      // textContent: el texto sin las etiquetas del resaltado
      await navigator.clipboard.writeText(preRef.current?.textContent ?? "");
      setCopied(true);
    } catch (error) {
      reportError("No se pudo copiar el código.", error);
    }
  };

  return (
    <div className="relative">
      <pre ref={preRef} className="bg-code pr-12 text-code-foreground">
        {children}
      </pre>
      <button
        type="button"
        onClick={handleCopy}
        className="absolute top-2 right-2 rounded-md p-1.5 text-code-muted transition-colors hover:bg-code-foreground/10 hover:text-code-foreground focus-visible:outline-2 focus-visible:outline-primary"
        title={copied ? "Copiado" : "Copiar código"}
        aria-label={copied ? "Copiado" : "Copiar código"}
      >
        {copied ? <Check className="size-4" /> : <Copy className="size-4" />}
      </button>
    </div>
  );
};

export default CodeBlock;
