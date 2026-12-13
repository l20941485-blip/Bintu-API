import { useEffect, useState } from "react";
import {
  ActivityIndicator,
  Linking,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import type { Session } from "@supabase/supabase-js";

import { bintuApiUrl } from "./supabase";

type KnowledgeDocument = {
  document_id: string;
  canonical_url: string;
  title: string | null;
  updated_at: string;
  revision_count: number;
};

type DocumentChunk = {
  chunk_id: string;
  chunk_index: number;
  heading_path: string[];
  preview: string;
};

type DocumentDetails = {
  document: {
    document_id: string;
    canonical_url: string;
    title: string | null;
  };
  revision: {
    revision_id: string;
    source_url: string;
    extracted_at: string;
    status: string;
  };
  chunk_count: number;
  chunks: DocumentChunk[];
};

type VerificationStatus = "verified" | "source_unavailable" | "unverified";

const VERIFICATION_NOTES: Record<VerificationStatus, string> = {
  verified: "Verified",
  source_unavailable: "Source unavailable for verification",
  unverified: "Unverified quote",
};

function readVerification(value: unknown): VerificationStatus {
  return value === "verified" || value === "source_unavailable" ? value : "unverified";
}

type RagCitation = {
  chunk_id: string;
  document_id: string;
  source_url: string;
  final_url: string | null;
  heading_path: string[];
  quote: string;
  verification_status: VerificationStatus;
  citation_origin: string;
};

type RagAnswer = {
  answer: string;
  insufficient_evidence: boolean;
  abstention_reason: string | null;
  citations: RagCitation[];
};

type MobileView = "library" | "ask";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((item) => typeof item === "string");
}

function readDocument(value: unknown): KnowledgeDocument {
  if (
    !isRecord(value) ||
    typeof value.document_id !== "string" ||
    typeof value.canonical_url !== "string" ||
    !(typeof value.title === "string" || value.title === null) ||
    typeof value.updated_at !== "string" ||
    typeof value.revision_count !== "number"
  ) {
    throw new Error("The API returned an invalid knowledge document.");
  }
  return {
    document_id: value.document_id,
    canonical_url: value.canonical_url,
    title: value.title,
    updated_at: value.updated_at,
    revision_count: value.revision_count,
  };
}

function readDocumentDetails(value: unknown): DocumentDetails {
  if (!isRecord(value) || !isRecord(value.document) || !isRecord(value.revision)) {
    throw new Error("The API returned invalid document details.");
  }
  const document = value.document;
  const revision = value.revision;
  if (
    typeof document.document_id !== "string" ||
    typeof document.canonical_url !== "string" ||
    !(typeof document.title === "string" || document.title === null) ||
    typeof revision.revision_id !== "string" ||
    typeof revision.source_url !== "string" ||
    typeof revision.extracted_at !== "string" ||
    typeof revision.status !== "string" ||
    typeof value.chunk_count !== "number" ||
    !Array.isArray(value.chunks)
  ) {
    throw new Error("The API returned invalid document details.");
  }
  const chunks = value.chunks.map((item): DocumentChunk => {
    if (
      !isRecord(item) ||
      typeof item.chunk_id !== "string" ||
      typeof item.chunk_index !== "number" ||
      !isStringArray(item.heading_path) ||
      typeof item.preview !== "string"
    ) {
      throw new Error("The API returned an invalid document section.");
    }
    return {
      chunk_id: item.chunk_id,
      chunk_index: item.chunk_index,
      heading_path: item.heading_path,
      preview: item.preview,
    };
  });
  return {
    document: {
      document_id: document.document_id,
      canonical_url: document.canonical_url,
      title: document.title,
    },
    revision: {
      revision_id: revision.revision_id,
      source_url: revision.source_url,
      extracted_at: revision.extracted_at,
      status: revision.status,
    },
    chunk_count: value.chunk_count,
    chunks,
  };
}

