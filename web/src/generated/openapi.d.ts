export interface paths {
    "/version": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Version Info */
        get: operations["version_info_version_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/scrape/text": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Extract readable text from a public web page
         * @description Fetches a public HTML or XHTML page and returns readable text. The service prefers article or main content, formats headings andtables, and reports whether the configured text limit truncated the result. The service checks the site's robots.txt first. JavaScript rendering is disabled unless the service enables it.
         */
        get: operations["scrape_text_api_v1_scrape_text_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/mobile/scrape/text": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Extract readable text for a signed-in mobile app user
         * @description Requires an Authorization Bearer token from the configured Supabase project. Only users with verified email addresses can use this endpoint.
         */
        post: operations["mobile_scrape_text_api_v1_mobile_scrape_text_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/scrape/chunks": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Extract readable text as approximately token-budgeted chunks
         * @description Fetches a public HTML or XHTML page, extracts readable text, and returns fence-aware chunks sized to the requested token budget. The extraction character ceiling applies before chunking.
         */
        post: operations["scrape_chunks_api_v1_scrape_chunks_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/rag/answers": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Answer a question from retrieved knowledge
         * @description Retrieves authorized knowledge chunks and returns a grounded, extractive answer with chunk-level citations.
         */
        post: operations["answer_question_api_v1_rag_answers_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/mobile/rag/answers": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Answer a question from a signed-in user's knowledge
         * @description Requires an Authorization Bearer token from the configured Supabase project. Returns public knowledge and knowledge owned by the authenticated user, with chunk-level citations.
         */
        post: operations["mobile_answer_question_api_v1_mobile_rag_answers_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/mobile/rag/ingest": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Ingest a public web page into the signed-in user's knowledge core
         * @description Fetches a public page, extracts readable content, creates semantic chunks, and persists an immutable revision for the authenticated user.
         */
        post: operations["mobile_ingest_knowledge_api_v1_mobile_rag_ingest_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/rag/docs/answers": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Answer a question from Bintu documentation
         * @description Retrieves authorized Bintu documentation chunks and returns a grounded, extractive answer with chunk-level citations.
         */
        post: operations["answer_documentation_question_api_v1_rag_docs_answers_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/rag/docs/ingest": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Ingest a public documentation page into the docs collection
         * @description Fetches a public documentation page, extracts readable content, creates semantic chunks, and persists an immutable revision in the docs knowledge collection.
         */
        post: operations["ingest_documentation_api_v1_rag_docs_ingest_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/mobile/rag/documents": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List the signed-in user's knowledge documents
         * @description Returns a paginated list of knowledge documents owned by the authenticated Supabase user.
         */
        get: operations["list_mobile_rag_documents_api_v1_mobile_rag_documents_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/mobile/rag/documents/{document_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get a signed-in user's knowledge document
         * @description Returns metadata and bounded chunk previews for a knowledge document owned by the authenticated Supabase user.
         */
        get: operations["get_mobile_rag_document_api_v1_mobile_rag_documents__document_id__get"];
        put?: never;
        post?: never;
        /**
         * Delete a signed-in user's knowledge document
         * @description Deletes a knowledge document owned by the authenticated Supabase user, including its revisions and chunks.
         */
        delete: operations["delete_mobile_rag_document_api_v1_mobile_rag_documents__document_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/mobile/rag/documents/{document_id}/refresh": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Refresh a signed-in user's knowledge document
         * @description Re-fetches the document's canonical URL, extracts current content, creates a new immutable revision, and replaces the active chunk set.
         */
        post: operations["refresh_mobile_rag_document_api_v1_mobile_rag_documents__document_id__refresh_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/rag/documents/upload": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Upload a document into the knowledge core
         * @description Accepts a PDF, DOCX, XLSX, Markdown, text or CSV file, extracts its text, creates semantic chunks, and persists an immutable revision. Scanned PDFs without a text layer are rejected until OCR is supported. Re-uploading the same file name in the same scope adds a new revision.
         */
        post: operations["upload_document_api_v1_rag_documents_upload_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/signin": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Sign In */
        post: operations["sign_in_api_v1_auth_signin_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/signup": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Sign Up */
        post: operations["sign_up_api_v1_auth_signup_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/signout": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Sign Out */
        post: operations["sign_out_api_v1_auth_signout_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/session": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Session */
        get: operations["get_session_api_v1_auth_session_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/reader/read": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Read Document */
        post: operations["read_document_api_v1_reader_read_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/reader/continue": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Continue Document */
        post: operations["continue_document_api_v1_reader_continue_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Control Health
         * @description Return safe aggregate health without exposing validation internals.
         */
        get: operations["control_health_control_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/mcp/tools": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Tools */
        get: operations["list_tools_mcp_tools_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/mcp/tools/call": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Call Tool */
        post: operations["call_tool_mcp_tools_call_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** AuthCredentials */
        AuthCredentials: {
            /**
             * Email
             * Format: email
             */
            email: string;
            /** Password */
            password: string;
        };
        /** Body_upload_document_api_v1_rag_documents_upload_post */
        Body_upload_document_api_v1_rag_documents_upload_post: {
            /** File */
            file: string;
            /** Organization Id */
            organization_id?: string | null;
            /** Collection Id */
            collection_id?: string | null;
            /** Title */
            title?: string | null;
            /**
             * Max Tokens
             * @default 1000
             */
            max_tokens: number;
            /**
             * Overlap Tokens
             * @default 0
             */
            overlap_tokens: number;
        };
        /** CacheInfo */
        CacheInfo: {
            /**
             * Hit
             * @description Whether the response was served from cache.
             */
            hit: boolean;
            /**
             * Layer
             * @description Cache layer: 'none', 'memory' or 'persistent'.
             */
            layer: string;
            /**
             * Age Seconds
             * @description Age of the cached entry in seconds, when known.
             */
            age_seconds?: number | null;
            /**
             * Ttl Seconds
             * @description Configured TTL in seconds that governed this freshness decision. Present for memory-cache hits; None for fresh and persistent results.
             */
            ttl_seconds?: number | null;
            /**
             * Fresh
             * @description Whether the result is fresh under Bintu's declared cache policy. A fresh extraction is always fresh; a cache hit is fresh when its known age is within the cache TTL.
             * @default true
             */
            fresh: boolean;
            /**
             * Stale Reason
             * @description Why a cached entry was considered stale: 'ttl_expired', 'extractor_version_changed', 'missing_timestamp', or 'invalid_timestamp'. None when fresh or when no cache was used.
             */
            stale_reason?: string | null;
            /**
             * Revalidated
             * @description True when a stale cache entry was refreshed during this request.
             * @default false
             */
            revalidated: boolean;
        };
        /** ContentQuality */
        ContentQuality: {
            /**
             * Score
             * @description Overall extraction quality signal from 0.0 to 1.0.
             */
            score: number;
            /**
             * Boilerplate Ratio
             * @description Estimated share of extracted text identified as boilerplate.
             */
            boilerplate_ratio: number;
            /**
             * Main Content Coverage
             * @description Estimated share of meaningful pre-cleaning content retained.
             */
            main_content_coverage: number;
            /**
             * Section Completeness
             * @description Share of detected sections with a heading and nonempty content.
             */
            section_completeness: number;
        };
        /** ContinueRequest */
        ContinueRequest: {
            /** Cursor */
            cursor: string;
            /**
             * Max Tokens
             * @default 1000
             */
            max_tokens: number;
        };
        /** ErrorDetail */
        ErrorDetail: {
            /** Code */
            code: string;
            /** Message */
            message: string;
            /** Hint */
            hint?: string | null;
        };
        /** ErrorResponse */
        ErrorResponse: {
            detail: components["schemas"]["ErrorDetail"];
        };
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /** MobileRagAnswerRequest */
        MobileRagAnswerRequest: {
            /** Query */
            query: string;
            /**
             * Limit
             * @default 5
             */
            limit: number;
            /** Organization Id */
            organization_id?: string | null;
            /** Collection Id */
            collection_id?: string | null;
            /** Document Id */
            document_id?: string | null;
        };
        /**
         * MobileRagChunkPreview
         * @description A bounded preview of a retrievable knowledge chunk.
         */
        MobileRagChunkPreview: {
            /** Chunk Id */
            chunk_id: string;
            /** Chunk Index */
            chunk_index: number;
            /** Heading Path */
            heading_path?: string[];
            /** Preview */
            preview: string;
        };
        /**
         * MobileRagDocument
         * @description A document owned by the authenticated mobile user.
         */
        MobileRagDocument: {
            /** Document Id */
            document_id: string;
            /** Canonical Url */
            canonical_url: string;
            /** Title */
            title?: string | null;
            /** Source Type */
            source_type: string;
            /** Created At */
            created_at: string;
            /** Updated At */
            updated_at: string;
            /** Revision Count */
            revision_count: number;
        };
        /**
         * MobileRagDocumentDeleteResponse
         * @description Result of deleting a user-owned knowledge document.
         */
        MobileRagDocumentDeleteResponse: {
            /** Document Id */
            document_id: string;
            /** Deleted */
            deleted: boolean;
        };
        /**
         * MobileRagDocumentDetailResponse
         * @description Detailed metadata and chunk previews for a user-owned document.
         */
        MobileRagDocumentDetailResponse: {
            document: components["schemas"]["MobileRagDocumentMetadata"];
            revision: components["schemas"]["MobileRagRevisionMetadata"];
            /** Chunk Count */
            chunk_count: number;
            /** Chunks */
            chunks: components["schemas"]["MobileRagChunkPreview"][];
        };
        /**
         * MobileRagDocumentMetadata
         * @description Metadata for a user-owned knowledge document.
         */
        MobileRagDocumentMetadata: {
            /** Document Id */
            document_id: string;
            /** Canonical Url */
            canonical_url: string;
            /** Title */
            title?: string | null;
            /** Source Type */
            source_type: string;
            /** Created At */
            created_at: string;
            /** Updated At */
            updated_at: string;
        };
        /**
         * MobileRagDocumentRefreshRequest
         * @description Request to refresh a user-owned knowledge document.
         */
        MobileRagDocumentRefreshRequest: {
            /**
             * Max Tokens
             * @default 1000
             */
            max_tokens: number;
            /**
             * Overlap Tokens
             * @default 0
             */
            overlap_tokens: number;
            /** Organization Id */
            organization_id?: string | null;
            /** Collection Id */
            collection_id?: string | null;
        };
        /**
         * MobileRagDocumentsResponse
         * @description A paginated list of documents owned by the authenticated user.
         */
        MobileRagDocumentsResponse: {
            /** Documents */
            documents: components["schemas"]["MobileRagDocument"][];
            /** Total */
            total: number;
            /** Limit */
            limit: number;
            /** Offset */
            offset: number;
        };
        /** MobileRagIngestRequest */
        MobileRagIngestRequest: {
            /** Url */
            url: string;
            /**
             * Max Tokens
             * @default 1000
             */
            max_tokens: number;
            /**
             * Overlap Tokens
             * @default 0
             */
            overlap_tokens: number;
            /** Organization Id */
            organization_id?: string | null;
            /** Collection Id */
            collection_id?: string | null;
        };
        /** MobileRagIngestResponse */
        MobileRagIngestResponse: {
            /** Document Id */
            document_id: string;
            /** Revision Id */
            revision_id: string;
            /** Chunk Count */
            chunk_count: number;
            /** Chunks */
            chunks: components["schemas"]["MobileRagIngestedChunk"][];
        };
        /** MobileRagIngestedChunk */
        MobileRagIngestedChunk: {
            /** Chunk Id */
            chunk_id: string;
            /** Chunk Index */
            chunk_index: number;
            /** Chunk Sha256 */
            chunk_sha256: string;
        };
        /**
         * MobileRagRevisionMetadata
         * @description Metadata for the latest revision of a knowledge document.
         */
        MobileRagRevisionMetadata: {
            /** Revision Id */
            revision_id: string;
            /** Source Url */
            source_url: string;
            /** Final Url */
            final_url?: string | null;
            /** Extracted At */
            extracted_at: string;
            /** Status */
            status: string;
        };
        /** MobileScrapeTextRequest */
        MobileScrapeTextRequest: {
            /** Url */
            url: string;
            /**
             * Include Nav
             * @default false
             */
            include_nav: boolean;
            /**
             * Include Header
             * @default false
             */
            include_header: boolean;
            /**
             * Include Footer
             * @default false
             */
            include_footer: boolean;
            /**
             * Main Content Only
             * @default false
             */
            main_content_only: boolean;
            /**
             * Exclude Terminal Sections
             * @default false
             */
            exclude_terminal_sections: boolean;
            /**
             * Summary Mode
             * @default none
             * @enum {string}
             */
            summary_mode: "none" | "leading" | "key_sentences";
            /**
             * Summary Sentence Count
             * @default 3
             */
            summary_sentence_count: number;
            /**
             * Render Js
             * @default false
             */
            render_js: boolean;
            /** Max Tokens */
            max_tokens?: number | null;
            /** Chunk Token Budget */
            chunk_token_budget?: number | null;
            /**
             * Chunk Strategy
             * @default sequential
             * @enum {string}
             */
            chunk_strategy: "sequential" | "semantic";
            /**
             * Overlap Tokens
             * @default 0
             */
            overlap_tokens: number;
        };
        /** Provenance */
        Provenance: {
            /**
             * Request Id
             * @description Identifier of the request.
             */
            request_id: string;
            /**
             * Fetched At
             * @description UTC ISO 8601 timestamp at which Bintu obtained the content for this request. For a cache hit, this is the cache-service response time, not the upstream origin fetch time.
             */
            fetched_at: string;
            /**
             * Extracted At
             * @description UTC ISO 8601 timestamp when Bintu originally extracted the content. Present when known, including for cache hits.
             */
            extracted_at?: string | null;
            /**
             * Requested Url
             * @description The requested URL with sensitive-looking query parameters removed.
             */
            requested_url: string;
            /**
             * Final Url
             * @description URL after redirects. Absent for cache hits.
             */
            final_url?: string | null;
            /**
             * Canonical Url
             * @description Canonical URL, if the page declares one.
             */
            canonical_url?: string | null;
            /**
             * Upstream Status
             * @description Upstream HTTP status. Absent for cache hits.
             */
            upstream_status?: number | null;
            /**
             * Redirect Count
             * @description Redirects followed. Absent for cache hits.
             */
            redirect_count?: number | null;
            /**
             * Content Type
             * @description Content type of the fetched response.
             */
            content_type?: string | null;
            /**
             * Language
             * @description Best-known content language, when the source provides it.
             */
            language?: string | null;
            /**
             * Bytes Fetched
             * @description Bytes fetched from the upstream source.
             */
            bytes_fetched?: number | null;
            /**
             * Content Sha256
             * @description SHA-256 hash of the returned text.
             */
            content_sha256?: string | null;
            /** @description Cache metadata. */
            cache?: components["schemas"]["CacheInfo"] | null;
            /**
             * Extractor Version
             * @description Extractor version.
             */
            extractor_version?: string | null;
        };
        /** RagAnswerCitation */
        RagAnswerCitation: {
            /** Chunk Id */
            chunk_id: string;
            /** Revision Id */
            revision_id: string;
            /** Document Id */
            document_id: string;
            /** Source Url */
            source_url: string;
            /** Final Url */
            final_url?: string | null;
            /** Heading Path */
            heading_path?: string[];
            /**
             * Char Start
             * @description Zero-based start offset of the cited evidence in the link-policy-filtered source text.
             */
            char_start?: number | null;
            /**
             * Char End
             * @description Exclusive end offset of the cited evidence in the link-policy-filtered source text.
             */
            char_end?: number | null;
            /**
             * Verification Status
             * @description Whether the citation quote was verified. `verified` means the quote was verified according to its citation origin; `source_unavailable` means source-level verification could not be performed because revision source text was unavailable; `unverified` means the citation failed verification due to a quote mismatch or invalid offsets.
             * @enum {string}
             */
            verification_status: "verified" | "source_unavailable" | "unverified";
            /**
             * Quote
             * @description Exact source-text span for exact_source_span citations; retrieved chunk text for chunk_evidence citations; bounded chunk prefix for bounded_excerpt citations.
             * @default
             */
            quote: string;
            /**
             * Citation Origin
             * @description Describes whether the citation is a validated exact source span, retrieved chunk evidence, or a bounded excerpt.
             * @default chunk_evidence
             * @enum {string}
             */
            citation_origin: "exact_source_span" | "chunk_evidence" | "bounded_excerpt";
        };
        /** RagAnswerRequest */
        RagAnswerRequest: {
            /** Query */
            query: string;
            /**
             * Limit
             * @default 5
             */
            limit: number;
            /** Organization Id */
            organization_id?: string | null;
            /** Collection Id */
            collection_id?: string | null;
            /** Document Id */
            document_id?: string | null;
        };
        /** RagAnswerResponse */
        RagAnswerResponse: {
            /** Answer */
            answer: string;
            /** Insufficient Evidence */
            insufficient_evidence: boolean;
            /** Abstention Reason */
            abstention_reason?: string | null;
            /** Citations */
            citations: components["schemas"]["RagAnswerCitation"][];
            /**
             * Verification Summary
             * @description Overall citation verification state: none when there are no citations, verified when all are, partial when some are, source_unavailable when none verified and all sources are unavailable, otherwise unverified.
             * @enum {string}
             */
            readonly verification_summary: "none" | "verified" | "partial" | "source_unavailable" | "unverified";
            /**
             * Confidence
             * @description high when every citation is verified and at least one is an exact source span; medium when citations exist; low when the answer abstained or has no citations.
             * @enum {string}
             */
            readonly confidence: "high" | "medium" | "low";
        };
        /**
         * RagDocsAnswerRequest
         * @description Request for answers restricted to Bintu documentation.
         */
        RagDocsAnswerRequest: {
            /** Query */
            query: string;
            /**
             * Limit
             * @default 5
             */
            limit: number;
        };
        /**
         * RagDocsIngestRequest
         * @description Request to ingest a public documentation page into the docs collection.
         */
        RagDocsIngestRequest: {
            /** Url */
            url: string;
            /**
             * Max Tokens
             * @default 1000
             */
            max_tokens: number;
            /**
             * Overlap Tokens
             * @default 0
             */
            overlap_tokens: number;
        };
        /**
         * RagUploadResponse
         * @description Result of ingesting an uploaded document.
         */
        RagUploadResponse: {
            /** Document Id */
            document_id: string;
            /** Revision Id */
            revision_id: string;
            /** Chunk Count */
            chunk_count: number;
            /** Chunks */
            chunks: components["schemas"]["MobileRagIngestedChunk"][];
            /** Filename */
            filename: string;
            /** Format */
            format: string;
            /** Byte Count */
            byte_count: number;
            /** Sha256 */
            sha256: string;
            /** Page Count */
            page_count?: number | null;
            /** Sheet Count */
            sheet_count?: number | null;
            /**
             * Truncated
             * @default false
             */
            truncated: boolean;
        };
        /** ReadRequest */
        ReadRequest: {
            /** Url */
            url: string;
            /**
             * Max Tokens
             * @default 1000
             */
            max_tokens: number;
            /**
             * Include Nav
             * @default false
             */
            include_nav: boolean;
            /**
             * Include Header
             * @default false
             */
            include_header: boolean;
            /**
             * Include Footer
             * @default false
             */
            include_footer: boolean;
        };
        /**
         * ReaderProvenance
         * @description Upstream provenance retained with a Reader snapshot.
         */
        ReaderProvenance: {
            /** Requested Url */
            requested_url: string;
            /** Final Url */
            final_url?: string | null;
            /** Content Type */
            content_type?: string | null;
            /** Status */
            status?: number | null;
            /** Redirect Count */
            redirect_count?: number | null;
            /** Bytes Fetched */
            bytes_fetched?: number | null;
            /** Content Sha256 */
            content_sha256?: string | null;
            /** Fetched At */
            fetched_at?: string | null;
        };
        /** ReaderResponse */
        ReaderResponse: {
            /** Text */
            text: string;
            /** Start Offset */
            start_offset: number;
            /** End Offset */
            end_offset: number;
            /** Has More */
            has_more: boolean;
            /** Next Cursor */
            next_cursor: string | null;
            /** Approx Tokens */
            approx_tokens: number;
            /** Token Method */
            token_method: string;
            /** Boundary Split */
            boundary_split: boolean;
            /**
             * Budget Scope
             * @default page_text_only
             */
            budget_scope: string;
            provenance?: components["schemas"]["ReaderProvenance"] | null;
        };
        /** RestChunk */
        RestChunk: {
            /** Index */
            index: number;
            /** Text */
            text: string;
            /** Approx Tokens */
            approx_tokens: number;
            /** Tokens */
            tokens: number;
            /**
             * Chunk Strategy
             * @default sequential
             * @enum {string}
             */
            chunk_strategy: "sequential" | "semantic";
            /** Chunk Id */
            chunk_id?: string | null;
            /** Heading Path */
            heading_path?: string[] | null;
            /** Char Start */
            char_start?: number | null;
            /** Char End */
            char_end?: number | null;
            /** Reassembled */
            reassembled?: boolean | null;
            /** Section Index */
            section_index?: number | null;
            /** Contains Code */
            contains_code?: boolean | null;
            /** Contains Table */
            contains_table?: boolean | null;
            /** Contains Links */
            contains_links?: boolean | null;
            /** Link Count */
            link_count?: number | null;
            /** Source Url */
            source_url?: string | null;
            /** Final Url */
            final_url?: string | null;
            /** Content Sha256 */
            content_sha256?: string | null;
            /** Extracted At */
            extracted_at?: string | null;
            /** Page Title */
            page_title?: string | null;
            /** Content Fingerprint */
            content_fingerprint?: string | null;
            /** Chunk Sha256 */
            chunk_sha256?: string | null;
            /** Page Context */
            page_context?: string | null;
        };
        /** ScrapeChunksResponse */
        ScrapeChunksResponse: {
            /** Url */
            url: string;
            /**
             * Mode
             * @constant
             */
            mode: "chunk";
            /** Max Tokens */
            max_tokens: number;
            /** Tokens */
            tokens: number;
            /** Approx Tokens */
            approx_tokens: number;
            /** Html Tokens */
            html_tokens: number;
            /** Token Method */
            token_method: string;
            /** Limiting Factor */
            limiting_factor: string;
            /** Chunk Count */
            chunk_count: number;
            /** Cache Hit */
            cache_hit: boolean;
            /**
             * Cache Layer
             * @enum {string}
             */
            cache_layer: "none" | "memory" | "persistent";
            /**
             * Revalidated
             * @default false
             */
            revalidated: boolean;
            /** Source Url */
            source_url: string;
            /** Extracted At */
            extracted_at: string;
            /** Tokens Saved Estimate */
            tokens_saved_estimate: number;
            /** Truncated */
            truncated: boolean;
            /** Split */
            split: boolean;
            /** Chunks */
            chunks: components["schemas"]["RestChunk"][];
        };
        /** ScrapeTextResponse */
        ScrapeTextResponse: {
            /** Url */
            url: string;
            /**
             * Text
             * @description Readable extracted text, limited by the service's configured character cap.
             */
            text: string;
            /**
             * Truncated
             * @description True when extracted content exceeded the character cap and text was shortened.
             */
            truncated: boolean;
            /**
             * Limiting Factor
             * @description Which limit bound the returned text: character cap or token budget.
             */
            limiting_factor?: string | null;
            /**
             * Deduplicated Count
             * @description Number of duplicate blocks removed during extraction quality normalization.
             * @default 0
             */
            deduplicated_count: number;
            /**
             * Low Yield
             * @description True when a large source page produced very little readable text, often because it requires JavaScript or authentication.
             * @default false
             */
            low_yield: boolean;
            /**
             * Yield Hint
             * @description Optional operator-facing explanation when low_yield is true.
             */
            yield_hint?: string | null;
            /**
             * Selected Sections
             * @description Selected sections returned only when a scrape request supplies section selectors. Each item includes heading, level, index, and text.
             */
            selected_sections?: {
                [key: string]: unknown;
            }[] | null;
            /**
             * Requested Sections
             * @description Section selectors requested by the caller.
             */
            requested_sections?: string[] | null;
            /**
             * Unmatched Sections
             * @description Requested section selectors that did not match a heading or label.
             */
            unmatched_sections?: string[] | null;
            /**
             * Available Sections
             * @description Headings and labels available in the extracted document.
             */
            available_sections?: string[] | null;
            /**
             * Filtered
             * @description True when a sections filter was applied before mode processing.
             * @default false
             */
            filtered: boolean;
            /**
             * Section Match Status
             * @description Outcome of section selection: not_filtered, matched, partial_match, or no_match.
             * @default not_filtered
             */
            section_match_status: string;
            /**
             * Warnings
             * @description Non-fatal section-selection warnings.
             */
            warnings?: string[] | null;
            /**
             * Cache Layer
             * @description Which cache served the response: 'none' (fresh fetch), 'memory' or 'persistent'.
             * @default none
             * @enum {string}
             */
            cache_layer: "none" | "memory" | "persistent";
            /**
             * Cache Hit
             * @description True when the response came from the memory or persistent cache.
             * @default false
             */
            cache_hit: boolean;
            /**
             * Approx Tokens
             * @description Approximate token count of the returned text: ceil(characters / 4).
             * @default 0
             */
            approx_tokens: number;
            /**
             * Token Method
             * @description Method used to compute approx_tokens.
             * @default ceil(characters/4)
             */
            token_method: string;
            /**
             * Tokens
             * @description DEPRECATED: same value as approx_tokens, kept for backward compatibility.
             * @default 0
             */
            tokens: number;
            /**
             * Tokens Saved Estimate
             * @description Estimated tokens saved by extraction: approximate tokens of the fetched HTML minus approximate tokens of the returned text.
             * @default 0
             */
            tokens_saved_estimate: number;
            /**
             * Truncated Split
             * @description Reserved: true when content spans multiple chunks (not truncation).
             * @default false
             */
            truncated_split: boolean;
            /**
             * Content Cleaning
             * @description Reports whether stronger main-content extraction was applied.
             */
            content_cleaning?: {
                [key: string]: unknown;
            } | null;
            /** @description Quality signals describing extraction usefulness and boilerplate contamination. */
            content_quality?: components["schemas"]["ContentQuality"] | null;
            /** @description Request provenance. May be absent while this feature is rolled out. */
            provenance?: components["schemas"]["Provenance"] | null;
            /**
             * Usage
             * @description Usage billing details: billable_units, unit, cache_credit_applied.
             */
            usage?: {
                [key: string]: unknown;
            } | null;
        };
        /** ToolCallRequest */
        ToolCallRequest: {
            /** Name */
            name: string;
            /** Arguments */
            arguments: {
                [key: string]: unknown;
            };
        };
        /** ValidationError */
        ValidationError: {
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
            /** Input */
            input?: unknown;
            /** Context */
            ctx?: Record<string, never>;
        };
        /** VersionResponse */
        VersionResponse: {
            /** Service */
            service: string;
            /** Version */
            version: string;
            /** Max Html Bytes */
            max_html_bytes: number;
            /** Max Redirects */
            max_redirects: number;
            /** Max Text Characters */
            max_text_characters: number;
            /** Rate Limit Requests */
            rate_limit_requests: number;
            /** Rate Limit Window Seconds */
            rate_limit_window_seconds: number;
            /** Cache Ttl Seconds */
            cache_ttl_seconds: number;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    version_info_version_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["VersionResponse"];
                };
            };
        };
    };
    scrape_text_api_v1_scrape_text_get: {
        parameters: {
            query: {
                url: string;
                include_nav?: boolean;
                include_header?: boolean;
                include_footer?: boolean;
                render_js?: boolean;
                links?: "inline" | "footnotes" | "false";
                footnote_url_policy?: "full" | "truncated";
                max_footnote_url_length?: number;
                skip_cache?: boolean;
                persist?: boolean;
                max_tokens?: number;
                sections?: string[] | null;
                main_content_only?: boolean;
                exclude_terminal_sections?: boolean;
                summary_mode?: "none" | "leading" | "key_sentences";
                summary_sentence_count?: number;
                quality_policy_mode?: "observe" | "warn" | "enforce";
                quality_minimum_score?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScrapeTextResponse"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Request Entity Too Large */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unsupported Media Type */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Bad Gateway */
            502: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Gateway Timeout */
            504: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    mobile_scrape_text_api_v1_mobile_scrape_text_post: {
        parameters: {
            query?: {
                links?: "inline" | "footnotes" | "false";
                skip_cache?: boolean;
                persist?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MobileScrapeTextRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScrapeTextResponse"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Request Entity Too Large */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unsupported Media Type */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Bad Gateway */
            502: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Gateway Timeout */
            504: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    scrape_chunks_api_v1_scrape_chunks_post: {
        parameters: {
            query?: {
                max_tokens?: number | null;
                links?: "inline" | "footnotes" | "false";
                skip_cache?: boolean;
                persist?: boolean;
                chunk_strategy?: ("sequential" | "semantic") | null;
                overlap_tokens?: number | null;
                return_metadata?: boolean;
                include_heading_path?: boolean;
                include_page_context?: boolean;
                compact_chunks?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MobileScrapeTextRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScrapeChunksResponse"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Request Entity Too Large */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unsupported Media Type */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Bad Gateway */
            502: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Gateway Timeout */
            504: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    answer_question_api_v1_rag_answers_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RagAnswerRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RagAnswerResponse"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    mobile_answer_question_api_v1_mobile_rag_answers_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MobileRagAnswerRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RagAnswerResponse"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    mobile_ingest_knowledge_api_v1_mobile_rag_ingest_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MobileRagIngestRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MobileRagIngestResponse"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Bad Gateway */
            502: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Gateway Timeout */
            504: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    answer_documentation_question_api_v1_rag_docs_answers_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RagDocsAnswerRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RagAnswerResponse"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    ingest_documentation_api_v1_rag_docs_ingest_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RagDocsIngestRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MobileRagIngestResponse"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Bad Gateway */
            502: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Gateway Timeout */
            504: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    list_mobile_rag_documents_api_v1_mobile_rag_documents_get: {
        parameters: {
            query?: {
                limit?: number;
                offset?: number;
                organization_id?: string | null;
                collection_id?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MobileRagDocumentsResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    get_mobile_rag_document_api_v1_mobile_rag_documents__document_id__get: {
        parameters: {
            query?: {
                organization_id?: string | null;
                collection_id?: string | null;
            };
            header?: never;
            path: {
                document_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MobileRagDocumentDetailResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    delete_mobile_rag_document_api_v1_mobile_rag_documents__document_id__delete: {
        parameters: {
            query?: {
                organization_id?: string | null;
                collection_id?: string | null;
            };
            header?: never;
            path: {
                document_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MobileRagDocumentDeleteResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    refresh_mobile_rag_document_api_v1_mobile_rag_documents__document_id__refresh_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MobileRagDocumentRefreshRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MobileRagIngestResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Bad Gateway */
            502: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Gateway Timeout */
            504: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    upload_document_api_v1_rag_documents_upload_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_upload_document_api_v1_rag_documents_upload_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RagUploadResponse"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Request Entity Too Large */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unsupported Media Type */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Gateway Timeout */
            504: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    sign_in_api_v1_auth_signin_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AuthCredentials"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    sign_up_api_v1_auth_signup_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AuthCredentials"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    sign_out_api_v1_auth_signout_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_session_api_v1_auth_session_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    read_document_api_v1_reader_read_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReadRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReaderResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    continue_document_api_v1_reader_continue_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ContinueRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReaderResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    control_health_control_health_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    list_tools_mcp_tools_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    call_tool_mcp_tools_call_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ToolCallRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
}
