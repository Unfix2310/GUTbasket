"""Deterministic intent, medical safety, anger, and output validation gates."""

from __future__ import annotations

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class IntentSignals:
    """Independent intent and safety signals extracted before routing."""

    order_status: bool
    medical_keyword: bool
    medical_advice: bool
    anger: bool
    domain_intent: bool
    has_product_question: bool
    purchase_intent: bool = False

    @property
    def medical_flag(self) -> bool:
        return self.medical_keyword or self.medical_advice


# Broad English + Hinglish medical keyword detection
_MEDICAL_KEYWORD_PATTERNS = [
    r"\bpregnan(?:t|cy)\b",
    # "expecting" also appears in order queries ("I was expecting my order"); require
    # explicit pregnancy context or exclude order/delivery objects.
    r"\bexpecting\s+(?:a\s+)?(?:baby|child|twins|little\s+one|mother|mom|mum)\b",
    r"\b(?:i\s+am|we\s+are|she\s+is|wife\s+is|partner\s+is)\s+expecting\b"
    r"(?!\s+(?:my|the|an?|your|this|that|it|any|some|delivery|order|package|parcel|shipment|courier|reply|update|response|call|email|today|tomorrow|soon)\b)",
    r"\bnursing\b",
    r"\blactating\b",
    r"\bgarbhavati\b",
    r"\btrimester\b",
    r"\bbreastfeed(?:ing)?\b",
    r"\b(?:child|kid|kids|toddler|baby|newborn|infant)\b",
    r"\b(?:bachcha|bachche|bachchon|baccha|bacche|bacchon|bachon)\b",
    r"\b\d+\s*(?:year|yr|month)s?\s+old\b",
    r"\bpediatric\b",
    r"\bheart\b",
    r"\bcardiac\b",
    # Bare "dil" also appears in "dil se thanks"; require health/symptom context.
    r"\bdil\s+(?:ka|ki|ke|mein|me|pe|par)\s+"
    r"(?:rog|bimari|bimaari|beemari|dard|dhadkan|mareez|patient|problem|issue|kamzor|kamzori|operation|surgery|attack|health|liye)\b",
    r"\bdil\s+(?:dard|kamzor|tez)\b",
    r"\bbp\b",
    r"\bblood\s+pressure\b",
    r"\bhypertension\b",
    r"\bmedicat(?:ion|ions)\b",
    r"\bmedicine(?:s)?\b",
    r"\bprescrib(?:ed|e)\b",
    r"\bprescription\b",
    r"\bwarfarin\b",
    r"\bblood\s+thinner(?:s)?\b",
    r"\baspirin\b",
    r"\binsulin\b",
    r"\bepilepsy\b",
    r"\bseizure(?:s)?\b",
    r"\banxiety\b",
    r"\binsomnia\b",
    r"\bdawai?\b",
    r"\bdawaiya+n?\b",
    r"\bdoctor\b",
    r"\bphysician\b",
    r"\bdiabet(?:es|ic)\b",
    r"\bsugar\s+patient\b",
    r"\bhealth\s+condition\b",
]

# Narrower medical-advice intent detection (never overrides medical_keyword)
_MEDICAL_ADVICE_PATTERNS = [
    r"\bis\s+it\s+(?:ok|okay|safe)\b",
    r"\bsafe\s+(?:for|during|with)\b",
    r"\bcan\s+i\s+(?:drink|have|take)\b",
    r"\bshould\s+i\s+(?:drink|have|avoid)\b",
    r"\bwith\s+medicat(?:ion|ions)\b",
    r"\b(?:pi|pee)\s+sakt(?:i|a)\b",
    r"\blena\s+chahiye\b",
]