function readRagAnswer(value: unknown): RagAnswer {
  if (
    !isRecord(value) ||
    typeof value.answer !== "string" ||
    typeof value.insufficient_evidence !== "boolean" ||
    !Array.isArray(value.citations)
  ) {
    throw new Error("The API returned an invalid answer.");
  }
  const citations = value.citations.map((item): RagCitation => {
    if (
      !isRecord(item) ||
      typeof item.chunk_id !== "string" ||
      typeof item.document_id !== "string" ||
      typeof item.source_url !== "string" ||
      !(typeof item.final_url === "string" || item.final_url === null) ||
      !isStringArray(item.heading_path) ||
      typeof item.quote !== "string"
    ) {
      throw new Error("The API returned an invalid citation.");
    }
    return {
      chunk_id: item.chunk_id,
      document_id: item.document_id,
      source_url: item.source_url,
      final_url: item.final_url,
      heading_path: item.heading_path,
      quote: item.quote,
      verification_status: readVerification(item.verification_status),
      citation_origin: typeof item.citation_origin === "string" ? item.citation_origin : "chunk_evidence",
    };
  });
  return {
    answer: value.answer,
    insufficient_evidence: value.insufficient_evidence,
    abstention_reason: typeof value.abstention_reason === "string" ? value.abstention_reason : null,
    citations,
  };
}

function apiErrorMessage(value: unknown): string | undefined {
  if (!isRecord(value) || !isRecord(value.detail)) return undefined;
  return typeof value.detail.message === "string"
    ? value.detail.message
    : undefined;
}

async function requestJson(
  path: string,
  session: Session,
  method = "GET",
  payload?: Record<string, unknown>,
): Promise<unknown> {
  const response = await fetch(`${bintuApiUrl}${path}`, {
    method,
    headers: {
      Authorization: `Bearer ${session.access_token}`,
      ...(payload ? { "Content-Type": "application/json" } : {}),
    },
    ...(payload ? { body: JSON.stringify(payload) } : {}),
  });
  let body: unknown;
  try {
    body = await response.json();
  } catch {
    throw new Error(`The API returned an unreadable response (HTTP ${response.status}).`);
  }
  if (!response.ok) {
    throw new Error(
      apiErrorMessage(body) ?? `The request failed (HTTP ${response.status}).`,
    );
  }
  return body;
}

function formatDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString();
}

