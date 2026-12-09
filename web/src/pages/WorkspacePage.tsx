import { useEffect, useRef } from 'react';
import rawWorkspaceHtml from './bintu_rag_workspace.html?raw';

export function WorkspacePage() {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const host = containerRef.current;
    if (!host) return;

    const prevHtmlOverflow = document.documentElement.style.overflow;
    const prevBodyOverflow = document.body.style.overflow;
    document.documentElement.style.overflow = 'hidden';
    document.body.style.overflow = 'hidden';

    const parser = new DOMParser();
    const doc = parser.parseFromString(rawWorkspaceHtml, 'text/html');

    const mountedStyles: HTMLStyleElement[] = [];
    doc.head.querySelectorAll('style').forEach((styleEl) => {
      const clone = document.createElement('style');
      clone.textContent = styleEl.textContent || '';
      document.head.appendChild(clone);
      mountedStyles.push(clone);
    });

    const bodyWrapper = document.createElement('div');
    bodyWrapper.className = 'min-h-full w-full pointer-events-auto';
    bodyWrapper.innerHTML = doc.body.innerHTML;
    host.replaceChildren(bodyWrapper);

    const executedScripts: HTMLScriptElement[] = [];
    const scriptElements = Array.from(doc.querySelectorAll('script'));

    scriptElements.forEach((oldScript) => {
      const script = document.createElement('script');
      Array.from(oldScript.attributes).forEach((attr) => {
        script.setAttribute(attr.name, attr.value);
      });
      if (oldScript.textContent) {
        script.textContent = oldScript.textContent;
      }
      document.body.appendChild(script);
      executedScripts.push(script);
    });

    document.dispatchEvent(new Event('DOMContentLoaded', { bubbles: true }));

    return () => {
      executedScripts.forEach((s) => s.remove());
      mountedStyles.forEach((n) => n.remove());
      host.replaceChildren();
      document.documentElement.style.overflow = prevHtmlOverflow;
      document.body.style.overflow = prevBodyOverflow;
    };
  }, []);

  return (
    <div
      ref={containerRef}
      className="bintu-rag-workspace-host fixed inset-0 z-50 overflow-auto pointer-events-auto bg-white dark:bg-slate-950"
    />
  );
}
