"""Customer-care escalation: log a request and optionally place a Twilio call."""

from dataclasses import dataclass, field
from xml.sax.saxutils import escape


@dataclass
class TwilioConfig:
    sid: str = ""
    token: str = ""
    from_number: str = ""
    auto_call_enabled: bool = False  # opt-in: real calls are a real side effect

    @property
    def usable(self) -> bool:
        return self.auto_call_enabled and bool(self.sid and self.token and self.from_number)


@dataclass
class EscalationRecord:
    question: str
    reason: str
    phone: str
    status: str


@dataclass
class EscalationService:
    phone: str
    twilio: TwilioConfig = field(default_factory=TwilioConfig)
    records: list[EscalationRecord] = field(default_factory=list)

    @property
    def latest(self) -> EscalationRecord | None:
        return self.records[-1] if self.records else None

    def escalate(self, question_summary: str, reason: str) -> str:
        status = "Logged for manual click-to-call"
        if self.twilio.usable and self.phone:
            try:
                from twilio.rest import Client

                twiml = (
                    "<Response><Say>Hello, a user needs assistance with: "
                    f"{escape(question_summary)}</Say></Response>"
                )
                call = Client(self.twilio.sid, self.twilio.token).calls.create(
                    twiml=twiml, to=self.phone, from_=self.twilio.from_number
                )
                status = f"Outbound Twilio call initiated (Call SID: {call.sid})"
            except Exception as exc:
                status = f"Twilio call failed ({exc}); fell back to click-to-call link"
        self.records.append(EscalationRecord(question_summary, reason, self.phone, status))
        return f"ESCALATION_TRIGGERED | Phone: {self.phone} | Status: {status}"
