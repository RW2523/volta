# Volta Requirements v3
## Final Product Features and Functionality
**Version:** 3.0  
**Status:** Final consolidated MVP requirements baseline  
**Target Platform:** NVIDIA DGX Spark  
**Runtime Constraint:** Fully local at runtime, with no internet dependency

---

## 1. Product Definition

Volta is a fully local, low-latency, voice-first conversational assistant with retrieval-augmented generation (RAG), continuous transcript capture, display-only review workflows, and permission-based room participation.

The product must feel like a premium real-time voice assistant while remaining grounded, controllable, offline-capable, and production-safe.

At runtime, Volta must:
- capture microphone audio locally,
- transcribe locally,
- reason locally,
- retrieve from local knowledge,
- synthesize speech locally,
- store documents, transcripts, summaries, corrections, and session history locally,
- operate without calling any external API or hosted service.

Volta is not a generic chatbot page. It is a real-time conversation system with grounded evidence inspection and display-only correction workflows.

---

## 2. Product Goals

### 2.1 Primary goals
1. Make voice interaction feel immediate, fluid, and natural.
2. Preserve user control at all times, especially interruption control.
3. Answer from local documents when knowledge is requested.
4. Keep all inference, storage, and processing local.
5. Support display-only review and correction without forcing speech output.
6. Deliver a production-safe MVP before adding advanced autonomy.

### 2.2 Experience goals
1. The system should feel close to a full-duplex assistant even though it is implemented as a controlled streaming pipeline.
2. The assistant should begin speaking quickly once the user's turn is complete.
3. The assistant should stop speaking immediately when interrupted.
4. The assistant should sound concise and useful rather than verbose.
5. Grounded answers should be easy to inspect through visible sources and page-aware preview.
6. Correction workflows should be precise, non-intrusive, and easy to dismiss or save.

### 2.3 Non-goals for MVP
- autonomous unsolicited speaking in discussions,
- cloud sync,
- mobile-first deployment,
- multi-agent orchestration,
- GraphRAG,
- multilingual optimization,
- social voice personas as a primary goal,
- distributed multi-node serving,
- large-scale concurrent multi-user optimization.

---

## 3. Primary User Scenarios

### 3.1 Real-time conversation
A user speaks naturally, the assistant listens, decides whether the utterance is conversational or knowledge-seeking, and replies in speech.

### 3.2 Passive room listening
A user lets the assistant listen to an ongoing discussion. The assistant stores transcripts, summaries, topics, action items, and suggestions, but remains silent unless explicitly invited to speak.

### 3.3 Grounded knowledge assistance
A user uploads documents and asks questions about them. The assistant retrieves evidence locally and answers with visible citations.

### 3.4 Session review
A user reviews past conversations, transcripts, summaries, corrections, notes, and exports.

### 3.5 Silent review and correction
A user enables Silent Review Mode while speaking, reviewing a transcript, or examining selected text. The assistant does not speak. Instead, it analyzes statements against configured rules and indexed local knowledge and shows display-only correction cards when it detects a likely inconsistency.

### 3.6 Evidence inspection and source preview
A user reviews a grounded answer and opens the supporting evidence. The system shows source chips beneath the response and allows the user to preview the original page and the location from which each supporting chunk was taken.

### 3.7 Manual verification
A user manually selects a statement, transcript span, or text block and asks Volta to verify it against rules, indexed knowledge, or both.

### 3.8 Rules-driven review
A user enables one or more rule sets for a session so Volta can compare live or saved statements against configured rules, policies, or procedures.

---

## 4. Core Product Modes

## 4.1 Conversation Mode

Conversation Mode is the primary interactive mode.

### Required behavior
- Always-on listening while the session is active
- Real-time partial transcript display
- End-of-turn detection
- Fast reply start after turn completion
- Spoken response output
- Immediate interruption handling
- Local transcript persistence
- Route distinction between casual chat and knowledge-backed response

### Reply rules
- Default spoken replies should be short: typically 1 to 3 sentences
- If a longer explanation is needed, the assistant should speak a short summary first and show full detail in the UI
- The assistant must not read long citations aloud unless the user asks

