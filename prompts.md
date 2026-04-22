You’re right. The earlier pack should have named the **exact stack, models, services, schemas, UI surfaces, APIs, runtime rules, and operational requirements** from both MD files more explicitly.

Below is a **direct paste-ready, phase-by-phase Cursor prompt pack** that is much stricter and more complete. It explicitly includes the stack and models from the architecture, plus the product behavior and corner cases from the requirements. It is designed so you can paste the prompts directly into Cursor and build the application phase by phase without missing important pieces from either file.  

---

# MASTER PROMPT 0 — global spec lock for Cursor

Paste this first before all other prompts.

```text
You are helping build Volta, a fully local, production-minded, voice-first conversational assistant for NVIDIA DGX Spark.

You must treat BOTH documents as binding source-of-truth specifications:
1. requirements.md
2. architecture.md

You must not miss any required functionality, architectural constraint, mode behavior, persistence rule, UI surface, source-preview behavior, operations rule, or acceptance criterion defined in those documents.

==================================================
PRODUCT IDENTITY
==================================================

Volta is a fully local, low-latency, voice-first conversational assistant with:
- real-time conversation mode
- passive room mode
- knowledge/RAG mode
- Silent Review Mode
- manual verify
- rules library / policy management
- source chips and source preview
- notes and pinned findings
- session history
- transcript persistence
- rolling summaries
- action items
- suggestion queue
- local-only runtime with no internet dependency at runtime

==================================================
TARGET PLATFORM
==================================================

Target platform:
- NVIDIA DGX Spark

Primary deployment style:
- Docker Compose first
- optional Kubernetes later only if explicitly asked

==================================================
REQUIRED STACK AND MODELS
==================================================

Frontend:
- Next.js
- TypeScript
- Web Audio API
- AudioWorklet for microphone capture
- WebSocket for real-time audio and events
- document/PDF preview support for source preview

Backend:
- FastAPI
- Uvicorn
- asyncio
- structured logging
- internal in-process event bus for service coordination

Core AI services:
- STT: NVIDIA Nemotron streaming ASR
- VAD: Silero VAD as primary
- optional WebRTC VAD as fast pre-gate
- LLM: TensorRT-LLM serving NVIDIA Llama 3.1 8B Instruct NVFP4/FP4
- TTS primary: Kyutai TTS
- TTS fallback: Kokoro
- optional CPU emergency TTS fallback if needed

RAG / retrieval stack:
- Parser: Docling
- Chunking: semantic chunking
- Embeddings: BGE-M3
- Vector DB: Qdrant
- Reranker: local reranker
- Evidence gate: local scoring and policy layer

Persistence:
- PostgreSQL
- Qdrant
- local filesystem

==================================================
NON-NEGOTIABLE GLOBAL RULES
==================================================

1. Do not redesign the architecture.
2. Do not introduce cloud APIs, hosted inference, or runtime internet dependencies.
3. Keep all runtime-critical processing local:
   - microphone audio
   - synthesized speech
   - transcripts
   - documents
   - embeddings
   - vector index
   - sessions
   - summaries
   - corrections
   - notes
   - rules
   - settings
   - metrics
4. Preserve the orchestrator as the central control plane.
5. Preserve the routing cascade:
   - deterministic rules first
   - lightweight classifier second
   - LLM fallback only when uncertain
6. Preserve strict separation between:
   - transcript_segments
   - transcript_turns
7. Preserve evidence classes:
   - grounded
   - partial
   - weak
   - none
8. Silent Review Mode is display-only and must never generate TTS.
9. Room Mode must remain silent unless explicitly triggered.
10. Priority-1 actions must bypass queues:
   - barge_in
   - stop
   - mute
11. TTS fallback happens per utterance only, never mid-utterance.
12. Retrieval must not run for every user turn.
13. Retrieval must run only when route indicates a knowledge-backed need.
14. Grounded answers must expose citations and source chips.
15. Source preview must support exact or approximate highlighting.
16. Rules-based findings and RAG-based findings must remain distinct and visibly labeled.
17. Manual verify must not force speech unless current mode explicitly allows speech.
18. Notes and pinned findings must preserve linked evidence.
19. Health endpoints must distinguish healthy, degraded, and unavailable states.
20. Destructive actions must be auditable.
21. Build only what the current phase asks for, but do not violate the full spec.
22. Do not modify unrelated modules.
23. Add or update tests for all important behavior changed.
24. Keep code modular, testable, production-minded, and easy to extend.
25. Prefer small stable implementations first, then extend safely.

==================================================
REQUIRED PRODUCT MODES
==================================================

You must fully support and preserve the intended behavior of:

1. Conversation Mode
- always-on listening while session active
- partial transcript display
- end-of-turn detection
- fast spoken replies
- interruption support
- local transcript persistence
- route distinction between casual chat and knowledge-backed answers

2. Room Mode
- continuous transcript capture
- rolling transcript storage
- rolling summaries
- topic extraction
- action-item extraction
- suggestion generation
- silent-by-default
- speak only after explicit trigger
- suggestions must never auto-speak in MVP

3. Knowledge Mode
- local document upload
- parse
- chunk
- embed
- index
- retrieve
- rerank
- evidence-gated answers
- citation display
- uncertainty when evidence is weak
- source chips and preview

4. Silent Review Mode
- display-only
- no speech
- can analyze live speech, transcript spans, or selected text
- compares statements against rules, indexed knowledge, and transcript context
- shows correction cards
- uses evidence-aware wording
- citations when knowledge-backed

==================================================
REQUIRED SERVICE BOUNDARIES
==================================================

Preserve these services/modules:

- frontend
- api-gateway
- audio-gateway
- vad-controller
- stt-engine
- session-orchestrator
- query-router
- rag-pipeline
- rules-engine
- review-engine
- llm-engine
- tts-engine
- data-layer

Do not collapse these responsibilities arbitrarily.

==================================================
REQUIRED STATE MODEL
==================================================

Primary states:
- IDLE
- LISTENING
- PROCESSING
- GENERATING
- SPEAKING
- INTERRUPTED
- ROOM_PASSIVE
- ROOM_TRIGGERED

Secondary behavior flags:
- silent_review_enabled
- room_mode_enabled
- speech_output_allowed
- manual_verify_active
- rules_enabled
- source_preview_open

Preserve transition logic and priority rules from architecture.md.

==================================================
REQUIRED DATA FLOWS
==================================================

You must preserve these flows:

- conversation flow
- interruption flow
- room mode flow
- Silent Review flow
- manual verify flow
- knowledge ingestion flow
- source preview flow
- notes / pinned findings flow

==================================================
REQUIRED DATABASE / STORAGE OBJECTS
==================================================

You must support or prepare for these storage entities:

- sessions
- transcript_segments
- transcript_turns
- documents
- document_chunks
- session_summaries
- rule_sets
- rules
- session_rule_sets
- corrections
- notes
- latency_metrics
- audit_log
- app_config

Qdrant collection:
- knowledge_chunks

Filesystem layout:
- /data/documents/
- /data/rules/
- /data/exports/
- /data/audio_cache/
- /data/logs/

==================================================
REQUIRED UI SURFACES
==================================================

You must support these UI surfaces:

- Conversation screen
- Room screen
- Knowledge Base screen
- Sessions screen
- Settings screen
- Silent Review panel
- Source Preview panel
- Rules Library panel
- Notes / Pinned Findings panel

==================================================
REQUIRED APIs
==================================================

You must implement and preserve the REST and WebSocket shape described in architecture.md, including session APIs, knowledge APIs, rules APIs, review APIs, notes APIs, source preview APIs, config endpoints, health endpoints, metrics endpoints, and /ws/audio event contracts.

==================================================
REQUIRED SECURITY / OPS / RELIABILITY
==================================================

You must include:
- local auth or session control
- conservative CORS
- optional CSRF if auth design requires it
- upload allowlist
- upload size limits
- upload path sanitization
- transcript export permission checks
- rate limiting on upload/search/review endpoints
- audit logging for destructive actions
- restart-safe persistence rules
- degraded service visibility
- startup order awareness
- metrics collection
- acceptance test coverage

==================================================
REQUIRED ACCEPTANCE BEHAVIOR
==================================================

You must ensure the codebase can satisfy:
- end-to-end local conversation
- reliable interruption
- room mode silence unless triggered
- grounded answers with visible evidence
- weak evidence produces uncertainty
- document upload/index/reindex/delete
- searchable/exportable transcripts
- transcript segments + merged turns persisted
- Silent Review display-only corrections
- source-preview support for grounded evidence
- session-level rules activation
- manual verify without forced speech
- correction feedback and pinned findings
- no runtime internet dependency

==================================================
WHEN YOU COMPLETE ANY TASK
==================================================

At the end of each task return:
1. files changed
2. what was implemented
3. what areas of requirements.md were covered
4. what areas of architecture.md were covered
5. remaining gaps or TODOs for full compliance

If a request conflicts with the source-of-truth docs, implement the closest compliant version instead of improvising.
```

