"""Fraud detection for AP2 transactions"""
from typing import Dict, Tuple

class FraudDetectionEngine:
    def __init__(self, threshold: float = 0.7):
        self.threshold = threshold

    def calculate_fraud_score(self, transaction: Dict, mandate: Dict) -> Tuple[float, str]:
        """Calculate fraud score incorporating agent-presence signals"""
        score = 0.0
        reasons = []

        # 1. Amount anomaly (20%)
        amount = transaction.get("amount", 0)
        if amount > 5000:
            score += 0.15
            reasons.append("Large transaction amount")

        # 2. Agent presence signal (30%)
        modality = mandate.get("modality", "human_present")
        if modality == "human_not_present":
            score += 0.20
            reasons.append("Human-not-present transaction (higher risk)")

        # 3. New merchant (15%)
        if transaction.get("is_new_merchant"):
            score += 0.15
            reasons.append("New merchant for user")

        # 4. High velocity (20%)
        if transaction.get("recent_transaction_count", 0) > 5:
            score += 0.15
            reasons.append("High transaction velocity")

        # 5. Mandate validity (negative adjustment)
        if mandate.get("is_valid"):
            score -= 0.10

        return min(max(score, 0.0), 1.0), "; ".join(reasons) if reasons else "Low risk"

    def should_decline(self, fraud_score: float) -> bool:
        return fraud_score > self.threshold
