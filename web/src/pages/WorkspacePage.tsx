const workspaceHtmlUrl = new URL(
  './bintu_rag_web_research_workspace.html',
  import.meta.url,
).href;

export function WorkspacePage() {
  return (
    <div className="h-dvh w-full max-w-full bg-white overflow-hidden print:h-auto print:overflow-visible">
      <iframe
        src={workspaceHtmlUrl}
        title="Bintu RAG & Web Research Workspace"
        className="block h-full w-full max-w-full border-0"
      />
    </div>
  );
}