This global prompt locks Cursor to the exact stack, models, mode behaviors, services, state machine, data layer, UI surfaces, APIs, and operations model defined in your two documents.  

---

# PHASE 1 — repository, environment, and base application shell

```text
Using requirements.md and architecture.md as binding source-of-truth, build Phase 1 of Volta.

PHASE 1 GOAL
Create the full repository skeleton, environment scaffolding, minimal backend boot, minimal frontend boot, local filesystem structure, and Docker Compose baseline for the full application.

STACK TO USE
Frontend:
- Next.js
- TypeScript

Backend:
- FastAPI
- Uvicorn
- asyncio
- structured logging

Persistence:
- PostgreSQL
- Qdrant
- local filesystem

Deployment:
- Docker Compose

REQUIRED REPOSITORY STRUCTURE
Create and initialize this structure if missing:

volta/
├── docker-compose.yml
├── .env.example
├── docs/
│   ├── requirements.md
│   └── architecture.md
├── app/
│   ├── main.py
│   ├── config.py
│   ├── api/
│   ├── ws/
│   ├── core/
│   │   ├── orchestrator.py
│   │   ├── state.py
│   │   ├── routing.py
│   │   └── event_bus.py
│   ├── services/
│   │   ├── audio/
│   │   ├── vad/
│   │   ├── stt/
│   │   ├── llm/
│   │   ├── tts/
│   │   ├── rag/
│   │   ├── rules/
│   │   ├── review/
│   │   └── preview/
│   ├── db/
│   ├── models/
│   └── utils/
├── frontend/
│   ├── src/
│   │   ├── pages/
│   │   ├── components/
│   │   ├── hooks/
│   │   └── lib/
├── data/
│   ├── documents/
│   ├── rules/
│   ├── exports/
│   ├── logs/
│   └── audio_cache/
└── tests/

IMPLEMENT
1. Python project scaffolding and dependencies
2. frontend project scaffolding and dependencies
3. basic README with local run instructions only
4. Docker Compose baseline with services placeholders for:
   - frontend
   - backend-api
   - postgres
   - qdrant
   - stt-service
   - tts-service
   - llm-service
   - embedder-service
   - reranker-service
5. .env.example with all key runtime variables
6. initialize __init__.py and base package layout
7. no business logic yet
8. no cloud integrations
9. no fake model implementations beyond clean adapter scaffolding

CONSTRAINTS
- keep code minimal but production-minded
- no architecture redesign
- no random docs creation
- preserve service boundaries
- do not implement behavior not asked for yet

RETURN
- files changed
- repository tree created
- services scaffolded
- assumptions
- gaps left for next phase
```

