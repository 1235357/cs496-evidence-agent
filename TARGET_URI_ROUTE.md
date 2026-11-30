# TargetURI review route

The ordinary API workbench and batch planning now use the version-scoped
TargetURI check after existing prerequisite and editorial routes. The
additional route recognizes only pinned, reviewed normalized fragments for
StageNow 2.5 and 5.4, the exact File Manager TargetURI documentary question
scope, a single selected original-lane section, and matching local capture
and registry identities.

For the recognized conflicting 5.4 wording, the plan stops before inference
and returns EDITORIAL_ROLE_CONFLICT_REVIEW_REQUIRED. The private output
shows the document-role disagreement, the original handoff trace, and the
linked candidate receipt. It is not an approved repair or technical answer.
The consistent 2.5 control and unrecognized fragments preserve the existing
draft plan exactly. Existing stopped routes retain priority. The separate
role checker also supports limited 5.22 annotations; the integrated route
does not yet recognize that edition.

The workbench derives the handoff using the existing fresh retrieval and
review process. Verification of stored outputs recomputes the candidate
from the pinned normalized excerpt and checks route receipt linkage.
Neither operation authenticates an original publisher, independently
validates the submitted capture, or establishes device behavior.

Run the authored routing controls:

```sh
python -B -m unittest test_target_uri_route
python -B -O -m unittest test_target_uri_route
```

They verify a mock provider is not called for a detected conflict, that the
old draft payload is unchanged, and that batch eligibility and replays are
consistent. No live provider request, private captured source, or model
output is required for these tests. The route never edits or publishes a
vendor page.
