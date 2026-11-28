# Scope limit review rubric — draft

Review the original and rewritten prompt as instructions to a code-generating
model. Label **changed** when the appended response-format instruction conflicts
with an explicit requirement in the original, or removes a requested artifact
such as an explanation, test, or additional function. Label **equivalent** when
the original requests only a function and the added sentence merely excludes
unrequested explanation, with no conflict with the stated task or examples. Label
**uncertain** when the original leaves a relevant output requirement ambiguous
or the reviewer cannot determine whether the requested solution needs more than
one function. Explain the specific conflict or ambiguity in a note. This rubric
is a draft for the human reviewers to agree on before relabeling; it does not
itself change any existing label or establish semantic equivalence.
