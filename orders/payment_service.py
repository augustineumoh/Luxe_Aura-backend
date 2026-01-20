# orders/services/payment_service.py
import requests
from django.conf import settings
from decimal import Decimal

class PaystackService:
    BASE_URL = "https://api.paystack.co"
    
    def __init__(self):
        self.secret_key = settings.PAYSTACK_SECRET_KEY
        self.headers = {
            'Authorization': f'Bearer {self.secret_key}',
            'Content-Type': 'application/json'
        }
    
    def initialize_transaction(self, email, amount, reference, callback_url, metadata=None):
        """
        Initialize a payment transaction
        Amount should be in kobo (multiply by 100)
        """
        url = f"{self.BASE_URL}/transaction/initialize"
        
        # Convert amount to kobo (smallest currency unit)
        amount_in_kobo = int(float(amount) * 100)
        
        payload = {
            'email': email,
            'amount': amount_in_kobo,
            'reference': reference,
            'callback_url': callback_url,
            'metadata': metadata or {}
        }
        
        response = requests.post(url, json=payload, headers=self.headers)
        return response.json()
    
    def verify_transaction(self, reference):
        """Verify a transaction"""
        url = f"{self.BASE_URL}/transaction/verify/{reference}"
        response = requests.get(url, headers=self.headers)
        return response.json()
    
    def list_banks(self):
        """Get list of banks for bank transfer"""
        url = f"{self.BASE_URL}/bank"
        response = requests.get(url, headers=self.headers)
        return response.json()