from fastapi import HTTPException, status


class BillingException(HTTPException):
    def __init__(self, detail: str):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=detail
        )


class SubscriptionNotFound(BillingException):
    def __init__(self):
        super().__init__("Subscription not found")


class InvalidPaymentMethod(BillingException):
    def __init__(self):
        super().__init__("Invalid payment method")


class PaymentFailed(BillingException):
    def __init__(self):
        super().__init__("Payment failed")


class WebhookVerificationFailed(BillingException):
    def __init__(self):
        super().__init__("Webhook verification failed")
