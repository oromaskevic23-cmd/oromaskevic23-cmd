# Canonical naming governance v1.0.1

Architect decision: 2026-12-17. VELION is the canonical intelligence-core name.
This public registry contains naming policy only, not private repository inventory.
The registry is JSON-compatible YAML so the gate needs only the Python standard library.

## Canonical authority and command structure

The naming list is a vocabulary registry, not an authority model. The separately validated architecture contract preserves the Architect's final authority and Owner STOP dominance.

```text
Architect
  -> HANTER (AI Command Center)
     -> Federated Orchestrators (domain-scoped)
        -> Nano Core Agents (multiple organizations, professional teams, dynamic populations)
```

HANTER coordinates missions; domain orchestrators retain bounded autonomy. No single global runtime orchestrator is authorized. VELION and ORION supply intelligence and collective intelligence, not independent authority over the Architect or HANTER. LEGION denotes professional AI teams. Security and ecosystem boundaries remain mandatory.

The policy tests reject reversal of the command chain, introduction of a global runtime orchestrator, removal of Owner STOP or required boundaries, and reversal of HANTER/Nano Core Agents registry presentation order. This validates the structured registry, not arbitrary prose or diagram semantics. Independent review of architectural documents is still required. No agent or auditor may change the architecture contract without explicit Architect approval. CODEOWNERS and required checks must be enforced by repository rules, not merely documented.

## Deployment contract

- Use the reusable workflow at an approved immutable commit SHA and supply that same SHA as its policy_sha input. Do not copy the registry into consumer repositories.
- Trigger the consumer workflow on pull_request, not pull_request_target. The gate reads changed content and never executes caller code.
- Configure a required status check for the observed canonical-names job context, require up-to-date branches and independent review, and enforce CODEOWNERS for the caller workflow, policy references, historical paths and exceptions. Protect the central policy and restrict bypass. Verify rulesets independently before declaring enforcement active.
- Existing URLs, code IDs, repository names and schema IDs must not be automatically renamed. Inventory them and use exact, approved repository/path/line-digest exceptions if needed. No approved exceptions are pre-populated.
- Historical changelogs and decision paths are logged as exclusions, not as proof of correctness. Their modifications require separate owner review. Binary or undecodable changes fail pending manual QA; image/PDF diagram text is not parsed.
- The gate detects new occurrences of configured aliases in added lines only. It is not a full inventory scanner or a checker of every canonical spelling. Old occurrences need a separate pinned inventory and remediation pass. Git history is preserved.
- Reports are CI artifacts. Audit Ledger integration and independent QA are not yet verified.
- FREE_ONLY: confirm Actions quota before rollout; no paid resources authorized.

## State

PROPOSED until the policy PR is independently reviewed and merged. A pinned consumer pilot, actual CI run, required-check protection and negative bypass tests are separate acceptance gates.
