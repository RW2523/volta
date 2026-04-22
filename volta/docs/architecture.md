# Volta Architecture v3
## Full End-to-End Technical Architecture
**Version:** 3.0  
**Status:** Final consolidated architecture baseline  
**Target Platform:** NVIDIA DGX Spark  
**Runtime Constraint:** Fully local at runtime, with no external APIs or hosted services

---

## 1. Architecture Purpose

This document defines the complete technical architecture for Volta based on `requirements.md`.

It covers:
- system topology,
- service boundaries,
- technology stack,
- runtime modes,
- state machines,
- routing logic,
- RAG design,
- silent review design,
- source preview and evidence trace,
- rules library and policy management,
- manual verify actions,
- pinned notes and correction feedback,
- APIs and WebSocket protocol,
- database and vector schema,
- file layout,
- security controls,
- operations and health policy,
- deployment on DGX Spark,
- and phased implementation guidance.

This architecture is designed to be buildable, testable, and production-minded while remaining simple enough for a first strong release.

---

## 2. Architecture Principles

1. **Fully local runtime**  
   All inference, retrieval, storage, transcript processing, rule evaluation, and evidence preview must remain local at runtime.

2. **Streaming-first design**  
   Audio input, transcription, token generation, TTS, and UI updates must all be structured as streaming pipelines.

3. **Interruptibility over verbosity**  
   The assistant must stop quickly and reliably. Cancel safety has higher priority than long-form spoken richness.

4. **Grounding before confidence**  
   When the system answers from knowledge or shows a correction, it must preserve the distinction between grounded, partial, weak, and absent evidence.

5. **One primary LLM runtime for MVP**  
   The critical path must stay debuggable. Do not split the main assistant loop across multiple main LLMs in V1.

6. **Silent-by-default review workflows**  
   Silent Review Mode, room suggestions, manual verification, and correction cards must all work without forcing speech output.

7. **Evidence must be inspectable**  
   Grounded answers and corrections must preserve enough metadata to let the user inspect the exact or approximate source page and chunk location.

8. **Rules and RAG are complementary, not merged blindly**  
   Rule-based findings and RAG-based findings must be tracked distinctly and surfaced clearly in the UI.

9. **Separate raw streaming data from user-facing history**  
   Transcript segments and merged turns must be stored separately.

10. **Operations must be explicit**  
    Startup order, health dependency rules, restart policy, rate limits, audit logs, and degraded-mode behavior must be first-class architecture elements.

---

## 3. Final Technology Stack

## 3.1 Frontend
- **Next.js**
- **TypeScript**
- **Web Audio API**
- **AudioWorklet** for microphone capture
- **WebSocket** for real-time audio and events
- optional PDF/document preview rendering library for source preview

## 3.2 Backend
- **FastAPI**
- **Uvicorn**
- **asyncio**
- internal event bus in-process for service coordination
- structured logging

## 3.3 Core AI services
- **STT:** NVIDIA Nemotron streaming ASR
- **VAD:** Silero VAD, optional WebRTC VAD pre-gate
- **LLM:** TensorRT-LLM serving **NVIDIA Llama 3.1 8B Instruct NVFP4/FP4**
- **TTS:** Kyutai TTS primary
- **TTS fallback:** Kokoro
- optional CPU emergency TTS fallback if needed

## 3.4 RAG and retrieval
- **Parser:** Docling
- **Chunking:** semantic chunking
- **Embeddings:** BGE-M3
- **Vector DB:** Qdrant
- **Reranker:** local reranker
- **Evidence gate:** local scoring and policy layer

## 3.5 Persistence
- **PostgreSQL**
- **Qdrant**
- **Local filesystem**

## 3.6 Deployment
- **Docker Compose** first
- optional Kubernetes later only if truly needed

---

## 4. High-Level Runtime Topology

```text
Browser UI
  ├─ mic capture
  ├─ speaker playback
  ├─ transcript, corrections, citations, source preview
  ▼
FastAPI Gateway
  ├─ REST API
  └─ WebSocket /ws/audio

Core services
  ├─ audio-gateway
  ├─ vad-controller
  ├─ stt-engine
  ├─ session-orchestrator
  ├─ query-router
  ├─ rag-pipeline
  ├─ rules-engine
  ├─ review-engine
  ├─ llm-engine
  ├─ tts-engine
  └─ data-layer

Persistence
  ├─ PostgreSQL
  ├─ Qdrant
  └─ local filesystem
```