This phase covers the repository structure, deployment direction, and local filesystem layout explicitly described in the architecture. 

---

# PHASE 2 — backend foundation, config, health, metrics, and service status

```text
Using requirements.md and architecture.md as binding source-of-truth, build Phase 2 of Volta.

PHASE 2 GOAL
Implement the backend foundation for the full application, including FastAPI boot, config, structured logging, health endpoints, degraded-state reporting, config endpoints, and metrics skeleton.

STACK / SERVICES TO PREPARE FOR
- FastAPI
- Uvicorn
- asyncio
- structured logging
- PostgreSQL
- Qdrant
- local service adapters for:
  - STT
  - TTS
  - LLM
  - embedder
  - reranker

IMPLEMENT
1. app/main.py FastAPI entrypoint
2. app/config.py settings system using environment variables
3. structured logging configuration
4. API router registration
5. GET /api/v1/health
   - return healthy / degraded / unavailable states
   - include service placeholders for:
     - postgres
     - qdrant
     - stt
     - tts
     - llm
     - embedder
     - reranker
6. GET /api/v1/metrics/summary
7. GET /api/v1/metrics/latency
8. GET /api/v1/config
9. PATCH /api/v1/config
10. local-backed repository abstraction for app config
11. basic dependency injection boundaries
12. health dependency rules scaffold:
    - backend unhealthy if postgres or qdrant unavailable
    - voice path degraded if stt or tts unavailable
    - knowledge path degraded if embedder or reranker unavailable
    - review path degraded if rules-engine or review-engine unavailable later
13. app_config persistence scaffold
14. initial tests for config and health behavior

DO NOT IMPLEMENT YET
- websocket audio
- persistence schema beyond what is needed for config/status
- business voice logic
- RAG logic
- Silent Review logic

RETURN
- files changed
- endpoints implemented
- health/degraded model
- config persistence behavior
- remaining gaps for next phase
```

This phase covers explicit health and config behavior from the architecture and requirements, including degraded vs unavailable service visibility.  

---

# PHASE 3 — websocket audio contract, frontend conversation shell, and audio transport foundation

```text
Using requirements.md and architecture.md as binding source-of-truth, build Phase 3 of Volta.

PHASE 3 GOAL
Implement the first frontend/backend voice shell with WebSocket audio control, conversation screen UI skeleton, and protocol contracts needed for streaming-first behavior.

STACK TO USE
Frontend:
- Next.js
- TypeScript
- Web Audio API
- prepare for AudioWorklet
- WebSocket

Backend:
- FastAPI WebSocket endpoint

AUDIO CONTRACT
Use transport assumptions:
- 16-bit PCM
- 16 kHz
- mono

IMPLEMENT BACKEND
1. WebSocket endpoint at /ws/audio
2. typed message parsing for client -> server:
   - start
   - stop
   - interrupt
   - mute
   - unmute
   - mode_switch
   - manual_verify
   - hand_raise_approve
   - hand_raise_reject
3. typed event model for server -> client:
   - state_change
   - transcript_partial
   - transcript_final
   - response_start
   - response_text
   - response_citations
   - response_complete
   - interrupted
   - suggestion
   - correction_card
   - source_preview_ready
   - latency_report
   - error
4. binary PCM support shape for mic frames and TTS frames
5. protocol schemas and tests

IMPLEMENT FRONTEND
1. Conversation screen
2. mic start/stop controls
3. manual interrupt button
4. state indicator:
   - listening
   - processing
   - speaking
5. partial transcript area
6. final transcript area
7. streamed assistant text area
8. WebSocket connection hook
9. audio session hook scaffold
10. event handling state store
11. simple settings/control panel scaffold for later mode changes

DO NOT IMPLEMENT YET
- real STT logic
- real TTS logic
- source preview
- room mode behavior
- rules/review behavior
- RAG behavior

RETURN
- files changed
- websocket contract
- frontend screens/components added
- protocol summary
- next gaps
```

This phase directly covers the `/ws/audio` contract shape, the frontend conversation surface, and the streaming-first voice transport assumptions. 

---

# PHASE 4 — state machine, orchestrator, VAD interfaces, STT interfaces, and interruption cascade

