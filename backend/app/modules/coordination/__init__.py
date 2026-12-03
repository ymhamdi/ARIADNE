"""Care Coordination module (Member 4).

Owns the `coordination` schema: CarePlan, CareTask, Appointment, Referral, TestOrderReference and
Notification. Other modules consume it only through `interfaces.CoordinationServiceProtocol` and
the `CareTaskCreated` domain event — never through `coordination.models`.
"""