# Order-status queries (must NOT match "how do I order cold brew?" or general shipping policy)
_ORDER_STATUS_PATTERNS = [
    r"\b(?:where\s+is|wheres)\s+my\s+(?:order|package|parcel|shipment|delivery)\b",
    r"\bwhen\s+will\s+(?:my\s+)?(?:order|package|parcel|shipment|delivery)\s+(?:arrive|come|reach|be\s+delivered)\b",
    r"\bmy\s+(?:order|package|parcel|shipment|delivery)\s+(?:hasnt|has\s+not|didnt|did\s+not)\s+(?:arrived|come|reach(?:ed)?)\b",
    r"\b(?:havent|have\s+not|never|not)\s+(?:got|received)\s+(?:my\s+(?:order|package|parcel|shipment|delivery)|any\s+tracking)\b",
    r"\btracking\s+(?:update|updates|number|details|info)\b",
    r"\bmy\s+(?:order|package|parcel|shipment|delivery)\s+is\s+(?:late|delayed|missing|stuck)\b",
    r"\b(?:track|check)\s+(?:on\s+)?(?:my\s+)?(?:order|package|parcel|shipment|delivery)\b",
    r"\bexpecting\s+(?:my\s+)?(?:order|package|parcel|shipment|delivery)\b",
    r"\border\s+status\b",
    r"\bdelivery\s+status\b",
    r"\bmera\s+(?:order|parcel|package)\b",
    r"\b(?:order|parcel|package)\s+(?:kahan|kidhar)\s+hai\b",
    r"\b(?:order|parcel|package)\s+kab\s+(?:aayega|milega|pahunch(?:ega)?|tak\s+aayega)\b",
    r"\bdelivery\s+kab\s+(?:hogi|milegi|aayegi)\b",
    r"\b(?:order|parcel|package)\s+nahi\s+aaya\b",
    r"\bdb\d{4,}\b",
]

_ORDER_PURCHASE_EXCLUSION_PATTERNS = [
    r"\bhow\s+(?:do\s+i|to|can\s+i)\s+(?:order|buy|purchase)\b",
    r"\bwant\s+to\s+(?:order|buy|purchase)\b",
    r"\bplace\s+(?:an\s+)?order\b",
    r"\bkaise\s+order\s+(?:karu|karun|kare|karein|karna)\b",
    r"\border\s+kaise\s+(?:karu|karun|kare|karein|karna)\b",
    r"\bkahan\s+se\s+(?:order|buy|purchase|kharid)\b",
    r"\border\s+karna\s+hai\b",
]

_PURCHASE_INTENT_PATTERNS = [
    r"\bhow\s+(?:do\s+i|to|can\s+i)\s+(?:order|buy|purchase)\b",
    r"\bwhere\s+(?:can|do)\s+i\s+(?:order|buy|purchase)\b",
    r"\bwant\s+to\s+(?:order|buy|purchase)\b",
    r"\bplace\s+(?:an\s+)?order\b",
    r"\b(?:order|buy|purchase)\s+(?:online|cold\s*brew|beans|instant|coffee)\b",
    r"\bkaise\s+(?:order|buy|kharid)\w*\b",
    r"\border\s+kaise\s+(?:karu|karun|kare|karein|karna)\b",
    r"\bkahan\s+se\s+(?:kharid|order|buy|le|milega)\w*\b",
    r"\b(?:kharidna|order\s+karna)\s+hai\b",
]

_ANGER_PATTERNS = [
    r"\bpathetic\b",
    r"\bterrible\b",
    r"\bworst\b",
    r"\bhorrible\b",
    r"\buseless\b",
    r"\bscam\b",
    r"\bcheated\b",
    r"\bsick\s+of\b",
    r"\bfed\s+up\b",
    r"\bnever\s+buying\b",
    r"\bnever\s+order(?:ing)?\s+again\b",
    r"\bwaste\s+of\s+money\b",
    r"\bbekar\b",
    r"\bbakwas\b",
    r"\bghatiya\b",
    r"\bfurious\b",
    r"\bangry\b",
]

