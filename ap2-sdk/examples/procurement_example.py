"""Example: Using AP2 SDK for SME Procurement"""

from ap2_sdk import (
    DIDManager,
    CredentialService,
    MandateService,
    ScopeEnforcement,
    CryptoUtils
)


def main():
    print("=== AP2 SDK Example: SME Procurement ===\n")
    
    # Step 1: Create identities
    print("1. Creating identities...")
    
    # Restaurant owner
    owner_private_key, owner_public_key = CryptoUtils.generate_key_pair()
    owner_did = DIDManager.generate_did_from_public_key(owner_public_key)
    print(f"   Owner DID: {owner_did[:50]}...")
    
    # Procurement agent
    agent_private_key, agent_public_key = CryptoUtils.generate_key_pair()
    agent_did = DIDManager.generate_did_from_public_key(agent_public_key)
    print(f"   Agent DID: {agent_did[:50]}...")
    
    # Supplier
    supplier_private_key, supplier_public_key = CryptoUtils.generate_key_pair()
    supplier_did = DIDManager.generate_did_from_public_key(supplier_public_key)
    print(f"   Supplier DID: {supplier_did[:50]}...\n")
    
    # Step 2: Owner authorizes agent
    print("2. Owner authorizes procurement agent...")
    
    auth_credential = CredentialService.issue_credential(
        issuer_did=owner_did,
        issuer_private_key=owner_private_key,
        subject_did=agent_did,
        credential_type="PaymentAuthorization",
        claims={
            "paymentScope": {
                "maxAmount": 5000,
                "allowedCategories": ["food_supplies"],
                "requiresApproval": False,  # No approval needed for demo
                "approvalThreshold": 1000
            }
        },
        expiration_days=365  # Valid for 1 year
    )
    print(f"   ✓ Credential issued\n")
    
    # Step 3: Agent creates purchase order
    print("3. Agent creates purchase order...")
    
    cart = MandateService.create_cart_mandate(
        buyer_did=owner_did,
        seller_did=supplier_did,
        items=[{"name": "Chicken", "quantity": 100, "price": 3.20}],
        total_price=320.00
    )
    print(f"   ✓ Cart mandate: {cart['mandate_id']}")
    
    # Step 4: Verify authorization
    print("\n4. Verifying authorization...")
    
    is_valid, error = ScopeEnforcement.verify_payment_scope(
        credential=auth_credential,
        amount=320.00
    )
    
    if is_valid:
        print("   ✓ Payment authorized")
    else:
        print(f"   ✗ Failed: {error}")
        return
    
    # Step 5: Create payment mandate
    print("\n5. Creating payment mandate...")
    
    payment = MandateService.create_payment_mandate(
        cart_mandate_id=cart["mandate_id"],
        amount=320.00
    )
    print(f"   ✓ Payment mandate: {payment['mandate_id']}")
    
    print("\n✓ Procurement workflow complete!")


if __name__ == "__main__":
    main()