### Full-duplex feel requirement
Conversation Mode should feel highly responsive by:
- keeping STT streaming while the user speaks,
- starting response generation as soon as the turn ends,
- starting TTS from the earliest safe partial response,
- allowing interruption at any moment,
- minimizing dead air between user turn end and assistant speech start.

---

## 4.2 Room Mode

Room Mode is the passive listening and structured memory mode.

### Required behavior
- Continuous transcript capture while active
- Rolling transcript storage
- Rolling summary generation
- Topic extraction
- Action-item extraction
- Suggestion generation from transcript context or local knowledge
- Silent-by-default behavior
- Speak only after explicit trigger

### Allowed triggers to speak
- Wake phrase
- Permission phrase such as “now you can speak”
- Manual speak button
- Explicit UI approval of a suggestion
- Hand-raise style approval flow that surfaces an alert and requires user confirmation before speech

### Hard rule
In MVP, room-mode suggestions must never auto-speak.

### Room-mode outputs
- Live transcript
- Rolling summary
- Topic list
- Action items
- Suggestion queue
- Confidence indicator for suggestions
- Optional knowledge-backed suggestion references

---

## 4.3 Knowledge Mode

Knowledge Mode manages local documents and grounded answers.

### Supported input types for MVP
- PDF
- DOCX
- TXT
- Markdown
- PPTX

### Required behavior
- Local file upload
- Local parsing
- Local chunking
- Local embedding
- Local indexing
- Local retrieval
- Local reranking
- Evidence-gated answer generation
- Citation display in the UI
- Explicit uncertainty when evidence is weak

### Grounding rules
- The assistant must not imply document support when evidence is weak or absent
- The assistant must distinguish between conversational knowledge and document-backed knowledge
- The assistant must display the source of grounded answers in the UI

---

## 4.4 Silent Review Mode

Silent Review Mode is a display-only analysis mode.

### Required behavior
- The assistant must not generate spoken output while this mode is active
- The assistant may analyze live speech, transcript text, or manually selected text
- The assistant may compare statements against:
  - configured rules,
  - indexed RAG knowledge,
  - recent transcript context
- When a likely inconsistency is detected, the assistant must show an on-screen correction card
- The assistant must display citations whenever the correction is grounded in indexed knowledge
- The assistant must use uncertainty language when evidence is partial or weak

### Output policy
Silent Review Mode is display-only.  
No TTS output is allowed in this mode.

### Correction behavior
The assistant should:
- highlight the flagged statement
- explain why it was flagged
- show a suggested correction
- show evidence status
- show citations when available
- show confidence level

### Evidence wording rules
- **Grounded:** “This statement appears incorrect based on the configured rules and indexed knowledge.”
- **Partial:** “This statement may be inconsistent with the configured rules or indexed knowledge.”
- **Weak:** “I found a possible inconsistency, but I do not have enough evidence to confirm it.”

### Hard rule
Silent Review Mode must never present a correction as certain unless the evidence decision is grounded.

---

## 5. Functional Feature Requirements

## 5.1 Voice interaction features

### Must-have
- Microphone input
- Speaker output
- Live speech-to-text
- Live text-to-speech
- Interrupt / stop speaking
- Mute / unmute
- Wake phrase or permission phrase
- Listening / thinking / speaking state indicators
- Manual interrupt button
- Manual mode switching

### Nice-to-have later
- Voice selection
- Speaking rate adjustment
- Persona presets
- Alternate wake phrase profiles

---

## 5.2 Transcript features

### Must-have
- Partial transcript streaming
- Final transcript persistence
- Timestamped entries
- User and assistant turn logging
- Searchable transcript history
- Exportable transcripts
- Room-mode transcript accumulation
- Rolling summaries

### Required transcript levels
The system must maintain:
1. **streaming segments** for low-level transcript capture, and
2. **merged turns** for clean conversational history.

This separation is required for debugging, room mode, replay, and later transcript reprocessing.

---

## 5.3 Knowledge base features

