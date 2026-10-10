# Payment gateway abstraction. Order logic only talks to GATEWAY; swap MockGateway for a real provider later.


class MockGateway:
    name = "mock"
    paid_status = "paid_mock"

    def create_session(self, payment: dict) -> dict:
        return {"type": "mock", "amount": payment["amount"], "currency": "INR"}


GATEWAY = MockGateway()
