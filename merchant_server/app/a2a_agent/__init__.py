"""Real A2A transport for the merchant + shopping agents.

The merchant owns catalog + checkout; the shopping agent orchestrates over it by
calling the merchant agent over A2A (agent-to-agent). Scaffolding in base.py is a
byte-for-byte copy of the processor's app/a2a_agent/base.py — a shared-package
candidate kept duplicated so merchant_server stays independently deployable.
"""
