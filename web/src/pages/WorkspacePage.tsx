const workspaceHtmlUrl = new URL(
  './bintu_rag_web_research_workspace.html',
  import.meta.url,
).href;

export function WorkspacePage() {
  return (
    <div className="fixed inset-0 z-40 w-screen h-screen bg-white overflow-hidden print:static print:w-auto print:h-auto">
      <iframe
        src={workspaceHtmlUrl}
        title="Bintu RAG & Web Research Workspace"
        className="w-full h-full border-0"
      />
    </div>
  );
}