export function KnowledgeScreen({
  session,
  onSignOut,
}: {
  session: Session;
  onSignOut: () => void;
}) {
  const [view, setView] = useState<MobileView>("library");
  const [documents, setDocuments] = useState<KnowledgeDocument[]>([]);
  const [totalDocuments, setTotalDocuments] = useState(0);
  const [selectedDocumentId, setSelectedDocumentId] = useState<string | null>(null);
  const [details, setDetails] = useState<DocumentDetails | null>(null);
  const [visibleChunkCount, setVisibleChunkCount] = useState(5);
  const [url, setUrl] = useState("");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<RagAnswer | null>(null);
  const [errorMessage, setErrorMessage] = useState("");
  const [notice, setNotice] = useState("");
  const [busyAction, setBusyAction] = useState("");

  async function loadDocuments(offset = 0, append = false): Promise<void> {
    setBusyAction("documents");
    setErrorMessage("");
    try {
      const payload = await requestJson(
        `/api/v1/mobile/rag/documents?limit=20&offset=${offset}`,
        session,
      );
      if (
        !isRecord(payload) ||
        !Array.isArray(payload.documents) ||
        typeof payload.total !== "number"
      ) {
        throw new Error("The API returned an invalid document list.");
      }
      const nextDocuments = payload.documents.map(readDocument);
      setDocuments((current) =>
        append ? [...current, ...nextDocuments] : nextDocuments,
      );
      setTotalDocuments(payload.total);
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : "Could not load your library.",
      );
    } finally {
      setBusyAction("");
    }
  }

  async function loadDetails(documentId: string): Promise<void> {
    setBusyAction("details");
    setErrorMessage("");
    try {
      const payload = await requestJson(
        `/api/v1/mobile/rag/documents/${encodeURIComponent(documentId)}`,
        session,
      );
      setDetails(readDocumentDetails(payload));
      setSelectedDocumentId(documentId);
      setVisibleChunkCount(5);
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : "Could not load this document.",
      );
      throw error;
    } finally {
      setBusyAction("");
    }
  }

  useEffect(() => {
    void loadDocuments().catch(() => undefined);
  }, [session.access_token]);

  async function ingestUrl(): Promise<void> {
    setErrorMessage("");
    setNotice("");
    let parsedUrl: URL;
    try {
      parsedUrl = new URL(url.trim());
    } catch {
      setErrorMessage("Enter a complete webpage address, such as https://example.com.");
      return;
    }
    if (!["http:", "https:"].includes(parsedUrl.protocol)) {
      setErrorMessage("Only public HTTP and HTTPS webpages can be added.");
      return;
    }

    setBusyAction("ingest");
    try {
      const payload = await requestJson(
        "/api/v1/mobile/rag/ingest",
        session,
        "POST",
        { url: parsedUrl.toString() },
      );
      if (!isRecord(payload) || typeof payload.document_id !== "string") {
        throw new Error("The API returned an invalid ingestion result.");
      }
      setUrl("");
      setNotice("Page added to your knowledge. You can now ask questions about it.");
      await loadDocuments();
      await loadDetails(payload.document_id);
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : "Could not add this page.",
      );
    } finally {
      setBusyAction("");
    }
  }

  async function refreshDocument(): Promise<void> {
    if (!selectedDocumentId) return;
    setBusyAction("refresh");
    setErrorMessage("");
    setNotice("");
    try {
      await requestJson(
        `/api/v1/mobile/rag/documents/${encodeURIComponent(selectedDocumentId)}/refresh`,
        session,
        "POST",
        {},
      );
      await loadDocuments();
      await loadDetails(selectedDocumentId);
      setNotice("Document refreshed. Its latest revision is ready to search.");
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : "Could not refresh this document.",
      );
    } finally {
      setBusyAction("");
    }
  }

  async function askQuestion(): Promise<void> {
    const query = question.trim();
    if (!query) {
      setErrorMessage("Write a question to search your knowledge.");
      return;
    }
    setBusyAction("ask");
    setErrorMessage("");
    setNotice("");
    setAnswer(null);
    try {
      const payload = await requestJson(
        "/api/v1/mobile/rag/answers",
        session,
        "POST",
        {
          query,
          limit: 5,
          ...(selectedDocumentId ? { document_id: selectedDocumentId } : {}),
        },
      );
      setAnswer(readRagAnswer(payload));
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : "Could not answer this question.",
      );
    } finally {
      setBusyAction("");
    }
  }

  async function openSource(urlToOpen: string): Promise<void> {
    try {
      await Linking.openURL(urlToOpen);
    } catch {
      setErrorMessage("This source could not be opened on your device.");
    }
  }

  const selectedDocument = documents.find(
    (document) => document.document_id === selectedDocumentId,
  );

  return (
    <>
      <View style={styles.accountCard}>
        <View style={styles.accountText}>
          <Text style={styles.eyebrow}>SIGNED IN</Text>
          <Text style={styles.email}>{session.user.email}</Text>
        </View>
        <Pressable accessibilityRole="button" onPress={onSignOut}>
          <Text style={styles.link}>Sign out</Text>
        </Pressable>
      </View>

      <View style={styles.tabs}>
        <Pressable
          accessibilityRole="tab"
          accessibilityState={{ selected: view === "library" }}
          onPress={() => setView("library")}
          style={[styles.tab, view === "library" && styles.activeTab]}
        >
          <Text style={styles.tabText}>My knowledge</Text>
        </Pressable>
        <Pressable
          accessibilityRole="tab"
          accessibilityState={{ selected: view === "ask" }}
          onPress={() => setView("ask")}
          style={[styles.tab, view === "ask" && styles.activeTab]}
        >
          <Text style={styles.tabText}>Ask a question</Text>
        </Pressable>
      </View>

      {errorMessage ? <Text accessibilityRole="alert" style={styles.error}>{errorMessage}</Text> : null}
      {notice ? <Text style={styles.notice}>{notice}</Text> : null}

      {view === "library" ? (
        <>
          <View style={styles.card}>
            <Text style={styles.eyebrow}>BUILD YOUR KNOWLEDGE</Text>
            <Text style={styles.title}>Add a webpage</Text>
            <Text style={styles.muted}>
              Bintu safely extracts a public page and stores its source and citations for later questions.
            </Text>
            <TextInput
              accessibilityLabel="Public webpage URL"
              autoCapitalize="none"
              autoCorrect={false}
              keyboardType="url"
              onChangeText={setUrl}
              onSubmitEditing={() => void ingestUrl()}
              placeholder="https://example.com/article"
              placeholderTextColor="#8e8b9a"
              returnKeyType="go"
              style={styles.input}
              value={url}
            />
            <ActionButton
              busy={busyAction === "ingest"}
              disabled={busyAction !== ""}
              label="Add to knowledge"
              onPress={() => void ingestUrl()}
            />
          </View>

          <View style={styles.sectionHeader}>
            <View>
              <Text style={styles.eyebrow}>YOUR LIBRARY</Text>
              <Text style={styles.title}>{totalDocuments} saved pages</Text>
            </View>
            <Pressable
              accessibilityRole="button"
              disabled={busyAction !== ""}
              onPress={() => void loadDocuments()}
            >
              <Text style={styles.link}>Refresh list</Text>
            </Pressable>
          </View>

          {documents.length === 0 && busyAction === "documents" ? (
            <ActivityIndicator color="#a78bfa" style={styles.loader} />
          ) : null}
          {documents.length === 0 && busyAction !== "documents" ? (
            <Text style={styles.empty}>
              Your library is empty. Add a public page to build a searchable knowledge base.
            </Text>
          ) : null}
          {documents.map((document) => (
            <Pressable
              accessibilityRole="button"
              key={document.document_id}
              onPress={() => void loadDetails(document.document_id).catch(() => undefined)}
              style={[
                styles.documentCard,
                selectedDocumentId === document.document_id && styles.selectedDocument,
              ]}
            >
              <Text style={styles.documentTitle}>
                {document.title || document.canonical_url}
              </Text>
              <Text numberOfLines={1} style={styles.sourceUrl}>{document.canonical_url}</Text>
              <Text style={styles.documentMeta}>
                {document.revision_count} {document.revision_count === 1 ? "revision" : "revisions"} · Updated {formatDate(document.updated_at)}
              </Text>
            </Pressable>
          ))}
          {documents.length < totalDocuments ? (
            <Pressable
              accessibilityRole="button"
              disabled={busyAction !== ""}
              onPress={() => void loadDocuments(documents.length, true)}
              style={styles.secondaryButton}
            >
              <Text style={styles.secondaryButtonText}>Load more pages</Text>
            </Pressable>
          ) : null}

          {details && selectedDocumentId ? (
            <View style={styles.card}>
              <Text style={styles.eyebrow}>DOCUMENT DETAILS</Text>
              <Text style={styles.title}>
                {details.document.title || details.document.canonical_url}
              </Text>
              <Text style={styles.muted}>
                {details.chunk_count} sections · Revision {details.revision.revision_id.slice(0, 8)} · Updated {formatDate(details.revision.extracted_at)}
              </Text>
              <Pressable
                accessibilityRole="link"
                onPress={() => void openSource(details.document.canonical_url)}
                style={styles.sourceButton}
              >
                <Text style={styles.link}>Open original source</Text>
              </Pressable>
              <ActionButton
                busy={busyAction === "refresh"}
                disabled={busyAction !== ""}
                label="Refresh from source"
                onPress={() => void refreshDocument()}
                secondary
              />
              <Pressable
                accessibilityRole="button"
                onPress={() => {
                  setView("ask");
                  setAnswer(null);
                }}
                style={styles.secondaryButton}
              >
                <Text style={styles.secondaryButtonText}>Ask this document</Text>
              </Pressable>
              <Text style={styles.sectionLabel}>Document sections</Text>
              {details.chunks.slice(0, visibleChunkCount).map((chunk) => (
                <View key={chunk.chunk_id} style={styles.chunkCard}>
                  <Text style={styles.chunkHeading}>
                    {chunk.heading_path.join(" › ") || `Section ${chunk.chunk_index + 1}`}
                  </Text>
                  <Text selectable style={styles.chunkText}>{chunk.preview}</Text>
                </View>
              ))}
              {visibleChunkCount < details.chunks.length ? (
                <Pressable
                  accessibilityRole="button"
                  onPress={() => setVisibleChunkCount((count) => count + 5)}
                  style={styles.secondaryButton}
                >
                  <Text style={styles.secondaryButtonText}>
                    Continue reading ({details.chunks.length - visibleChunkCount} sections left)
                  </Text>
                </Pressable>
              ) : null}
            </View>
          ) : null}
        </>
      ) : (
        <View style={styles.card}>
          <Text style={styles.eyebrow}>GROUNDED ANSWERS</Text>
          <Text style={styles.title}>Ask your knowledge</Text>
          <Text style={styles.muted}>
            Answers use retrieved evidence and show the source citations. If Bintu cannot find support, it will say so.
          </Text>
          <View style={styles.scopeRow}>
            <Pressable
              accessibilityRole="button"
              onPress={() => setSelectedDocumentId(null)}
              style={[styles.scopeButton, !selectedDocumentId && styles.activeScope]}
            >
              <Text style={styles.scopeText}>All pages</Text>
            </Pressable>
            {selectedDocument ? (
              <Pressable
                accessibilityRole="button"
                onPress={() => setSelectedDocumentId(selectedDocument.document_id)}
                style={[styles.scopeButton, selectedDocumentId && styles.activeScope]}
              >
                <Text numberOfLines={1} style={styles.scopeText}>
                  {selectedDocument.title || "Selected page"}
                </Text>
              </Pressable>
            ) : null}
          </View>
          <TextInput
            accessibilityLabel="Question about your knowledge"
            multiline
            onChangeText={setQuestion}
            placeholder="What does my documentation say about…?"
            placeholderTextColor="#8e8b9a"
            style={[styles.input, styles.questionInput]}
            value={question}
          />
          <ActionButton
            busy={busyAction === "ask"}
            disabled={busyAction !== ""}
            label="Ask Bintu"
            onPress={() => void askQuestion()}
          />

          {answer ? (
            <View style={styles.answerCard}>
              {answer.insufficient_evidence ? (
                <>
                <Text style={styles.muted}>
                  I couldn’t find enough evidence in the selected knowledge to answer that. Try a more specific question or add a source page.
                </Text>
                {answer.abstention_reason ? (
                  <Text style={styles.muted}>Reason: {answer.abstention_reason}</Text>
                ) : null}
                </>
              ) : (
                <>
                  <Text style={styles.eyebrow}>ANSWER</Text>
                  <Text selectable style={styles.answerText}>{answer.answer}</Text>
                  <Text style={styles.sectionLabel}>Sources</Text>
                  {answer.citations.map((citation) => (
                    <View key={citation.chunk_id} style={styles.citationCard}>
                      <Text style={styles.chunkHeading}>
                        {citation.heading_path.join(" › ") || "Source section"}
                      </Text>
                      <Text selectable style={styles.quote}>{citation.quote}</Text>
                      {citation.verification_status !== "verified" ? (
                        <Text style={styles.muted}>{VERIFICATION_NOTES[citation.verification_status]}</Text>
                      ) : null}
                      <Pressable
                        accessibilityRole="link"
                        onPress={() => void openSource(citation.final_url || citation.source_url)}
                      >
                        <Text numberOfLines={2} style={styles.link}>
                          {citation.source_url}
                        </Text>
                      </Pressable>
                      <Pressable
                        accessibilityRole="button"
                        onPress={() => {
                          setView("library");
                          void loadDetails(citation.document_id).catch(() => undefined);
                        }}
                      >
                        <Text style={styles.inlineAction}>Read more from this document</Text>
                      </Pressable>
                    </View>
                  ))}
                </>
              )}
            </View>
          ) : null}
        </View>
      )}
      <Text style={styles.footnote}>
        Bintu only fetches public HTTP(S) sources and preserves source attribution.
      </Text>
    </>
  );
}

