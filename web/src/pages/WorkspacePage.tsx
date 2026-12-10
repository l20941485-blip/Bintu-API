const workspaceHtmlUrl = new URL(
  './bintu_rag_web_research_workspace.html',
  import.meta.url,
).href;

export function WorkspacePage() {
  return (
    <div className="min-h-screen h-dvh w-full max-w-full min-w-0 bg-white overflow-hidden print:h-auto print:min-h-0 print:overflow-visible">
      <iframe
        src={workspaceHtmlUrl}
        title="Bintu Research Workspace"
        className="block h-full w-full max-w-full min-w-0 border-0 print:h-auto"
      />
    </div>
  );
}