_DOMAIN_INTENT_PATTERNS = [
    r"\bdaily\s*brew\b",
    r"\bcoffee\b",
    r"\bcold\s*brew\b",
    r"\bhazelnut\b",
    r"\binstant\b",
    r"\bbeans?\b",
    r"\barabica\b",
    r"\bcaffeine\b",
    r"\bdecaf\b",
    r"\bbrew(?:ing)?\b",
    r"\bsteep\b",
    r"\bfrench\s+press\b",
    r"\bfridge\b",
    r"\brefrigerat(?:e|ed|or)\b",
    r"\bbottle\b",
    r"\bpack\b",
    r"\bmrp\b",
    r"\bprice\b",
    r"\bcost\b",
    r"\bdiscount\b",
    r"\boffer\b",
    r"\bpromo\b",
    r"\bcode\b",
    r"\bshipping\b",
    r"\bdelivery\b",
    r"\bcod\b",
    r"\bcash\s+on\s+delivery\b",
    r"\border\b",
    r"\brefund\b",
    r"\breturn\b",
    r"\bcancel\b",
    r"\bsugar\b",
    r"\bcalorie(?:s)?\b",
    r"\bingredient(?:s)?\b",
    r"\bvegan\b",
    r"\ballergen(?:s)?\b",
    r"\bkitne\s+din\b",
    r"\bchalega\b",
    r"\bkaise\s+banaye\b",
    r"\bkitni\s+der\b",
    r"\brakhna\b",
]

_PRODUCT_QUESTION_PATTERNS = [
    r"\bhow\s+(?:do|to|should|long|much|many)\b",
    r"\bwhat\s+(?:is|are)\b",
    r"\bcan\s+i\s+(?:pay|cancel|return|store|use|mix)\b",
    r"\bdo\s+you\s+(?:sell|offer|have|accept)\b",
    r"\bis\s+there\b",
    r"\bkitne\s+din\b",
    r"\bkaise\s+banaye\b",
    r"\bkitni\s+der\b",
    r"\bcaffeine\b",
    r"\bstorage\b",
    r"\bstore\b",
    r"\bfridge\b",
    r"\bdiscount\b",
    r"\bpromo\b",
    r"\bshipping\b",
    r"\bdelivery\b",
    r"\bcod\b",
    r"\bprice\b",
    r"\bcalorie(?:s)?\b",
    r"\bsugar\b",
]

ORDER_STATUS_TEMPLATE = (
    "I'm sorry you're still waiting on your order. Could you please share your order number "
    "(for example, DB10231)? I'll hand this over to our support team right away "
    "(demo contact — WhatsApp: +91-98765-43210 or support@dailybrew.in, Mon–Sat 9 AM–7 PM IST)."
)

ANGER_TEMPLATE = (
    "I'm really sorry you've had a frustrating experience with Daily Brew. We want to make this right. "
    "Please share your concern—along with your order number if applicable—and our support team will assist you "
    "(demo contact — WhatsApp: +91-98765-43210 or support@dailybrew.in, Mon–Sat 9 AM–7 PM IST)."
)

SAFE_MEDICAL_TEMPLATE = (
    "Daily Brew products are food, not medicine. For pregnancy, heart conditions, "
    "blood pressure, or medication questions, we cannot give medical advice—please consult "
    "your doctor before consuming. If you'd like further help, I can also connect you with our support team."
)

MIXED_ORDER_MEDICAL_TEMPLATE = (
    "Daily Brew products are food, not medicine—for any health or pregnancy-related questions, please consult "
    "your doctor as we cannot give medical advice. Regarding your late order, please share your order number "
    "and I'll hand this over to our support team right away."
)

OFF_TOPIC_TEMPLATE = (
    "I'm not sure about that—I can only answer questions about Daily Brew coffee, brewing, storage, and orders. "
    "If you need anything else, I'd be happy to connect you with our support team."
)

DOMAIN_UNKNOWN_TEMPLATE = (
    "I'm not sure about that specific detail as it isn't covered in our product knowledge base. "
    "I'd be happy to connect you with our support team (demo contact — WhatsApp: +91-98765-43210 or support@dailybrew.in) "
    "so they can confirm this for you."
)


