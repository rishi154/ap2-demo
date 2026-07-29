"""Real A2A (Agent2Agent) transport for the payment processor.

Phase 1 of the spec-alignment plan: expose the existing processor route logic over
the official a2a-sdk (Agent Card at /.well-known/agent-card.json + JSON-RPC 2.0 +
Task lifecycle) instead of the hand-rolled DIDComm bus. Non-destructive — the legacy
transport is untouched until this proves out and is expanded to the other agents.
"""