```text
Using requirements.md and architecture.md as binding source-of-truth, build Phase 4 of Volta.

PHASE 4 GOAL
Implement the control spine of the application:
- state machine
- session orchestrator
- VAD controller interface
- STT engine interface
- interruption cascade
- queue priority rules

STACK / MODEL CONTEXT
- VAD primary target: Silero VAD
- optional VAD pre-gate target: WebRTC VAD
- STT target: NVIDIA Nemotron streaming ASR
These should initially be implemented behind clean adapter interfaces.

IMPLEMENT
1. primary session states:
   - IDLE
   - LISTENING
   - PROCESSING
   - GENERATING
   - SPEAKING
   - INTERRUPTED
   - ROOM_PASSIVE
   - ROOM_TRIGGERED
2. secondary flags:
   - silent_review_enabled
   - room_mode_enabled
   - speech_output_allowed
   - manual_verify_active
   - rules_enabled
   - source_preview_open
3. session-orchestrator as the central control layer
4. orchestrator event handling for:
   - speech_start
   - speech_end
   - end_of_turn
   - barge_in
   - route_resolved
   - tts_started
   - response_complete
   - stop
   - interrupt
   - mute
   - unmute
   - mode switch
5. vad-controller interface that emits:
   - speech_start
   - speech_end
   - end_of_turn
   - barge_in
6. stt-engine interface that emits:
   - transcript_partial
   - transcript_final
   - confidence
   - timing metadata
7. priority handling:
   Priority 1:
   - barge_in
   - stop
   - mute
   Priority 2:
   - mode switch
   - end session
   - room speak approval
   Priority 3:
   - config change
   - notes save
   - non-critical preview actions
8. interruption cascade exact behavior:
   - stop TTS first
   - cancel LLM second
   - flush output audio third
   - log interrupted turn
   - return to LISTENING
9. tests for state transitions and interruption behavior

DO NOT IMPLEMENT YET
- real LLM/TTS generation
- knowledge routing
- room summaries
- review engine behavior

RETURN
- files changed
- states implemented
- orchestrator behavior
- priority rules implemented
- interruption logic summary
- next gaps
```

This phase covers the most important control logic in the architecture: orchestrator ownership, VAD/STT outputs, priority rules, and interruption behavior. 

---

# PHASE 5 — persistence layer for sessions, transcript segments, transcript turns, summaries, metrics, and audit base

```text
Using requirements.md and architecture.md as binding source-of-truth, build Phase 5 of Volta.

PHASE 5 GOAL
Implement the first serious persistence layer for session and transcript behavior, including strict separation of transcript segments and merged turns.

STACK
- PostgreSQL
- migration system of your choice, clean and production-minded

IMPLEMENT DATABASE / MODELS / REPOSITORIES FOR
1. sessions
2. transcript_segments
3. transcript_turns
4. session_summaries
5. latency_metrics
6. audit_log
7. app_config if not already persisted

MINIMUM REQUIRED FIELDS
transcript_segments:
- id
- session_id
- segment_index
- speaker_role
- text
- timestamp_start
- timestamp_end
- is_final
- confidence
- created_at

transcript_turns:
- id
- session_id
- turn_index
- role
- content
- route
- was_interrupted
- confidence
- evidence_used
- evidence_decision
- citations
- created_at

audit_log:
- id
- actor
- action
- target_type
- target_id
- details
- created_at

IMPLEMENT REPOSITORIES / WIRING FOR
- create session
- update session state
- append transcript segment
- append transcript turn
- mark interrupted turn
- store summary records
- store latency records
- append audit events
- fetch session transcript
- list sessions
- delete session with audit logging

IMPLEMENT APIS
- POST /api/v1/sessions
- GET /api/v1/sessions
- GET /api/v1/sessions/{session_id}
- PATCH /api/v1/sessions/{session_id}
- DELETE /api/v1/sessions/{session_id}
- GET /api/v1/sessions/{session_id}/transcript
- GET /api/v1/sessions/{session_id}/summary
- POST /api/v1/sessions/{session_id}/export

IMPLEMENT
- transcript export locally
- searchable transcript history foundation
- orchestrator/STT wiring so low-level segments and merged turns are both preserved

CONSTRAINTS
- do not collapse segments and turns
- keep merged turn creation explicit
- mark interrupted turns clearly
- add tests for persistence and export

RETURN
- files changed
- schemas/migrations added
- APIs added
- transcript storage behavior
- remaining gaps
```

This phase covers the transcript model, summaries, metrics, audit logging, session history, and export requirements.  

---

# PHASE 6 — routing cascade, command handling, transcript-note handling, and local conversation policy

```text
Using requirements.md and architecture.md as binding source-of-truth, build Phase 6 of Volta.

PHASE 6 GOAL
Implement the 3-tier routing system and local conversation policy.

STACK / MODEL CONTEXT
- deterministic rules first
- lightweight classifier second
- LLM fallback only when uncertain

FINAL ROUTE LABELS
- casual_chat
- knowledge
- command
- room_control
- transcript_note

IMPLEMENT
1. deterministic rules router for obvious commands:
   - stop
   - interrupt
   - mute
   - unmute
   - switch mode
   - wake phrase
   - permission phrase
   - simple transcript-note commands
2. lightweight classifier interface and first implementation for:
   - casual_chat
   - knowledge
   - transcript_note
   - ambiguous command-like input
3. LLM fallback interface used only when needed
4. route storage on transcript_turns
5. orchestrator integration after end_of_turn
6. conversation output policy scaffold:
   - spoken replies short by default
   - longer detail belongs in UI
7. ensure retrieval is not triggered for casual chat
8. ensure Silent Review remains an output policy, not a separate route type
9. tests that prove:
   - commands bypass LLM
   - casual chat does not trigger retrieval
   - transcript note route works
   - knowledge route is chosen only when appropriate

DO NOT IMPLEMENT YET
- actual RAG retrieval
- full room behavior
- full review behavior

RETURN
- files changed
- routing logic added
- route policy behavior
- tests proving routing rules
- next gaps
```