---

## 5. Runtime Modes and Mode Policy

Volta supports four primary runtime modes:

1. **Conversation Mode**  
   Primary voice interaction mode with speech in and speech out.

2. **Room Mode**  
   Passive listening mode with transcript accumulation, summaries, action items, and suggestion generation. Silent unless explicitly triggered.

3. **Knowledge Mode**  
   Document ingestion, indexing, retrieval, grounded answers, and evidence inspection.

4. **Silent Review Mode**  
   Display-only mode for statement checking, correction cards, rule evaluation, and grounded evidence inspection without speech output.

### Important architecture note
Silent Review Mode is an **output and behavior policy**, not a separate full inference stack. It reuses transcript, rules, retrieval, and evidence services but suppresses spoken output.

---

## 6. Service Modules and Boundaries

Volta is decomposed into 11 backend modules plus the frontend.

## 6.1 `frontend`

**Responsibilities**
- capture mic audio
- play speaker audio
- render partial transcript
- render final transcript turns
- render correction cards
- render source chips
- render source preview panel
- render rules library panel
- render pinned findings / notes
- manage session controls and settings
- manage manual verify interactions
- manage room-mode approval flows

**Major UI surfaces**
- Conversation screen
- Room screen
- Knowledge Base screen
- Sessions screen
- Settings screen
- Silent Review panel
- Source Preview panel
- Rules Library panel
- Notes / Pinned Findings panel

---

## 6.2 `api-gateway`

**Responsibilities**
- expose REST endpoints
- expose `/ws/audio`
- perform request authentication or local session validation
- validate upload/search/export requests
- enforce rate limits
- route audio/control events inward
- expose health and metrics
- normalize backend responses for UI consumption

**Non-responsibilities**
- does not own orchestration state
- does not own retrieval logic
- does not own transcript merge logic
- does not own correction scoring

---

## 6.3 `audio-gateway`

**Responsibilities**
- receive incoming PCM audio frames from browser
- fan out mic audio to VAD and STT
- receive PCM output from TTS
- stream TTS audio back to browser
- prioritize interrupt, stop, and mute events
- manage per-session audio buffers

**Input format**
- 16-bit PCM
- 16 kHz
- mono

**Output format**
- PCM stream for browser playback

**Hard requirement**
Priority-1 stop/interrupt signals must bypass normal queues.

---

## 6.4 `vad-controller`

**Responsibilities**
- detect speech start
- detect speech end
- determine end-of-turn
- detect barge-in during assistant speech

**Implementation**
- Silero VAD as primary
- WebRTC VAD as optional fast pre-gate

**Outputs**
- `speech_start`
- `speech_end`
- `end_of_turn`
- `barge_in`

**Configurable parameters**
- `silence_threshold_ms`
- `min_speech_duration_ms`
- `barge_in_threshold_ms`
- `pre_gate_enabled`

**Boundary**
This service emits events only. It does not decide content or route type.

---

## 6.5 `stt-engine`

**Responsibilities**
- perform streaming ASR
- emit partial transcript events
- emit final transcript events
- support room-mode continuous capture
- persist raw transcript segments through the data layer
- provide final utterance text to orchestrator/router

**Primary model**
- NVIDIA Nemotron streaming ASR

**Fallback**
- faster-whisper for offline re-transcription or repair only

**Critical outputs**
- transcript segments
- final utterance text
- confidence values
- timing metadata

**Hard requirement**
The system must persist both:
1. low-level streaming transcript segments, and
2. merged user-facing transcript turns.

---

## 6.6 `session-orchestrator`

This is the main coordination layer.

**Responsibilities**
- own the session state machine
- react to events from UI, VAD, STT, router, review engine, LLM, and TTS
- determine next action after each event
- manage mode transitions
- coordinate interruption cascade
- log turn outcomes
- enforce room silence-by-default
- enforce silent review speech suppression
- persist state transitions