function ActionButton({
  busy,
  disabled,
  label,
  onPress,
  secondary = false,
}: {
  busy: boolean;
  disabled: boolean;
  label: string;
  onPress: () => void;
  secondary?: boolean;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        secondary ? styles.secondaryButton : styles.primaryButton,
        (pressed || busy) && styles.buttonPressed,
      ]}
    >
      {busy ? (
        <ActivityIndicator color="#ffffff" />
      ) : (
        <Text style={secondary ? styles.secondaryButtonText : styles.primaryButtonText}>
          {label}
        </Text>
      )}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  accountCard: {
    alignItems: "center",
    backgroundColor: "#1b1924",
    borderColor: "#302c3a",
    borderRadius: 16,
    borderWidth: 1,
    flexDirection: "row",
    justifyContent: "space-between",
    marginBottom: 18,
    padding: 16,
  },
  accountText: { flex: 1 },
  eyebrow: { color: "#b49aff", fontSize: 11, fontWeight: "700", letterSpacing: 1.4 },
  email: { color: "#faf9ff", fontSize: 14, marginTop: 5 },
  link: { color: "#c4b5fd", fontSize: 13, padding: 5 },
  tabs: {
    backgroundColor: "#1b1924",
    borderRadius: 13,
    flexDirection: "row",
    marginBottom: 18,
    padding: 4,
  },
  tab: { alignItems: "center", borderRadius: 10, flex: 1, padding: 11 },
  activeTab: { backgroundColor: "#393044" },
  tabText: { color: "#eceaf2", fontSize: 13, fontWeight: "600" },
  card: {
    backgroundColor: "#1b1924",
    borderColor: "#302c3a",
    borderRadius: 20,
    borderWidth: 1,
    marginTop: 6,
    padding: 19,
  },
  title: { color: "#faf9ff", fontSize: 21, fontWeight: "700", marginTop: 9 },
  muted: { color: "#b0acba", fontSize: 14, lineHeight: 21, marginTop: 8 },
  input: {
    backgroundColor: "#111018",
    borderColor: "#393444",
    borderRadius: 12,
    borderWidth: 1,
    color: "#faf9ff",
    fontSize: 15,
    marginTop: 15,
    minHeight: 50,
    paddingHorizontal: 14,
  },
  questionInput: { minHeight: 96, paddingTop: 13, textAlignVertical: "top" },
  primaryButton: {
    alignItems: "center",
    backgroundColor: "#7c3aed",
    borderRadius: 12,
    justifyContent: "center",
    marginTop: 14,
    minHeight: 49,
  },
  primaryButtonText: { color: "#ffffff", fontSize: 14, fontWeight: "700" },
  secondaryButton: {
    alignItems: "center",
    backgroundColor: "#30283e",
    borderRadius: 11,
    justifyContent: "center",
    marginTop: 12,
    minHeight: 43,
    paddingHorizontal: 10,
  },
  secondaryButtonText: { color: "#ddd2ff", fontSize: 13, fontWeight: "600" },
  buttonPressed: { opacity: 0.65 },
  sectionHeader: {
    alignItems: "center",
    flexDirection: "row",
    justifyContent: "space-between",
    marginBottom: 12,
    marginTop: 25,
  },
  documentCard: {
    backgroundColor: "#1b1924",
    borderColor: "#302c3a",
    borderRadius: 14,
    borderWidth: 1,
    marginTop: 9,
    padding: 15,
  },
  selectedDocument: { borderColor: "#8b5cf6" },
  documentTitle: { color: "#faf9ff", fontSize: 15, fontWeight: "600" },
  sourceUrl: { color: "#9c96aa", fontSize: 12, marginTop: 6 },
  documentMeta: { color: "#aaa5b7", fontSize: 12, marginTop: 8 },
  empty: { color: "#b0acba", fontSize: 14, lineHeight: 21, paddingVertical: 18 },
  loader: { padding: 20 },
  sectionLabel: {
    color: "#d8d3e2",
    fontSize: 14,
    fontWeight: "700",
    marginTop: 22,
  },
  sourceButton: { alignSelf: "flex-start", marginTop: 9 },
  chunkCard: {
    backgroundColor: "#111018",
    borderRadius: 11,
    marginTop: 10,
    padding: 13,
  },
  chunkHeading: { color: "#c4b5fd", fontSize: 12, fontWeight: "700" },
  chunkText: { color: "#e5e2ec", fontSize: 13, lineHeight: 20, marginTop: 7 },
  scopeRow: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginTop: 16 },
  scopeButton: {
    backgroundColor: "#111018",
    borderColor: "#393444",
    borderRadius: 18,
    borderWidth: 1,
    maxWidth: "100%",
    paddingHorizontal: 12,
    paddingVertical: 8,
  },
  activeScope: { borderColor: "#a78bfa" },
  scopeText: { color: "#ddd2ff", fontSize: 12 },
  answerCard: {
    backgroundColor: "#111018",
    borderRadius: 13,
    marginTop: 20,
    padding: 15,
  },
  answerText: { color: "#f4f1fa", fontSize: 15, lineHeight: 24, marginTop: 10 },
  citationCard: {
    backgroundColor: "#1b1924",
    borderRadius: 11,
    marginTop: 10,
    padding: 13,
  },
  quote: { color: "#e2dfea", fontSize: 13, lineHeight: 20, marginVertical: 8 },
  inlineAction: { color: "#c4b5fd", fontSize: 12, marginTop: 8 },
  notice: { color: "#d2f3dd", fontSize: 13, lineHeight: 19, marginVertical: 8 },
  error: {
    backgroundColor: "#3a2028",
    borderRadius: 10,
    color: "#ffb8bd",
    fontSize: 13,
    lineHeight: 19,
    marginBottom: 10,
    padding: 12,
  },
  footnote: {
    color: "#8e8b9a",
    fontSize: 12,
    lineHeight: 18,
    marginVertical: 20,
    textAlign: "center",
  },
});