### Must-have
- Upload files
- View ingestion status
- View indexed document list
- View document metadata
- Reindex a document
- Delete a document
- Search indexed knowledge
- View retrieved source snippets
- View citations for grounded answers

### Document management requirements
- File uploads must be validated
- Unsupported formats must be rejected with a clear message
- Failed ingestion must show a clear error state
- Delete must remove both index entries and metadata records

### Additional evidence inspection requirements
- Show source chips beneath grounded responses
- Show document name for each supporting source
- Show page number for each supporting source when available
- Show section title when available
- Allow the user to open a source preview
- Allow the user to jump to the relevant page
- Show the exact or approximate location of the supporting chunk on the page
- Show the supporting text snippet used by retrieval
- Support multiple source chips per response when the answer is based on multiple chunks

---

## 5.4 Session and history features

### Must-have
- Start a session
- Rename a session
- End a session
- View session history
- View summaries
- Search transcripts
- Export transcripts
- Local-only persistence

### Later
- Cross-session memory
- Speaker identity profiles
- User preference memory

---

## 5.5 Room-mode suggestion features

### Must-have
- Suggestion queue
- Suggestion categories
- Suggestion confidence
- Suggestion timestamps
- Non-intrusive UI display
- Optional approval before speaking

### Initial suggestion categories
- fact check
- contradiction
- relevant knowledge
- action reminder
- follow-up question

---

## 5.6 Settings and controls

### Must-have settings
- Wake phrase
- Speech style (concise, normal, detailed)
- Response policy (chat-first, RAG-first, grounded-only)
- Silence threshold
- STT chunk setting
- Auto suggestions on/off
- Mic device selection
- Speaker device selection

### Admin controls
- View service health
- View ingestion status
- View latency metrics
- Reindex documents
- Delete sessions
- Delete documents

---

## 5.7 Silent review and correction features

### Must-have
- Silent display-only response mode
- Statement flagging
- Suggested correction card
- Evidence status label
- Citation display
- Confidence indicator
- Timestamped correction events
- Manual dismiss action
- Optional manual “show full reasoning” action in the UI

### Initial correction categories
- rules violation
- factual inconsistency
- contradiction with indexed knowledge
- unsupported claim
- possible misinterpretation

---

## 5.8 Source Preview and Evidence Trace

### Must-have
- Source chips beneath grounded responses
- Page-aware citations
- Previewable source evidence
- Chunk-to-page linking
- Section-aware source labels when available
- Highlighted source location in preview
- Snippet preview for supporting chunk text
- Support for multiple citations per answer

### Source chip contents
Each source chip should include:
- document name
- page number
- section title if available
- short snippet or label
- confidence or relevance indicator if shown in the UI

### Preview behavior
When a user clicks a source chip, the system should:
- open the source preview panel
- load the original page
- navigate to the correct page
- highlight the exact or approximate region where the chunk came from
- show the matching snippet alongside the page preview

### Fallback behavior
If exact positional coordinates are unavailable, the system should:
- open the correct page
- highlight the retrieved text span approximately
- still show the chunk snippet clearly in the side panel

---

## 5.9 Rules Library and Policy Management

### Must-have
- Upload or create rule/policy documents
- Create named rule sets
- Enable or disable rule sets per session
- Assign rule priority or ordering
- Show which rule triggered a correction when applicable
- Distinguish rule-based findings from RAG-based findings

### Rule-set requirements
- A session may use zero, one, or multiple active rule sets
- Rule sets must be local-only
- Rule sets must be inspectable in the UI
- Rule version and activation state must be persisted

---

## 5.10 Manual Verify / Recheck Actions

### Must-have
- Verify selected statement
- Verify selected transcript span
- Check against rules
- Check against knowledge
- Check against both rules and knowledge
- Return display-only results with evidence status
- Support use from conversation history, room transcript, and source preview panels

---

## 5.11 Correction feedback and pinned notes

### Must-have
- Accept correction action
- Dismiss correction action
- Mark as incorrect / unhelpful action
- Save to notes action
- Pin important finding to session notes
- View pinned notes per session