**Critical path actions**
- after `end_of_turn`, call router
- after route resolution, call chat path or knowledge path
- during assistant speech, keep barge-in detection alive
- during silent review, suppress TTS and publish correction cards only
- on interruption, stop TTS first, then cancel LLM, then flush audio output

---

## 6.7 `query-router`

The router follows a required 3-tier cascade.

### Tier 1: deterministic rules
Used for obvious controls and phrases:
- stop
- interrupt
- mute
- unmute
- switch mode
- wake phrase
- permission phrase
- manual room controls
- simple transcript-note commands

### Tier 2: lightweight classifier
Used for:
- casual chat
- knowledge question
- transcript note
- ambiguous command-like input

### Tier 3: LLM fallback
Used only when uncertainty remains.

**Final route labels**
- `casual_chat`
- `knowledge`
- `command`
- `room_control`
- `transcript_note`

**Architecture rule**
Silent Review Mode does not add a new route type. It changes output behavior.

---

## 6.8 `rag-pipeline`

**Responsibilities**
- ingest files
- parse files
- chunk text semantically
- embed chunks
- store vectors
- retrieve relevant chunks
- rerank results
- gate evidence quality
- package citations and preview metadata

**Core stack**
- Docling
- semantic chunking
- BGE-M3
- Qdrant
- local reranker
- evidence-gating policy

**Outputs**
- ranked supporting chunks
- evidence decision
- citation metadata
- preview snippet metadata

---

## 6.9 `rules-engine`

This service is introduced to fully support Rules Library and Silent Review Mode.

**Responsibilities**
- load active rule sets for a session
- evaluate statement text against configured rules
- identify triggered rules
- attach rule metadata and severity
- support ordering/priority of rule sets
- distinguish rule-based findings from knowledge-based findings

**Inputs**
- live utterance text
- transcript span text
- manually selected text
- active rule sets for session

**Outputs**
- matched rules
- rule confidence / severity
- explanation text
- rule IDs and rule-set IDs
- suggestion to escalate to combined rules + RAG review if needed

---

## 6.10 `review-engine`

This service supports Silent Review Mode, manual verification, and correction-card generation.

**Responsibilities**
- combine rule-based findings, transcript context, and knowledge retrieval
- detect likely inconsistency
- create correction card payloads
- apply uncertainty wording policy
- suppress TTS when review mode is silent
- provide display-only results for manual verify

**Inputs**
- statement text or transcript span
- route context
- active rule sets
- recent transcript context
- optional retrieved evidence

**Outputs**
- correction cards
- evidence status
- explanation
- suggested correction
- source references
- origin badges such as `Rules`, `RAG`, `Transcript`, or `Rules + RAG`

---

## 6.11 `llm-engine`

**Responsibilities**
- generate casual chat responses
- generate grounded answers from retrieved evidence
- generate room-mode summaries and suggestions
- support token streaming
- support hard cancellation

**Serving strategy**
- TensorRT-LLM
- NVIDIA Llama 3.1 8B Instruct NVFP4/FP4
- local-only serving

**Modes**
- chat mode
- grounded RAG mode
- room summary mode
- suggestion mode
- manual verify explanation mode
- correction phrasing support mode

**Critical behavior**
- default spoken output should remain short
- long evidence detail should be shown in UI
- grounded mode must not invent support absent from evidence
- silent review workflows must not produce TTS

---

## 6.12 `tts-engine`

**Responsibilities**
- convert streamed text units into speech
- start quickly
- support immediate cancellation
- support fallback before utterance start

**Primary engine**
- Kyutai TTS

**Fallback**
- Kokoro
- optional CPU emergency fallback if needed

**Critical rule**
TTS fallback happens **per utterance**, never mid-utterance.

**Streaming behavior**
- accept first safe clause or sentence from LLM
- begin TTS while later clauses are still being generated
- stop instantly on interruption
- do nothing in Silent Review Mode

---

## 6.13 `data-layer`

**Responsibilities**
- persist sessions
- persist transcript segments
- persist transcript turns
- persist documents and chunks
- persist summaries
- persist corrections and review events
- persist notes and pinned findings
- persist rule sets and rule activation state
- persist audit logs
- persist metrics
- provide repository APIs to other services