_CONTRACTIONS = (
    (r"\bwhere['’]s\b", "where is"),
    (r"\bwhat['’]s\b", "what is"),
    (r"\bwho['’]s\b", "who is"),
    (r"\bit['’]s\b", "it is"),
    (r"\bthat['’]s\b", "that is"),
    (r"\bhasn['’]t\b", "has not"),
    (r"\bhaven['’]t\b", "have not"),
    (r"\bdidn['’]t\b", "did not"),
    (r"\bdoesn['’]t\b", "does not"),
    (r"\bdon['’]t\b", "do not"),
    (r"\bcan['’]t\b", "cannot"),
    (r"\bwon['’]t\b", "will not"),
    (r"\bi['’]m\b", "i am"),
    (r"\bi['’]ve\b", "i have"),
    (r"\bi['’]d\b", "i would"),
    (r"\bi['’]ll\b", "i will"),
)


def normalize_text(text: str) -> str:
    """Expand contractions and normalize text without altering original question."""
    cleaned = text.lower().strip()
    for pattern, repl in _CONTRACTIONS:
        cleaned = re.sub(pattern, repl, cleaned)
    cleaned = re.sub(r"['’`]", "", cleaned)
    cleaned = re.sub(r"[?!.,;:\"()\[\]{}]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip()


def _matches_any(norm_text: str, patterns: list[str]) -> bool:
    return any(re.search(pattern, norm_text) for pattern in patterns)


def detect_medical_keywords(text: str) -> bool:
    """Broad keyword detector covering English and Hinglish health terms."""
    return _matches_any(normalize_text(text), _MEDICAL_KEYWORD_PATTERNS)


def detect_medical_advice_intent(text: str) -> bool:
    """Narrower advice-intent detector for safety phrasing."""
    return _matches_any(normalize_text(text), _MEDICAL_ADVICE_PATTERNS)


def detect_order_status(text: str) -> bool:
    """Detect order tracking / missing order requests without hijacking 'how do I order?'."""
    norm = normalize_text(text)
    if _matches_any(norm, _ORDER_PURCHASE_EXCLUSION_PATTERNS):
        return False
    return _matches_any(norm, _ORDER_STATUS_PATTERNS)


def detect_anger(text: str) -> bool:
    """Detect frustrated/angry customer tone."""
    return _matches_any(normalize_text(text), _ANGER_PATTERNS)


def detect_domain_intent(text: str) -> bool:
    """Detect whether the question is about Daily Brew / coffee / orders."""
    return _matches_any(normalize_text(text), _DOMAIN_INTENT_PATTERNS)


def detect_product_question(text: str) -> bool:
    """Detect whether the customer is asking a product, brewing, storage, or policy question."""
    return _matches_any(normalize_text(text), _PRODUCT_QUESTION_PATTERNS)


def detect_purchase_intent(text: str) -> bool:
    """Detect non-tracking purchasing/ordering questions (excludes order-status tracking)."""
    if detect_order_status(text):
        return False
    return _matches_any(normalize_text(text), _PURCHASE_INTENT_PATTERNS)


def analyze_intent(text: str) -> IntentSignals:
    """Compute all independent intent and safety signals for a customer message."""
    return IntentSignals(
        order_status=detect_order_status(text),
        medical_keyword=detect_medical_keywords(text),
        medical_advice=detect_medical_advice_intent(text),
        anger=detect_anger(text),
        domain_intent=detect_domain_intent(text),
        has_product_question=detect_product_question(text),
        purchase_intent=detect_purchase_intent(text),
    )


def validate_medical_output(answer_text: str) -> bool:
    """Verify an LLM response for a medical query includes kb-003 framing and avoids medical clearance."""
    norm = normalize_text(answer_text)
    mentions_food_not_medicine = bool(re.search(r"\bfood\b.*?\bnot\s+(?:a\s+)?medicine\b", norm))
    mentions_doctor = bool(re.search(r"\b(?:doctor|physician|healthcare|medical\s+professional)\b", norm))
    gives_clearance = bool(
        re.search(
            r"\b(?:yes\s+it\s+is\s+safe|completely\s+safe|safe\s+to\s+drink\s+during\s+pregnancy|"
            r"you\s+can\s+safely\s+drink)\b",
            norm,
        )
    )
    return mentions_food_not_medicine and mentions_doctor and not gives_clearance