### Notes requirements
- Notes must be local-only
- Notes may include linked citations
- Notes may include correction cards, grounded answers, and action items
- Pinned items must be searchable within the session

---

## 5.12 Evidence origin badges

### Must-have
The UI should label the origin of a displayed result using badges such as:
- `Rules`
- `RAG`
- `Transcript`
- `Rules + RAG`

This helps the user understand why the system flagged or answered something.

---

## 6. Product Behavior Rules

1. The user must be able to interrupt the assistant at any time.
2. The assistant must stop speaking immediately when interrupted.
3. The assistant must prefer short spoken replies.
4. The assistant must not run retrieval for every user turn.
5. The system must distinguish between chat, knowledge, control, and transcript-only inputs.
6. Weak evidence must produce uncertainty, not hallucination.
7. In room mode, the assistant must stay silent unless explicitly triggered.
8. The UI must show whether the response came from chat, retrieval, transcript analysis, rules analysis, or a combined source.
9. Suggestions in room mode must not become autonomous speech in MVP.
10. All runtime-critical paths must work without internet access.
11. TTS fallback must happen per utterance, never mid-utterance.
12. Any interrupted assistant turn must be logged as interrupted.
13. The system must preserve control responsiveness over long-form answer richness.
14. In Silent Review Mode, the assistant must not speak.
15. Silent Review Mode corrections must be shown only in the UI.
16. The assistant must not use absolute “wrong” language unless the evidence decision is grounded.
17. Silent Review Mode must preserve the same uncertainty policy as the main RAG system.
18. Silent Review Mode should be treated as an output mode, not as a separate retrieval system.
19. Grounded responses must display source chips beneath the answer.
20. Source chips must link to the supporting document page when page metadata is available.
21. Source preview must highlight the exact or approximate chunk location whenever possible.
22. If exact location metadata is unavailable, the system must still open the correct page and show the supporting snippet.
23. Source preview is required only for grounded or partial-evidence responses, not for unsupported answers.
24. Rules-based corrections must clearly identify when a configured rule set influenced the finding.
25. Manual verify actions must never force spoken output unless the current mode explicitly allows speech.
26. Pinned findings and notes must preserve their evidence links when saved.

---

## 7. Routing and Response Policy Requirements

The system must not send every utterance through the full LLM routing path.

### 7.1 MVP routing cascade
1. **Deterministic rules** for obvious commands and mode controls  
   Examples: stop, mute, unmute, enter room mode, exit room mode, wake phrase, permission phrase

2. **Lightweight classifier** for distinguishing:
   - casual chat
   - knowledge question
   - transcript note
   - ambiguous command-like input

3. **LLM fallback only when uncertain**

### 7.2 Final route types
- `casual_chat`
- `knowledge`
- `command`
- `room_control`
- `transcript_note`

This routing policy is required for latency control and production efficiency.

### 7.3 Silent Review Mode routing note
Silent Review Mode does not require a separate route type.  
It is an output policy layered on top of existing routes and evidence decisions.

The system may use:
- transcript analysis,
- rule comparison,
- and knowledge retrieval

but the final output must remain display-only while Silent Review Mode is active.

---

## 8. RAG and Grounding Requirements

### 8.1 Retrieval requirements
- Use local retrieval only
- Retrieve only when the route indicates a knowledge-backed need
- Support citation display
- Support evidence scoring
- Support reranking before final answer generation

### 8.2 Evidence policy
The system must classify retrieval quality into:
- grounded
- partial
- weak
- none

### 8.3 Response behavior by evidence
- **grounded:** answer normally with citations
- **partial:** answer with caveat and citations
- **weak:** explain low confidence and avoid asserting unsupported facts
- **none:** state that the local knowledge base does not contain enough information

### 8.4 Evidence trace requirements
The RAG pipeline must preserve enough metadata to support source preview.

Each retrieved chunk should retain, when available:
- document id
- document name
- page number
- section title
- chunk index
- character start and end
- preview snippet
- page-level anchor or location metadata