**Backing stores**
- PostgreSQL
- Qdrant
- local filesystem

---

## 7. End-to-End Data Flows

## 7.1 Conversation Mode flow

```text
Mic audio
 -> audio-gateway
 -> vad-controller + stt-engine
 -> end_of_turn
 -> session-orchestrator
 -> query-router
    -> casual_chat -> llm-engine
    -> knowledge -> rag-pipeline -> llm-engine
 -> sentence handoff
 -> tts-engine
 -> audio-gateway
 -> browser playback
```

### Conversation output policy
- speech output allowed
- citations shown under grounded answers
- source chips rendered when evidence exists

---

## 7.2 Interruption flow

```text
User speech during assistant speech
 -> vad-controller detects barge_in
 -> session-orchestrator enters INTERRUPTED
 -> tts-engine stop
 -> llm-engine cancel
 -> audio-gateway flush output
 -> interrupted turn logged
 -> return to LISTENING
```

### Priority rule
This flow must bypass normal queue ordering.

---

## 7.3 Room Mode flow

```text
Continuous room audio
 -> audio-gateway
 -> stt-engine
 -> transcript_segments persistence
 -> rolling summary / topic extraction / action-item extraction
 -> suggestion generation
 -> no speech by default

If triggered:
 -> ROOM_TRIGGERED
 -> query-router
 -> optional rag-pipeline
 -> llm-engine
 -> tts-engine
 -> back to ROOM_PASSIVE
```

### Trigger types
- wake phrase
- permission phrase
- manual speak button
- hand-raise approval

---

## 7.4 Silent Review Mode flow

```text
Live or selected text
 -> rules-engine
 -> optional rag-pipeline
 -> review-engine
 -> correction card
 -> UI only
```

### Silent Review policy
- no TTS
- no autonomous speech
- correction card only
- evidence status required
- citations required when knowledge-backed

---

## 7.5 Manual Verify flow

```text
User selects text
 -> manual verify request
 -> rules-engine and/or rag-pipeline
 -> review-engine
 -> result card
 -> optional source preview
 -> optional save to notes
```

### Manual verify options
- check against rules
- check against knowledge
- check against both

---

## 7.6 Knowledge ingestion flow

```text
Upload file
 -> upload validation
 -> local file save
 -> Docling parse
 -> semantic chunking
 -> embeddings
 -> Qdrant storage
 -> PostgreSQL metadata mirror
 -> status update
```

---

## 7.7 Source Preview flow

```text
Grounded answer or correction
 -> citations with structured preview metadata
 -> source chip click
 -> backend fetch page/snippet metadata
 -> frontend opens source preview
 -> correct page shown
 -> exact or approximate chunk location highlighted
```

---

## 7.8 Notes and pinned findings flow

```text
Answer/correction/suggestion
 -> user saves to notes or pins finding
 -> data-layer persists note + linked citations
 -> session notes panel updates
 -> later reopen with evidence intact
```

---

## 8. State Machine

## 8.1 Primary states
- `IDLE`
- `LISTENING`
- `PROCESSING`
- `GENERATING`
- `SPEAKING`
- `INTERRUPTED`
- `ROOM_PASSIVE`
- `ROOM_TRIGGERED`

## 8.2 Secondary behavior flags
These are not full states, but modifiers attached to the session:
- `silent_review_enabled`
- `room_mode_enabled`
- `speech_output_allowed`
- `manual_verify_active`
- `rules_enabled`
- `source_preview_open`

## 8.3 Main transitions

| From | To | Trigger |
|---|---|---|
| IDLE | LISTENING | start conversation session |
| IDLE | ROOM_PASSIVE | start room session |
| LISTENING | PROCESSING | end_of_turn |
| PROCESSING | GENERATING | route resolved |
| GENERATING | SPEAKING | first audio ready |
| SPEAKING | LISTENING | response complete |
| SPEAKING | INTERRUPTED | barge_in / stop |
| GENERATING | INTERRUPTED | barge_in / stop |
| INTERRUPTED | LISTENING | flush complete |
| ROOM_PASSIVE | ROOM_TRIGGERED | wake / permission / manual trigger |
| ROOM_TRIGGERED | PROCESSING | query formed |
| SPEAKING | ROOM_PASSIVE | room response complete |

