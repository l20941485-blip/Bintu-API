import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import type { Source } from '../types/source';
import { useSources } from '../hooks/useSources';
import { SourceLibrary } from '../components/sources/SourceLibrary';
import { ChatPanel } from '../components/chat/ChatPanel';
import { SourceDetailPanel } from './SourceDetailPanel';

type MobileTab = 'sources' | 'chat' | 'details';

export function ResearchPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const { data: sources = [] } = useSources();
  const [selectedSource, setSelectedSource] = useState<Source | null>(null);
  const [showDetails, setShowDetails] = useState(false);
  const [mobileTab, setMobileTab] = useState<MobileTab>('chat');

  useEffect(() => {
    const requestedId = searchParams.get('sourceId');
    if (!requestedId || sources.length === 0) {
      return;
    }

    const matched = sources.find((item) => item.id === requestedId);
    if (matched) {
      setSelectedSource(matched);
      setMobileTab('chat');
      const nextParams = new URLSearchParams(searchParams);
      nextParams.delete('sourceId');
      setSearchParams(nextParams, { replace: true });
    }
  }, [searchParams, setSearchParams, sources]);

  const handleSelectSource = (source: Source) => {
    setSelectedSource(source);
    setShowDetails(true);
    setMobileTab('details');
  };

  const handleAskSource = (source: Source) => {
    setSelectedSource(source);
    setMobileTab('chat');
  };

  return (
    <div className="h-[calc(100vh-3.5rem)] bg-slate-50">
      {/* Mobile tabs */}
      <div className="lg:hidden border-b border-slate-200 bg-white">
        <div className="flex" role="tablist" aria-label="Workspace sections">
          <button
            role="tab"
            aria-selected={mobileTab === 'sources'}
            aria-controls="panel-sources"
            className={`flex-1 px-4 py-2.5 text-sm font-medium text-center border-b-2 transition-colors ${
              mobileTab === 'sources'
                ? 'border-primary-600 text-primary-700'
                : 'border-transparent text-slate-500 hover:text-slate-700'
            }`}
            onClick={() => setMobileTab('sources')}
          >
            Sources
          </button>
          <button
            role="tab"
            aria-selected={mobileTab === 'chat'}
            aria-controls="panel-chat"
            className={`flex-1 px-4 py-2.5 text-sm font-medium text-center border-b-2 transition-colors ${
              mobileTab === 'chat'
                ? 'border-primary-600 text-primary-700'
                : 'border-transparent text-slate-500 hover:text-slate-700'
            }`}
            onClick={() => setMobileTab('chat')}
          >
            Chat
          </button>
          <button
            role="tab"
            aria-selected={mobileTab === 'details'}
            aria-controls="panel-details"
            className={`flex-1 px-4 py-2.5 text-sm font-medium text-center border-b-2 transition-colors ${
              mobileTab === 'details'
                ? 'border-primary-600 text-primary-700'
                : 'border-transparent text-slate-500 hover:text-slate-700'
            }`}
            onClick={() => setMobileTab('details')}
          >
            Details
          </button>
        </div>
      </div>

      {/* Mobile panels */}
      <div className="lg:hidden h-[calc(100vh-3.5rem-2.75rem)]">
        <div
          id="panel-sources"
          role="tabpanel"
          className={`h-full ${mobileTab === 'sources' ? 'block' : 'hidden'}`}
        >
          <SourceLibrary
            selectedSource={selectedSource}
            onSelectSource={handleSelectSource}
            onAskSource={handleAskSource}
          />
        </div>
        <div
          id="panel-chat"
          role="tabpanel"
          className={`h-full ${mobileTab === 'chat' ? 'block' : 'hidden'}`}
        >
          <ChatPanel
            selectedSource={selectedSource}
            isDetailsOpen={showDetails}
            onToggleDetails={() => setShowDetails((prev) => !prev)}
          />
        </div>
        <div
          id="panel-details"
          role="tabpanel"
          className={`h-full overflow-y-auto bg-white ${mobileTab === 'details' ? 'block' : 'hidden'}`}
        >
          <SourceDetailPanel
            source={selectedSource}
            onAsk={handleAskSource}
            onDeleted={(deletedId) =>
              setSelectedSource((prev) => (prev?.id === deletedId ? null : prev))
            }
          />
        </div>
      </div>

      {/* Desktop rail + main workspace */}
      <div className="hidden lg:grid lg:grid-cols-12 lg:h-[calc(100vh-3.5rem)]">
        <div className="col-span-3 border-r border-slate-200 bg-white overflow-y-auto">
          <SourceLibrary
            selectedSource={selectedSource}
            onSelectSource={handleSelectSource}
            onAskSource={handleAskSource}
          />
        </div>
        <div
          className={`${
            showDetails ? 'lg:col-span-6' : 'lg:col-span-9'
          } overflow-hidden flex flex-col bg-slate-50`}
        >
          <ChatPanel
            selectedSource={selectedSource}
            isDetailsOpen={showDetails}
            onToggleDetails={() => setShowDetails((prev) => !prev)}
          />
        </div>
        {showDetails && (
          <div className="lg:col-span-3 border-l border-slate-200 bg-white overflow-y-auto">
            <SourceDetailPanel
              source={selectedSource}
              onAsk={handleAskSource}
              onDeleted={(deletedId) =>
                setSelectedSource((prev) => (prev?.id === deletedId ? null : prev))
              }
            />
          </div>
        )}
      </div>
    </div>
  );
}
