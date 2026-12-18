export interface EmptyStateCopy {
  title: string;
  body: string;
}

interface EmptySource {
  name: string;
  status: 'Ready' | 'Processing' | 'Failed';
}

export function emptyThreadCopy(source: EmptySource | null, sourceCount: number): EmptyStateCopy {
  if (!source) {
    if (sourceCount === 0) {
      return {
        title: 'No sources yet',
        body: 'Add a file, URL or text, then ask a question about it.',
      };
    }
    return {
      title: 'Choose a source',
      body: 'Select one in the Sources panel. Answers come only from the selected source.',
    };
  }
  if (source.status === 'Processing') {
    return {
      title: 'Source still processing',
      body: `${source.name} is still being indexed, so questions may not work until it is ready.`,
    };
  }
  if (source.status === 'Failed') {
    return {
      title: 'Source failed to process',
      body: `${source.name} could not be indexed, so answers may fail. Add it again or choose another source.`,
    };
  }
  return {
    title: `Ask about ${source.name}`,
    body: 'Answers come from this source and cite the passages they use. If the evidence is too thin, Bintu says so instead of guessing.',
  };
}

export function pendingLabel(sourceName: string | null): string {
  return sourceName ? `Checking ${sourceName} for evidence…` : 'Checking your sources for evidence…';
}