## 8.4 Review-mode policy
Silent Review Mode does not require a separate main state. It is implemented by:
- enabling `silent_review_enabled`,
- routing review outputs through `review-engine`,
- suppressing TTS,
- keeping results in the UI layer.

## 8.5 Priority rules
**Priority 1**
- barge_in
- stop
- mute

**Priority 2**
- mode switch
- end session
- room speak approval

**Priority 3**
- config change
- notes save
- non-critical preview actions

Priority 1 events must bypass queues and execute immediately.

---

## 9. Routing, Review, and Evidence Policy

## 9.1 Routing cascade
1. deterministic rules  
2. lightweight classifier  
3. LLM fallback only when uncertain

## 9.2 Evidence classes
- `grounded`
- `partial`
- `weak`
- `none`

## 9.3 Silent Review correction wording
- Grounded: “This statement appears incorrect based on the configured rules and indexed knowledge.”
- Partial: “This statement may be inconsistent with the configured rules or indexed knowledge.”
- Weak: “I found a possible inconsistency, but I do not have enough evidence to confirm it.”

## 9.4 Evidence origin badges
The UI must label source origin using badges such as:
- `Rules`
- `RAG`
- `Transcript`
- `Rules + RAG`

## 9.5 Source preview applicability
- required for grounded answers
- required for grounded corrections with knowledge support
- optional with caveat for partial evidence
- not required for unsupported findings

---

## 10. API Architecture

## 10.1 REST endpoints

### Sessions
- `POST /api/v1/sessions`
- `GET /api/v1/sessions`
- `GET /api/v1/sessions/{session_id}`
- `PATCH /api/v1/sessions/{session_id}`
- `DELETE /api/v1/sessions/{session_id}`
- `GET /api/v1/sessions/{session_id}/transcript`
- `GET /api/v1/sessions/{session_id}/summary`
- `POST /api/v1/sessions/{session_id}/export`

### Knowledge
- `POST /api/v1/knowledge/upload`
- `GET /api/v1/knowledge/documents`
- `GET /api/v1/knowledge/documents/{document_id}`
- `GET /api/v1/knowledge/documents/{document_id}/chunks`
- `DELETE /api/v1/knowledge/documents/{document_id}`
- `POST /api/v1/knowledge/documents/{document_id}/reindex`
- `POST /api/v1/knowledge/search`

### Rules library
- `POST /api/v1/rules/upload`
- `POST /api/v1/rules`
- `GET /api/v1/rules`
- `GET /api/v1/rules/{rule_set_id}`
- `PATCH /api/v1/rules/{rule_set_id}`
- `DELETE /api/v1/rules/{rule_set_id}`
- `POST /api/v1/sessions/{session_id}/rules/activate`
- `POST /api/v1/sessions/{session_id}/rules/deactivate`
- `PATCH /api/v1/sessions/{session_id}/rules/order`

### Review and verify
- `POST /api/v1/review/check`
- `POST /api/v1/review/verify`
- `POST /api/v1/review/corrections/{correction_id}/dismiss`
- `POST /api/v1/review/corrections/{correction_id}/mark_unhelpful`
- `POST /api/v1/review/corrections/{correction_id}/save_to_notes`

### Notes and findings
- `GET /api/v1/sessions/{session_id}/notes`
- `POST /api/v1/sessions/{session_id}/notes`
- `PATCH /api/v1/notes/{note_id}`
- `DELETE /api/v1/notes/{note_id}`
- `POST /api/v1/notes/{note_id}/pin`
- `POST /api/v1/notes/{note_id}/unpin`

### Source preview
- `GET /api/v1/source-preview/{document_id}/{chunk_index}`
- `POST /api/v1/source-preview/resolve`

### Config and health
- `GET /api/v1/config`
- `PATCH /api/v1/config`
- `GET /api/v1/health`
- `GET /api/v1/metrics/summary`
- `GET /api/v1/metrics/latency`

---

## 10.2 WebSocket `/ws/audio`

