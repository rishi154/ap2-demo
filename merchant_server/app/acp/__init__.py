"""ACP (Agentic Commerce Protocol) checkout layer for the merchant.

Aligns the merchant's checkout to the real ACP spec (OpenAI/Stripe): checkout
sessions with integer minor-unit amounts + a Shared Payment Token presented at
completion. Bridges to the AP2 rail by emitting an AP2 CartMandate DataPart.
"""