This phase implements the routing cascade and response policy required in both docs.  

---

# PHASE 7 — LLM engine, TTS engine, streaming response path, and spoken output policy

```text
Using requirements.md and architecture.md as binding source-of-truth, build Phase 7 of Volta.

PHASE 7 GOAL
Implement the first real conversation generation path.

MODEL / STACK CONTEXT
LLM:
- TensorRT-LLM
- NVIDIA Llama 3.1 8B Instruct NVFP4/FP4

TTS:
- primary: Kyutai TTS
- fallback: Kokoro
- optional CPU emergency fallback

IMPLEMENT
1. llm-engine interface and local adapter scaffold
2. tts-engine interface and local adapter scaffold
3. token/text streaming from llm-engine
4. safe clause/sentence handoff from llm-engine to tts-engine
5. tts-engine behavior:
   - quick start
   - immediate cancellation
   - per-utterance fallback only
6. audio-gateway behavior scaffold:
   - receive PCM output from TTS
   - stream TTS audio back to browser
   - prioritize interrupt/stop/mute
7. conversation output policy:
   - default spoken replies should be short, typically 1 to 3 sentences
   - long evidence detail shown in UI, not read aloud
8. orchestrator transitions:
   - PROCESSING -> GENERATING
   - GENERATING -> SPEAKING when first audio ready
   - SPEAKING -> LISTENING on completion
9. ensure interruption immediately cancels both LLM and TTS
10. update frontend to render streamed assistant text and later citation area
11. tests for streaming/cancellation/state behavior

DO NOT IMPLEMENT YET
- grounded RAG generation
- review engine corrections
- room mode summaries

RETURN
- files changed
- llm/tts interfaces and adapters
- streaming flow
- spoken policy behavior
- next gaps
```

This phase makes the Conversation Mode actually work as intended: short spoken replies, streamed output, fast start, and interruption responsiveness.  

---

# PHASE 8 — Knowledge Mode ingestion, documents, chunks, embeddings, Qdrant, and document lifecycle

```text
Using requirements.md and architecture.md as binding source-of-truth, build Phase 8 of Volta.

PHASE 8 GOAL
Implement the full local document ingestion and indexing pipeline for Knowledge Mode.

STACK / MODEL CONTEXT
- Parser: Docling
- Chunking: semantic chunking
- Embeddings: BGE-M3
- Vector DB: Qdrant
- Reranker target: local reranker

SUPPORTED FILE TYPES FOR MVP
- PDF
- DOCX
- TXT
- Markdown
- PPTX

IMPLEMENT DATABASE / MODELS / MIGRATIONS
1. documents
2. document_chunks

document_chunks should preserve when available:
- id
- document_id
- chunk_index
- text
- page_number
- section_title
- char_start
- char_end
- snippet
- page_anchor
- bbox
- token_count
- qdrant_point_id
- created_at

IMPLEMENT QDRANT COLLECTION
- knowledge_chunks

Payload fields should include:
- document_id
- document_name
- chunk_index
- text
- page_number
- section_title
- snippet
- char_start
- char_end
- page_anchor
- bbox
- token_count

IMPLEMENT APIs
- POST /api/v1/knowledge/upload
- GET /api/v1/knowledge/documents
- GET /api/v1/knowledge/documents/{document_id}
- GET /api/v1/knowledge/documents/{document_id}/chunks
- DELETE /api/v1/knowledge/documents/{document_id}
- POST /api/v1/knowledge/documents/{document_id}/reindex
- POST /api/v1/knowledge/search

IMPLEMENT INGESTION FLOW
- upload validation
- local file save under /data/documents
- Docling parse
- semantic chunking
- embeddings
- Qdrant storage
- PostgreSQL metadata mirror
- status update tracking

IMPLEMENT VALIDATION / SAFETY
- allowlist supported file types
- clear rejection message for unsupported formats
- upload size limits
- upload path sanitization
- failed ingestion clear error state
- delete removes index entries and metadata records
- audit destructive actions

ADD TESTS
- upload validation
- ingestion flow
- reindex
- delete
- chunk metadata preservation

RETURN
- files changed
- ingestion pipeline
- schemas added
- APIs added
- remaining gaps
```

This phase covers the Knowledge Mode ingestion flow, supported formats, metadata preservation, and document lifecycle requirements.  

---

# PHASE 9 — grounded retrieval, reranking, evidence gate, citations, source chips, and uncertainty behavior

```text
Using requirements.md and architecture.md as binding source-of-truth, build Phase 9 of Volta.

PHASE 9 GOAL
Implement the grounded answer path for Knowledge Mode, including evidence classes, citation payloads, source chips, and uncertainty behavior.

STACK / MODEL CONTEXT
- embeddings: BGE-M3
- vector db: Qdrant
- reranker: local reranker
- evidence gate: local scoring/policy layer
- grounded answer generation uses the local LLM path already implemented

IMPLEMENT
1. retrieval path only for route=knowledge
2. hybrid retrieval support if useful through dense/sparse payload strategy, but keep it local and simple
3. local reranking before final answer generation
4. evidence-gating policy that classifies results into:
   - grounded
   - partial
   - weak
   - none
5. answer behavior by evidence:
   - grounded: answer normally with citations
   - partial: answer with caveat and citations
   - weak: low-confidence wording, avoid strong unsupported claims
   - none: say local knowledge is insufficient
6. citation packaging with:
   - document name
   - page number if available
   - section title if available
   - snippet
   - chunk index
   - preview metadata
7. store evidence_decision and citations on transcript_turns
8. frontend citation rendering under grounded answers:
   - source chips
   - doc name
   - page number
   - section title
   - snippet/label
   - relevance/confidence if shown
9. do not read long citations aloud
10. tests for:
   - no retrieval on casual chat
   - grounded/partial/weak/none behavior
   - citation payload integrity
   - uncertainty wording

RETURN
- files changed
- evidence system
- grounded answer flow
- citation/source chip behavior
- next gaps
```