### Client -> server
- binary PCM mic frames
- `{ "type": "start", ... }`
- `{ "type": "stop" }`
- `{ "type": "interrupt" }`
- `{ "type": "mute" }`
- `{ "type": "unmute" }`
- `{ "type": "mode_switch", ... }`
- `{ "type": "manual_verify", ... }`
- `{ "type": "hand_raise_approve", ... }`
- `{ "type": "hand_raise_reject", ... }`

### Server -> client
- binary PCM TTS frames
- `state_change`
- `transcript_partial`
- `transcript_final`
- `response_start`
- `response_text`
- `response_citations`
- `response_complete`
- `interrupted`
- `suggestion`
- `correction_card`
- `source_preview_ready`
- `latency_report`
- `error`

---

## 11. Storage Architecture

## 11.1 PostgreSQL schema overview

### `sessions`
Tracks session lifecycle, mode, summary, and config.

### `transcript_segments`
Stores low-level streaming transcript units before merge.

Suggested fields:
- `id`
- `session_id`
- `segment_index`
- `speaker_role`
- `text`
- `timestamp_start`
- `timestamp_end`
- `is_final`
- `confidence`
- `created_at`

### `transcript_turns`
Stores merged user-facing turns.

Suggested fields:
- `id`
- `session_id`
- `turn_index`
- `role`
- `content`
- `route`
- `was_interrupted`
- `confidence`
- `evidence_used`
- `evidence_decision`
- `citations`
- `created_at`

### `documents`
Stores uploaded file metadata and ingestion state.

### `document_chunks`
Stores chunk mirror metadata for admin inspection and page-aware preview.

Suggested fields:
- `id`
- `document_id`
- `chunk_index`
- `text`
- `page_number`
- `section_title`
- `char_start`
- `char_end`
- `snippet`
- `page_anchor`
- `bbox`
- `token_count`
- `qdrant_point_id`
- `created_at`

### `session_summaries`
Stores rolling summaries, final summaries, topics, action items.

### `rule_sets`
Stores rule-set metadata.

Suggested fields:
- `id`
- `name`
- `description`
- `version`
- `source_type`
- `file_path`
- `created_at`
- `updated_at`
- `is_active_global`

### `rules`
Stores individual rules belonging to rule sets.

Suggested fields:
- `id`
- `rule_set_id`
- `rule_key`
- `title`
- `body`
- `severity`
- `priority`
- `created_at`

### `session_rule_sets`
Stores per-session rule activation and ordering.

Suggested fields:
- `id`
- `session_id`
- `rule_set_id`
- `priority_order`
- `is_enabled`
- `created_at`

### `corrections`
Stores generated correction cards and their status.

Suggested fields:
- `id`
- `session_id`
- `source_turn_id`
- `mode`
- `flagged_text`
- `suggested_text`
- `reason`
- `evidence_decision`
- `origin_badges`
- `citations`
- `confidence`
- `status`
- `created_at`

### `notes`
Stores saved notes and pinned findings.

Suggested fields:
- `id`
- `session_id`
- `note_type`
- `title`
- `content`
- `linked_citations`
- `linked_correction_id`
- `is_pinned`
- `created_at`
- `updated_at`

### `latency_metrics`
Stores stage-level timings.

### `audit_log`
Stores destructive or security-sensitive actions.

Suggested fields:
- `id`
- `actor`
- `action`
- `target_type`
- `target_id`
- `details`
- `created_at`

### `app_config`
Stores thresholds, feature toggles, wake phrase, speech style, and similar settings.

---

## 11.2 Qdrant collection

Primary collection: `knowledge_chunks`

Payload fields:
- `document_id`
- `document_name`
- `chunk_index`
- `text`
- `page_number`
- `section_title`
- `snippet`
- `char_start`
- `char_end`
- `page_anchor`
- `bbox`
- `token_count`

Vector strategy:
- dense vector
- sparse vector
- hybrid retrieval

---

## 11.3 Local filesystem layout

Use local paths such as:
- `/data/documents/`
- `/data/rules/`
- `/data/exports/`
- `/data/audio_cache/`
- `/data/logs/`

---

## 12. Source Preview and Evidence Trace Design

