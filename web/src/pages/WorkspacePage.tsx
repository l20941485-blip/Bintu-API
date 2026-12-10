const workspaceHtmlUrl = new URL(
  './bintu_rag_web_research_workspace.html',
  import.meta.url,
).href;

export function WorkspacePage() {
  return (
    <div className="h-[calc(100vh-3.5rem)] w-full bg-slate-50 overflow-hidden">
      <iframe
        src={workspaceHtmlUrl}
        title="Bintu RAG & Web Research Workspace"
        className="w-full h-full border-0"
      />
    </div>
  );
}