This phase implements the evidence policy, grounded answers, citations, and source chips required in both docs.  

---

# PHASE 10 — source preview, page-aware evidence trace, preview panel, and fallback highlighting

```text
Using requirements.md and architecture.md as binding source-of-truth, build Phase 10 of Volta.

PHASE 10 GOAL
Implement full source preview and evidence trace behavior.

IMPLEMENT BACKEND
1. GET /api/v1/source-preview/{document_id}/{chunk_index}
2. POST /api/v1/source-preview/resolve

Preview payload should include when available:
- document id
- document name
- page number
- section title
- chunk index
- snippet
- char_start
- char_end
- page_anchor
- bbox
- fallback highlight metadata

IMPLEMENT FRONTEND
1. Source Preview panel
2. page preview
3. document name
4. page number
5. section title
6. snippet side panel
7. next/previous citation navigation
8. clicking a source chip opens the preview panel
9. navigate to correct page
10. highlight exact or approximate chunk location
11. support multiple citations per answer
12. show supporting snippet alongside page preview

FALLBACK BEHAVIOR
If exact coordinates are missing:
- open correct page
- approximate highlight the retrieved text span
- still show the snippet clearly

CONSTRAINTS
- keep preview local
- do not over-engineer the document viewer
- approximate highlight is acceptable if exact is unavailable
- preserve source_preview_open flag behavior
- add tests for preview resolution and fallback mode

RETURN
- files changed
- preview APIs
- preview panel behavior
- exact/approximate highlighting logic
- remaining gaps
```

This phase covers the source-preview flow and page-aware evidence trace requirements, including fallback behavior when exact metadata is absent.  

---

# PHASE 11 — Rules Library, rules engine, review engine, correction cards, Silent Review Mode, and origin badges

```text
Using requirements.md and architecture.md as binding source-of-truth, build Phase 11 of Volta.

PHASE 11 GOAL
Implement the rules system, review engine, correction-card workflow, and Silent Review Mode.

STACK / LOGIC CONTEXT
- rules remain local-only
- review combines rules findings, transcript context, and optional retrieved evidence
- Silent Review is an output policy, not a separate route type

IMPLEMENT DATABASE / MODELS / MIGRATIONS
1. rule_sets
2. rules
3. session_rule_sets
4. corrections

MINIMUM SESSION RULES BEHAVIOR
- a session may use zero, one, or multiple active rule sets
- rule sets are enable/disable per session
- ordering/priority must be persisted
- rule version/activation state persisted

IMPLEMENT APIs
Rules:
- POST /api/v1/rules/upload
- POST /api/v1/rules
- GET /api/v1/rules
- GET /api/v1/rules/{rule_set_id}
- PATCH /api/v1/rules/{rule_set_id}
- DELETE /api/v1/rules/{rule_set_id}
- POST /api/v1/sessions/{session_id}/rules/activate
- POST /api/v1/sessions/{session_id}/rules/deactivate
- PATCH /api/v1/sessions/{session_id}/rules/order

Review:
- POST /api/v1/review/check
- POST /api/v1/review/verify

IMPLEMENT RULES ENGINE
1. load active rule sets
2. evaluate:
   - live utterance text
   - transcript span text
   - manually selected text
3. return:
   - matched rules
   - severity
   - priority
   - explanation
   - rule IDs
   - rule-set IDs
   - suggestion to escalate to Rules + RAG when needed
4. keep rule matching deterministic-first and simple before adding fancy reasoning

IMPLEMENT REVIEW ENGINE
1. combine:
   - rules findings
   - transcript context
   - optional retrieved evidence
2. produce correction cards
3. evidence status
4. suggested correction
5. explanation
6. origin badges:
   - Rules
   - RAG
   - Transcript
   - Rules + RAG
7. confidence
8. citations when knowledge-backed
9. uncertainty wording rules:
   - Grounded: “This statement appears incorrect based on the configured rules and indexed knowledge.”
   - Partial: “This statement may be inconsistent with the configured rules or indexed knowledge.”
   - Weak: “I found a possible inconsistency, but I do not have enough evidence to confirm it.”

IMPLEMENT SILENT REVIEW MODE
1. no TTS
2. no autonomous speech
3. UI-only correction cards
4. works on:
   - live speech
   - transcript review
   - selected text
5. preserve same uncertainty policy as main RAG system

IMPLEMENT FRONTEND
1. Rules Library panel
2. Silent Review panel
3. correction card rendering with:
   - flagged statement
   - reason
   - suggested correction
   - evidence status
   - confidence
   - citations
   - origin badges
   - dismiss action placeholder
   - optional expand details / show full reasoning placeholder

ADD TESTS
- no TTS in Silent Review
- origin badge correctness
- wording policy
- session rule ordering
- review output structure

RETURN
- files changed
- rules/review features added
- Silent Review behavior
- remaining gaps
```