### 8.5 Source preview policy
- Grounded answers must expose evidence trace in the UI
- Partial-evidence answers should expose evidence trace with a caveat
- Weak-evidence answers may show retrieved chunks for review, but must not present them as confirmed support

---

## 9. Privacy, Security, and Locality Requirements

## 9.1 Locality
At runtime, the following must remain local:
- microphone audio
- synthesized speech audio
- transcripts
- documents
- embeddings
- vector index
- session history
- summaries
- corrections
- notes
- rules and rule sets
- settings
- metrics

## 9.2 Security controls
MVP must include:
- local authentication or session control
- conservative CORS policy
- file type allowlist
- file size limits
- upload path sanitization
- transcript export permission checks
- rate limiting for upload and search endpoints
- local audit logging for destructive actions

### 9.3 Destructive actions requiring audit logs
- delete document
- reindex document
- delete session
- export transcript
- delete rule set
- change session-level rule activation

---

## 10. Reliability and Operations Requirements

## 10.1 Health and startup requirements
Startup order must be explicitly defined and enforced:
1. PostgreSQL
2. Qdrant
3. STT service
4. TTS service
5. LLM service
6. Backend API
7. Frontend

## 10.2 Health dependency rules
- The backend is unhealthy if PostgreSQL or Qdrant is unavailable
- The voice path is degraded if STT or TTS is unavailable
- The knowledge path is degraded if embedder or reranker is unavailable
- Health endpoints must reflect degraded vs unavailable states

## 10.3 Restart policy
- AI worker services must restart automatically on failure
- Session metadata must be preserved across worker restarts
- In-flight interrupted turns must be marked clearly
- Failure must not silently discard an active session

## 10.4 Concurrency policy
- MVP must be optimized for single-user reliability first
- Small concurrency can be tested later
- The design must prioritize consistent latency and stable interruption handling over concurrent scale

---

## 11. Non-Functional Requirements

## 11.1 Latency goals
These are **engineering targets, not guaranteed commitments**. Production truth must come from measured metrics.

### Desired experience targets
- Conversational replies should feel instant
- First spoken response should usually begin in under 1 second
- Grounded RAG responses should usually begin around 1 second or slightly above
- Interrupt-to-silence should feel immediate
- Silent Review Mode should show display-only results quickly enough to feel interactive

## 11.2 Quality requirements
- Spoken responses should sound natural and stable
- The system should favor responsiveness over overly long spoken output
- Retrieved answers should remain grounded
- Fallback behavior should preserve coherence
- Review-mode corrections should be precise and non-alarmist

## 11.3 Observability
The system must record metrics for:
- end-of-turn latency
- STT finalize latency
- routing latency
- retrieval latency
- rerank latency
- LLM first-token latency
- TTS first-audio latency
- end-to-end response latency
- interruption latency
- silent-review analysis latency
- source-preview load latency

---

## 12. UI Requirements

## 12.1 Conversation screen
Must show:
- live partial transcript
- final turns
- listening / processing / speaking indicator
- assistant reply stream
- citation panel
- interrupt control
- session controls

## 12.2 Room screen
Must show:
- passive listening status
- rolling transcript
- rolling summary
- suggestion queue
- trigger-to-speak control
- room status indicator

## 12.3 Knowledge Base screen
Must show:
- file upload
- ingestion progress
- document list
- document status
- source preview
- reindex control
- delete control

## 12.4 Sessions screen
Must show:
- session list
- summaries
- transcript search
- export action
- session rename/delete controls

## 12.5 Settings screen
Must show:
- wake phrase settings
- response style settings
- threshold settings
- device settings
- service status
- admin controls

## 12.6 Silent Review panel
Must show:
- flagged statement
- correction status
- suggested corrected statement
- reason for flag
- evidence status
- citations
- confidence level
- dismiss control
- optional expand-for-details control

## 12.7 Source preview panel
Must show:
- source chips beneath the answer
- document name
- page number
- section title if available
- supporting snippet
- original page preview
- highlighted chunk location
- next/previous source navigation if multiple citations exist

