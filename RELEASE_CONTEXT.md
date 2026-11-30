# Current-release section context (optional)

Add `"release_context": true` to the existing retrieval manifest's
`search` object **only** when the task asks for direct evidence in the
explicitly reviewed document edition, rather than historical comparison.

The local search inspects visible heading ancestry inside the same pinned
`mainContent` capture used to reconstruct sections. Explicit product release
headings (for example, “What's New in StageNow 5.21”) are marked as current
release candidates when the title agrees with the reviewed edition. Sections
under Version History or Release History, or explicitly marked for another
release, and parent sections containing those descendants are placed in a
separate context-only lane. An unclassified section is still merely a
candidate, not a verified current-version fact.

The context-only lane retains section identities, heading ancestry, lexical
scores and omissions; its excerpts do not enter the selectable ranking.
Selection verification recomputes the same search mode and rejects stale
traces or contextual-only selections. Both original and operation-expanded
search use the same mode. The offline review view identifies contextual
matches and explicitly marks selectable claims as unverified applicability.

Omit the opt-in, or set it to false, to retain the legacy search and trace
behavior. Historical questions require explicit review using their own
scope, not this current-release filter. Versions in ordinary platform
references are not treated as document-release declarations. Recognized release-marker forms (including bare release headings in the reviewed product scope and an optional trailing colon) are bounded; unknown forms may remain eligible for review. Heading
semantics are a structural heuristic; source authenticity, complete
coverage, applicability, and independently reviewed judgments are
unverified. No network, new model request, device test, or approval.

## Development case

An actual Chrome observation of the StageNow 5.21 About page showed a current
release section about MX 15.2, and a nested StageNow 5.18 history section about
MX 15.0. The two statements describe different Android prerequisite
thresholds. An offline reconstructed fragment using the two observed
headings and paragraphs was ranked by the existing retrieval workflow.
The original search ranked the mixed page-level heading first and the
older release second; opt-in mode selected the current-release section and
retained three contextual identities. With the explicit caller-reviewed
minimum rule and reported Android 13, the existing typed prerequisite
gate returned `DOCUMENTED_PRECONDITION_NOT_MET`. This is one exposed
development example, not a full-page mirror or unseen evaluation.