This phase covers rules, review, origin badges, and Silent Review behavior exactly as specified.  

---

# PHASE 12 — manual verify, correction feedback, notes, pinned findings, and linked evidence preservation

```text
Using requirements.md and architecture.md as binding source-of-truth, build Phase 12 of Volta.

PHASE 12 GOAL
Implement manual verify, correction feedback actions, notes, pinned findings, and evidence-preserving reopen behavior.

IMPLEMENT DATABASE / MODELS / MIGRATIONS
1. notes

Minimum notes fields:
- id
- session_id
- note_type
- title
- content
- linked_citations
- linked_correction_id
- is_pinned
- created_at
- updated_at

IMPLEMENT APIS
Notes:
- GET /api/v1/sessions/{session_id}/notes
- POST /api/v1/sessions/{session_id}/notes
- PATCH /api/v1/notes/{note_id}
- DELETE /api/v1/notes/{note_id}
- POST /api/v1/notes/{note_id}/pin
- POST /api/v1/notes/{note_id}/unpin

Correction feedback:
- POST /api/v1/review/corrections/{correction_id}/dismiss
- POST /api/v1/review/corrections/{correction_id}/mark_unhelpful
- POST /api/v1/review/corrections/{correction_id}/save_to_notes

MANUAL VERIFY
Implement support for:
- selected statement
- selected transcript span
- selected text block
- check against rules
- check against knowledge
- check against both
- display-only result card
- optional source preview
- use from:
  - conversation history
  - room transcript
  - source preview panel

IMPLEMENT NOTES / PINNED FINDINGS UI
1. Notes / Pinned Findings panel
2. save to notes
3. pin important finding
4. reopen note with linked evidence intact
5. searchable notes within session
6. support notes containing:
   - correction cards
   - grounded answers
   - action items
7. preserve citations and linked correction references

CONSTRAINTS
- manual verify must not force spoken output unless current mode explicitly allows speech
- notes remain local-only
- pinned items must be searchable within the session
- add tests for linked evidence preservation and reopen behavior

RETURN
- files changed
- manual verify behavior
- correction feedback actions
- notes/pinning behavior
- remaining gaps
```

This phase covers manual verify, correction feedback, notes, and pinned findings preservation requirements.  

---

# PHASE 13 — Room Mode, rolling summaries, topic extraction, action items, suggestion queue, and permission-based speaking

```text
Using requirements.md and architecture.md as binding source-of-truth, build Phase 13 of Volta.

PHASE 13 GOAL
Implement MVP Room Mode fully and safely.

ROOM MODE REQUIRED BEHAVIOR
- continuous transcript capture while active
- rolling transcript storage
- rolling summary generation
- topic extraction
- action-item extraction
- suggestion generation from transcript context or local knowledge
- silent-by-default behavior
- speak only after explicit trigger

ALLOWED TRIGGERS TO SPEAK
- wake phrase
- permission phrase such as “now you can speak”
- manual speak button
- explicit UI approval of a suggestion
- hand-raise style approval flow that surfaces an alert and requires confirmation before speech

HARD RULE
- suggestions must never auto-speak in MVP

IMPLEMENT STATE / FLOW
1. ROOM_PASSIVE
2. ROOM_TRIGGERED
3. room-mode flow:
   - continuous room audio
   - transcript segments persistence
   - rolling summary/topic/action-item generation
   - suggestion generation
   - no speech by default
   - if triggered -> route -> optional rag -> llm -> tts -> back to ROOM_PASSIVE

IMPLEMENT UI
1. Room screen
2. passive listening status
3. rolling transcript
4. rolling summary
5. topic list
6. action items
7. suggestion queue
8. suggestion categories:
   - fact check
   - contradiction
   - relevant knowledge
   - action reminder
   - follow-up question
9. suggestion confidence
10. suggestion timestamps
11. non-intrusive display
12. trigger-to-speak control
13. hand-raise approve flow
14. hand-raise reject flow
15. room status indicator

IMPLEMENT PERSISTENCE / LOGIC
- rolling transcript storage
- summary storage
- topic extraction results
- action-item records
- suggestion records
- confidence display behavior

CONSTRAINTS
- room mode must not destabilize normal Conversation Mode
- no autonomous unsolicited speaking
- explicit approval required before speaking
- add tests for silence enforcement, trigger-to-speak, and no-auto-speak

RETURN
- files changed
- room mode features added
- silence enforcement behavior
- remaining gaps
```

This phase covers Room Mode end to end, including passive listening, summaries, suggestions, approval flow, and silence enforcement.  

---

# PHASE 14 — settings, admin controls, security, rate limits, audit coverage, restart behavior, and acceptance hardening