## 12.8 Rules library panel
Must show:
- available rule sets
- active rule sets for the current session
- rule-set details
- rule version
- enable / disable control
- priority or ordering controls

## 12.9 Notes and pinned findings panel
Must show:
- pinned findings
- saved corrections
- linked citations
- action items
- search within notes
- remove / unpin controls

---

## 13. MVP Scope

### Included in MVP
1. Conversation Mode
2. Room Mode with permission-to-speak only
3. Local document ingestion
4. Grounded RAG with citations
5. Live transcript display
6. Transcript segments and merged turns
7. Local session history
8. Hard interruption support
9. Wake phrase / permission phrase
10. Rolling summaries
11. Suggestion queue
12. Admin views for files, sessions, and health
13. Local settings for behavior and thresholds
14. Fully local runtime without internet dependency
15. Silent Review Mode with display-only correction cards
16. Source Preview and Evidence Trace
17. Rules Library / Policy Management
18. Manual Verify / Recheck Actions
19. Correction Feedback controls
20. Pinned Notes / Findings

### Excluded from MVP
1. Autonomous unsolicited speaking
2. Hosted inference
3. GraphRAG
4. Multi-agent systems
5. Mobile app
6. Multilingual tuning
7. Perfect speaker diarization
8. Long-term memory graph
9. Distributed multi-node serving
10. Large-scale concurrency optimization

---

## 14. Acceptance Criteria

Volta MVP is acceptable only if all of the following are true:

1. Conversation Mode works end-to-end locally
2. Interruption works reliably and quickly
3. Room Mode remains silent unless explicitly triggered
4. Grounded answers show usable evidence in the UI
5. Weak evidence produces uncertainty instead of hallucination
6. Uploaded documents can be indexed, searched, reindexed, and deleted
7. Transcripts are saved, searchable, and exportable
8. Transcript segments and merged turns are both persisted
9. Core admin and settings controls function locally
10. All core product flows work without internet at runtime
11. Silent Review Mode shows display-only corrections without speaking
12. Silent Review Mode uses grounded, partial, and weak evidence language correctly
13. Silent Review Mode displays citations when correction is knowledge-backed
14. Grounded answers display source chips beneath the response
15. Clicking a source chip opens the correct document page preview
16. The preview shows the exact or approximate chunk location used as evidence
17. Rule sets can be activated per session and influence review behavior
18. Manual verify actions return results without forcing speech
19. Corrections can be dismissed, marked unhelpful, or saved to notes
20. Pinned findings preserve their linked evidence

---

## 15. Release-Gating Test Scenarios

1. User starts a conversation and receives a spoken response
2. User interrupts mid-sentence and audio stops quickly
3. User asks a casual question and retrieval is not triggered
4. User asks a document question and grounded citations appear
5. User asks for unavailable knowledge and receives uncertainty
6. Room mode records transcript for an extended period without auto-speaking
7. Wake phrase or permission phrase triggers room-mode response
8. Upload, reindex, and delete all work for a supported document
9. Session history is visible after restart
10. Transcript export succeeds locally
11. TTS primary failure falls back before utterance start, not mid-utterance
12. Health endpoints correctly show degraded services
13. Silent Review Mode flags a statement and shows a display-only correction card
14. Silent Review Mode stays silent even when a correction is generated
15. Clicking a source chip opens the correct page preview
16. Source preview still works in approximate mode when exact positional metadata is missing
17. Manual Verify checks a selected statement against rules and knowledge
18. Activating a rule set changes review results for the same statement when appropriate
19. A correction can be pinned to notes and later reopened with its evidence intact
20. Room-mode hand-raise approval flow requires user confirmation before speech

---

## 16. Final Product Statement

Volta MVP is a **fully local, production-minded, voice-first conversational assistant** that combines:
- fast speech interaction,
- strict interruption control,
- grounded local document answers,
- continuous transcript intelligence,
- display-only review and correction workflows,
- inspectable source evidence,
- session-level rules and policy enforcement,
- and permission-based room participation.

It should feel responsive and premium, but remain safe, grounded, inspectable, and fully user-controlled.