## 12.1 Required metadata preservation
Each chunk should preserve, when available:
- document ID
- document name
- page number
- section title
- chunk index
- snippet
- char start/end
- page anchor
- page bounding box or approximate location metadata

## 12.2 Preview behavior
When the user clicks a source chip:
1. load the original page
2. navigate to the correct page
3. highlight the exact or approximate chunk location
4. show the snippet in a side panel
5. allow navigation across multiple citations

## 12.3 Fallback mode
If exact positional metadata is absent:
- open the correct page
- highlight approximate text span
- show snippet clearly in side panel

---

## 13. Rules Library and Review Design

## 13.1 Rules Library
Supports:
- uploading or creating rule sets
- inspecting rule sets
- enabling/disabling rule sets per session
- ordering rule-set priority
- identifying which rule triggered a correction

## 13.2 Silent Review
Supports:
- live speech review
- transcript review
- selected-text review
- display-only correction cards
- uncertainty wording
- citations when knowledge-backed

## 13.3 Manual Verify
Supports:
- verify against rules
- verify against knowledge
- verify against both
- display-only result cards
- save to notes
- open source preview where relevant

## 13.4 Correction feedback
Each correction card should support:
- dismiss
- mark unhelpful
- save to notes
- pin finding
- open source preview

---

## 14. Security Architecture

## 14.1 Required controls
- local authentication or session control
- conservative CORS policy
- optional CSRF protections depending on auth design
- upload file type allowlist
- upload size limits
- upload path sanitization
- transcript export permission checks
- rate limiting on upload/search/review endpoints
- audit logs for destructive actions

## 14.2 Destructive actions to audit
- delete document
- reindex document
- delete session
- export transcript
- delete rule set
- activate/deactivate session rule set

## 14.3 Local-only security principle
Even though Volta is local-first, file operations, rule operations, exports, and destructive admin actions must still be treated as security-sensitive.

---

## 15. Operations and Reliability

## 15.1 Startup order
1. PostgreSQL
2. Qdrant
3. STT service
4. TTS service
5. LLM service
6. backend API
7. frontend

## 15.2 Health dependency rules
- backend is unhealthy if PostgreSQL or Qdrant is unavailable
- voice path is degraded if STT or TTS is unavailable
- knowledge path is degraded if embedder or reranker is unavailable
- review path is degraded if rules-engine or review-engine is unavailable
- health endpoints must distinguish unavailable from degraded states

## 15.3 Restart policy
- AI worker containers restart automatically
- session metadata persists through worker restarts
- in-flight turns are marked interrupted or failed
- active sessions are not silently discarded
- degraded service state should be visible to the UI

## 15.4 Concurrency policy
- optimize for single-user reliability first
- validate 2–3 sessions only after single-session stability
- stable interruption behavior is more important than throughput

## 15.5 Fallback policy
- STT fallback is for offline retry, not live dual-primary
- TTS fallback occurs before utterance start, never mid-utterance
- silent review fallback must preserve display-only behavior
- degraded services must surface in health, metrics, and admin UI

---

## 16. Latency and Performance Framing

All latency numbers are **engineering targets, not guaranteed commitments**.

Measured production truth must come from recorded metrics.

Track at minimum:
- end-of-turn latency
- STT finalize latency
- router latency
- retrieval latency
- rerank latency
- rules evaluation latency
- review generation latency
- LLM first-token latency
- TTS first-audio latency
- end-to-end response latency
- interruption latency
- source-preview load latency

Performance priority order:
1. interruption responsiveness
2. fast speech start
3. stable grounding
4. review-mode clarity
5. source preview responsiveness
6. longer-form answer richness

---

## 17. UI Architecture Requirements

## 17.1 Conversation screen
Must show:
- partial transcript
- final turns
- assistant response stream
- state indicator
- source chips
- interrupt control
- session controls

## 17.2 Room screen
Must show:
- passive listening status
- rolling transcript
- rolling summary
- action items
- suggestion queue
- trigger-to-speak control
- hand-raise approval flow

## 17.3 Knowledge Base screen
Must show:
- upload
- ingestion progress
- document list
- status
- reindex
- delete
- preview access

## 17.4 Sessions screen
Must show:
- sessions list
- summaries
- transcript search
- exports
- rename/delete controls

