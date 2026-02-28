"""Example: DIDComm Messaging for RFQ"""

from ap2_sdk import (
    DIDManager,
    CredentialService,
    DIDCommMessaging,
    MessageTypes,
    CryptoUtils
)


def main():
    print("=== AP2 SDK Example: DIDComm Messaging ===\n")
    
    # Step 1: Create identities
    print("1. Creating identities...")
    
    # Buyer (restaurant)
    buyer_private_key, buyer_public_key = CryptoUtils.generate_key_pair()
    buyer_did = DIDManager.generate_did_from_public_key(buyer_public_key)
    print(f"   Buyer DID: {buyer_did[:50]}...")
    
    # Supplier
    supplier_private_key, supplier_public_key = CryptoUtils.generate_key_pair()
    supplier_did = DIDManager.generate_did_from_public_key(supplier_public_key)
    print(f"   Supplier DID: {supplier_did[:50]}...\n")
    
    # Step 2: Buyer sends RFQ to supplier
    print("2. Buyer sends RFQ (Request for Quote)...")
    
    rfq_message = DIDCommMessaging.create_signed_message(
        type_uri=MessageTypes.PROCUREMENT_RFQ,
        from_did=buyer_did,
        to=[supplier_did],
        body={
            "items": [
                {"name": "Chicken breast", "quantity": 100, "unit": "lbs"}
            ],
            "delivery_date": "2024-03-01",
            "delivery_location": "123 Main St, New York, NY"
        },
        private_key=buyer_private_key
    )
    
    print(f"   ✓ RFQ message created: {rfq_message['id']}")
    print(f"   Message type: {rfq_message['type']}")
    print(f"   From: {rfq_message['from'][:50]}...")
    print(f"   To: {rfq_message['to'][0][:50]}...")
    
    # Step 3: Supplier verifies message
    print("\n3. Supplier verifies RFQ signature...")
    
    is_valid = DIDCommMessaging.verify_signed_message(
        rfq_message,
        buyer_public_key
    )
    
    if is_valid:
        print("   ✓ Signature verified - message is authentic")
    else:
        print("   ✗ Signature verification failed")
        return
    
    # Step 4: Supplier sends quote response
    print("\n4. Supplier responds with quote...")
    
    quote_message = DIDCommMessaging.create_response(
        original_message=rfq_message,
        response_type=MessageTypes.PROCUREMENT_QUOTE,
        from_did=supplier_did,
        body={
            "items": [
                {
                    "name": "Chicken breast",
                    "quantity": 100,
                    "unit": "lbs",
                    "price_per_unit": 3.20,
                    "total_price": 320.00
                }
            ],
            "delivery_date": "2024-03-01",
            "payment_terms": "net-30",
            "valid_until": "2024-02-25T23:59:59Z"
        },
        private_key=supplier_private_key
    )
    
    print(f"   ✓ Quote message created: {quote_message['id']}")
    print(f"   Thread ID: {quote_message['thid']}")
    print(f"   Price: $320.00 for 100 lbs @ $3.20/lb")
    
    # Step 5: Buyer verifies quote
    print("\n5. Buyer verifies quote signature...")
    
    is_valid = DIDCommMessaging.verify_signed_message(
        quote_message,
        supplier_public_key
    )
    
    if is_valid:
        print("   ✓ Quote verified - supplier is authentic")
    else:
        print("   ✗ Quote verification failed")
        return
    
    # Step 6: Show message threading
    print("\n6. Message threading...")
    print(f"   Original RFQ ID: {rfq_message['id']}")
    print(f"   Quote thread ID: {quote_message['thid']}")
    print(f"   ✓ Messages are linked in conversation thread")
    
    # Summary
    print("\n=== Summary ===")
    print("✓ Buyer sent signed RFQ to supplier")
    print("✓ Supplier verified RFQ authenticity")
    print("✓ Supplier sent signed quote response")
    print("✓ Buyer verified quote authenticity")
    print("✓ Messages linked via thread ID")
    print("\n✓ Secure agent-to-agent communication complete!")


if __name__ == "__main__":
    main()