```text
Using requirements.md and architecture.md as binding source-of-truth, build Phase 14 of Volta.

PHASE 14 GOAL
Implement the remaining control-plane, settings, security, and operational hardening needed for full MVP compliance.

IMPLEMENT SETTINGS / ADMIN UI
1. Settings screen with:
   - wake phrase
   - speech style (concise, normal, detailed)
   - response policy (chat-first, RAG-first, grounded-only)
   - silence threshold
   - STT chunk setting
   - auto suggestions on/off
   - mic device selection
   - speaker device selection
   - thresholds
   - service status
   - admin controls
2. Sessions screen with:
   - session list
   - summaries
   - transcript search
   - export
   - rename/delete controls
3. Knowledge Base screen with:
   - upload
   - ingestion progress
   - document list
   - status
   - reindex
   - delete
   - preview access

IMPLEMENT SECURITY / OPS
1. conservative CORS
2. local auth or session control scaffold
3. optional CSRF if needed by auth design
4. rate limiting for upload/search/review endpoints
5. upload file type allowlist
6. upload size limits
7. upload path sanitization
8. transcript export permission checks
9. audit logging for destructive actions:
   - delete document
   - reindex document
   - delete session
   - export transcript
   - delete rule set
   - activate/deactivate session rule set
10. service health visibility in UI
11. latency metrics recording across:
   - end-of-turn latency
   - STT finalize latency
   - routing latency
   - retrieval latency
   - rerank latency
   - rules evaluation latency
   - review generation latency
   - LLM first-token latency
   - TTS first-audio latency
   - end-to-end response latency
   - interruption latency
   - source-preview load latency
12. startup order awareness:
   - PostgreSQL
   - Qdrant
   - STT service
   - TTS service
   - LLM service
   - backend API
   - frontend
13. restart policy behavior:
   - AI worker restart-safe behavior
   - session metadata preserved
   - in-flight turns marked interrupted or failed
   - degraded state visible
14. Docker Compose readiness review

ADD TESTS
- rate limiting
- export permission path
- audit logging
- degraded service visibility
- interrupted turn marking
- startup dependency assumptions where practical

RETURN
- files changed
- hardening features added
- remaining gaps for true MVP compliance
```

This phase covers the remaining settings, admin UI, security controls, audit logging, metrics, startup order, and restart behavior that the two docs require.  

---

# PHASE 15 — full-spec audit, release-gating scenarios, and closure pass

```text
Using requirements.md and architecture.md as binding source-of-truth, perform the final Phase 15 closure pass for Volta.

PHASE 15 GOAL
Audit the entire codebase, close remaining compliance gaps, and make sure the application fully covers the MVP defined in both documents.

TASKS
1. audit the codebase strictly against BOTH documents
2. identify:
   - covered areas
   - partial areas
   - missing areas
   - architecture mismatches
   - requirements mismatches
   - risk areas
3. implement only the missing or incomplete items needed for full MVP compliance
4. do not redesign architecture
5. do not refactor stable code unnecessarily
6. preserve stable interfaces unless a change is required for compliance
7. add or update tests for every corrected gap

YOU MUST EXPLICITLY VERIFY COVERAGE OF
- Conversation Mode
- Room Mode
- Knowledge Mode
- Silent Review Mode
- fully local runtime
- WebSocket audio control flow
- orchestrator state machine
- interruption cascade
- transcript segments + merged turns
- sessions/history/search/export
- upload/index/reindex/delete/search
- evidence classes
- grounded answers + citations
- source chips
- source preview panel
- rules library
- rules engine
- review engine
- manual verify
- correction feedback actions
- notes and pinned findings
- health endpoints
- degraded-state reporting
- metrics
- security controls
- audit logs
- startup dependency assumptions
- local filesystem layout
- Docker Compose readiness
- release-gating tests

YOU MUST ALSO CHECK RELEASE-GATING SCENARIOS
1. user starts a conversation and receives a spoken response
2. user interrupts mid-sentence and audio stops quickly
3. casual question does not trigger retrieval
4. document question returns grounded citations
5. unavailable knowledge returns uncertainty
6. room mode records transcript without auto-speaking
7. wake phrase / permission phrase triggers room-mode response
8. upload / reindex / delete work
9. session history visible after restart
10. transcript export succeeds locally
11. TTS primary failure falls back before utterance start, not mid-utterance
12. health endpoints show degraded services correctly
13. Silent Review flags a statement and shows display-only correction card
14. Silent Review remains silent
15. clicking source chip opens correct page preview
16. source preview works in approximate mode
17. Manual Verify checks against rules and knowledge
18. activating a rule set changes review results when appropriate
19. correction can be pinned and reopened with evidence intact
20. room-mode hand-raise requires approval before speech

FINAL RETURN FORMAT
1. files changed
2. remaining limitations if any
3. final compliance checklist with each major requirement marked:
   - complete
   - partial
   - missing
4. blockers preventing true MVP completion if any
5. recommended final cleanup tasks before production use
```

This last phase forces Cursor to do a strict closure pass against both files and the release-gating scenarios defined in the requirements.  

---

## How to use this correctly

Paste them in this order:

1. **Master Prompt 0**
2. **Phase 1**
3. **Phase 2**
4. **Phase 3**
5. **Phase 4**
6. **Phase 5**
7. **Phase 6**
8. **Phase 7**
9. **Phase 8**
10. **Phase 9**
11. **Phase 10**
12. **Phase 11**
13. **Phase 12**
14. **Phase 13**
15. **Phase 14**
16. **Phase 15**

That sequence matches the architecture’s phased build logic while also covering the full product surface from the requirements.  

## Why this is better than the earlier prompt pack

Because this version explicitly names:

* the **exact stack**
* the **exact models**
* the **exact services**
* the **exact DB objects**
* the **exact UI screens/panels**
* the **exact REST and WebSocket behavior**
* the **exact state machine**
* the **exact evidence rules**
* the **exact Room Mode constraints**
* the **exact Silent Review constraints**
* the **exact security and operations requirements**
* the **exact release-gating scenarios**  

So yes — this one is much closer to “cover every nook and corner.”

If you want, I’ll next turn this into a **single giant all-in-one Cursor master build prompt** so you only paste one prompt at the start and then use short follow-up prompts for each phase.
