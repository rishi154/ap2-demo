"""Global Payments API Integration"""
import requests
import json
import logging
import os
from datetime import datetime

logger = logging.getLogger(__name__)

class GlobalPaymentsClient:
    def __init__(self):
        self.gateway_url = os.getenv("GLOBAL_PAYMENTS_GATEWAY_URL", "https://stagegw.transnox.com/servlets/Transnox_API_server")
        self.terminal_id = os.getenv("GLOBAL_PAYMENTS_TERMINAL_ID", "18684561000001")
        self.api_key = os.getenv("GLOBAL_PAYMENTS_API_KEY", "ND38ZA6J1M6IW3YMWZPLSWG8FWEJ72F1")
        
    def authorize_sale(self, amount: float, currency: str, card_number: str, exp_month: str, exp_year: str, cvv: str, product_name: str = None, product_code: str = None, quantity: int = 1, tax_rate: float = 0.0, zip_code: str = "12345"):
        """Authorize a credit card sale using Transnox Gateway"""
        
        headers = {
            "Content-Type": "application/json"
        }
        
        # Amount in cents
        amount_cents = int(amount * 100)
        
        payload = {
            "Auth": {
                "deviceID": self.terminal_id,
                "transactionKey": self.api_key,
                "cardDataSource": "MANUAL",
                "transactionAmount": str(amount_cents),
                "currencyCode": currency,
                "cardNumber": "4111111111111111",
                "expirationDate": "12/14",
                "cardHolderName": "JOHN",
                "addressLine1": "Tempe",
                "zip": "123456",
                "operatorID": "TA1215",
                "orderNumber": "Order1",
                "cardOnFile": "Y",
                "partialAuthSupport": "NO",
                "merchantReportID": "1234",
                "tokenRequired": "Y",
                "healthCareAccountType": "HSA",
                "isQualifiedIIAS": "YES",
                "rxNumber": "1548",
                "notifyEmailID": "test@tsys.com",
                "firstName": "JOHN",
                "lastName": "DOE",
                "customerPhone": "9999999",
                "productDetails": {
                    "productCode": product_code or "prod_002",
                    "productName": product_name or "Adidas Ultraboost",
                    "price": str(int(amount)),
                    "quantity": str(quantity),
                    "measurementUnit": "1"
                },
                "orderNotes": "Notes",
                "orderServiceTimestamp": "2019-06-13",
                "softDescriptor": "Available",
                "terminalCapability": "MAGSTRIPE_KEYED_ENTRY_ONLY",
                "terminalOperatingEnvironment": "OFF_MERCHANT_PREMISES_UNATTENDED",
                "cardholderAuthenticationMethod": "NOT_AUTHENTICATED",
                "terminalAuthenticationCapability": "NO_CAPABILITY",
                "terminalOutputCapability": "UNKNOWN",
                "maxPinLength": "UNKNOWN",
                "developerID": "1234567890",
                "paymentFacilitatorIdentifier": "123",
                "paymentFacilitatorName": "Pay",
                "subMerchantIdentifier": "121",
                "subMerchantName": "subpayfac",
                "subMerchantCountryCode": "USA",
                "subMerchantStateCode": "AZ",
                "subMerchantCity": "Tempe",
                "subMerchantPostalCode": "12345",
                "subMerchantEmailID": "test@tsys.com",
                "subMerchantPhone": "99999999",
                "isoIdentifier": "12",
                "registeredUserIndicator": "YES",
                "lastRegisteredChangeDate": "07/07/2019",
                "authorizationIndicator": "FINAL",
                "customerDetails": {
                    "contactDetails": {
                        "companyName": "TSYS",
                        "title": "MR",
                        "homePhone": "9999",
                        "mobilePhone": "99999",
                        "workPhone": "9999",
                        "fax": "9999",
                        "otherPhone": "9999",
                        "addressLine1": "Tempe",
                        "addressLine2": "Arizona",
                        "city": "Tempe",
                        "state": "AZ",
                        "zip": "1234",
                        "country": "USA"
                    },
                    "shippingDetails": {
                        "firstName": "JOHN",
                        "lastName": "DEO",
                        "addressLine1": "TEMPE",
                        "addressLine2": "ARIZONA",
                        "city": "TEMPE",
                        "state": "AZ",
                        "zip": "1234",
                        "country": "USA",
                        "phoneNumber": "9999",
                        "emailID": "test@tsys.com"
                    }
                }
            }
        }
        
        logger.info(f"[GLOBAL PAYMENTS] Authorizing ${amount} {currency}")
        
        try:
            logger.info(f"[GLOBAL PAYMENTS] Sending request to {self.gateway_url}")
            logger.info(f"[GLOBAL PAYMENTS] Payload: {json.dumps(payload, indent=2)}")
            
            response = requests.post(self.gateway_url, headers=headers, json=payload, timeout=30)
            
            logger.info(f"[GLOBAL PAYMENTS] HTTP Status: {response.status_code}")
            logger.info(f"[GLOBAL PAYMENTS] Response Text: {response.text[:500]}")
            
            response.raise_for_status()
            
            result = response.json()
            
            logger.info(f"[GLOBAL PAYMENTS] Parsed Response: {json.dumps(result, indent=2)[:500]}")
            
            # Parse AuthResponse
            auth_response = result.get("AuthResponse", {})
            status = auth_response.get("status")
            
            return {
                "success": status == "PASS",
                "transaction_id": auth_response.get("transactionID"),
                "status": "approved" if status == "PASS" else "declined",
                "authorization_code": auth_response.get("authCode"),
                "response_code": auth_response.get("responseCode"),
                "response_message": auth_response.get("responseMessage"),
                "raw_response": result
            }
            
        except requests.exceptions.RequestException as e:
            logger.error(f"[GLOBAL PAYMENTS] Request failed: {str(e)}")
            if hasattr(e, 'response') and e.response is not None:
                logger.error(f"[GLOBAL PAYMENTS] Error response: {e.response.text[:500]}")
            return {
                "success": False,
                "error": str(e),
                "transaction_id": None,
                "status": "error"
            }
        except Exception as e:
            logger.error(f"[GLOBAL PAYMENTS] Unexpected error: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "transaction_id": None,
                "status": "error"
            }
    


global_payments = GlobalPaymentsClient()