## 17.5 Settings screen
Must show:
- wake phrase
- response style
- thresholds
- device settings
- service status
- admin controls

## 17.6 Silent Review panel
Must show:
- flagged statement
- reason
- suggested correction
- evidence status
- origin badges
- citations
- confidence
- dismiss control
- expand details

## 17.7 Source Preview panel
Must show:
- document name
- page number
- section title
- page preview
- snippet
- highlighted chunk location
- citation navigation

## 17.8 Rules Library panel
Must show:
- rule sets
- active rule sets
- rule details
- version
- ordering
- enable/disable controls

## 17.9 Notes and pinned findings panel
Must show:
- pinned findings
- saved corrections
- linked citations
- action items
- note search
- unpin/remove controls

---

## 18. Deployment on DGX Spark

Recommended services:
- `frontend`
- `backend-api`
- `postgres`
- `qdrant`
- `stt-service`
- `tts-service`
- `llm-service`
- `embedder-service`
- `reranker-service`
- optional `rules-loader` if separated

### Resource guidance
Keep all critical services resident locally so the voice loop does not incur load-time delays:
- STT warm
- LLM warm
- TTS warm
- embedder and reranker available for knowledge path
- PDF/page preview service available for source inspection

---

## 19. Suggested Repository Structure

```text
volta/
├── docker-compose.yml
├── .env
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
    ├── test_orchestrator.py
    ├── test_interruption.py
    ├── test_routing.py
    ├── test_rag.py
    ├── test_review.py
    ├── test_source_preview.py
    ├── test_rules_engine.py
    └── test_notes.py
```

---

## 20. Phased Build Order

## Phase 1 — Core voice loop
Build:
- frontend mic/speaker
- websocket audio path
- audio-gateway
- vad-controller
- stt-engine
- orchestrator
- one LLM
- one TTS
- interruption support

## Phase 2 — Persistence and routing
Build:
- sessions
- transcript_segments
- transcript_turns
- metrics
- 3-tier router
- history UI

## Phase 3 — Knowledge and evidence
Build:
- file upload
- Docling parse
- chunking
- embeddings
- Qdrant retrieval
- reranking
- evidence gating
- citations UI
- source chips

## Phase 4 — Source Preview
Build:
- page-aware metadata
- source preview API
- page preview UI
- exact/approximate highlighting
- citation navigation

## Phase 5 — Room Mode
Build:
- room passive mode
- rolling summaries
- action items
- suggestion queue
- hand-raise approval flow
- silence enforcement

## Phase 6 — Silent Review and rules
Build:
- rules library
- rules engine
- review engine
- correction cards
- manual verify
- origin badges
- correction feedback

## Phase 7 — Notes and hardening
Build:
- pinned findings
- notes
- audit logs
- auth
- rate limits
- restart behavior
- acceptance test suite

---

## 21. Acceptance Alignment

This architecture is acceptable for MVP only if it supports all requirements-level acceptance criteria, including:
- end-to-end local conversation mode
- reliable interruption
- room mode silent unless triggered
- grounded answers with evidence
- weak evidence leads to uncertainty rather than hallucination
- full local document lifecycle
- searchable/exportable transcripts
- transcript segments plus merged turns persisted
- silent review display-only corrections
- source-preview support for grounded evidence
- session-level rules activation
- manual verify without forced speech
- correction feedback and pinned findings
- no runtime internet dependency

---

## 22. Final Architecture Statement

Volta Architecture v3 is a fully local, single-node, streaming-first voice RAG architecture built around:
- FastAPI + WebSockets for control and audio streaming,
- a custom session orchestrator as the state-machine core,
- NVIDIA streaming STT,
- TensorRT-LLM with NVIDIA Llama 3.1 8B Instruct NVFP4/FP4 for the primary assistant model,
- streaming TTS with per-utterance fallback,
- evidence-gated local RAG,
- rules-driven silent review and manual verification,
- page-aware source preview and evidence trace,
- notes and pinned findings,
- explicit operations and security controls,
- and silent-by-default room participation.

It is designed to feel fast and premium while remaining grounded, inspectable, debuggable, and production-safe.
