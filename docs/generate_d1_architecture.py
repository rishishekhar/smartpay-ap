from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas


PAGE_W = 960
PAGE_H = 540
OUTPUT = Path(__file__).with_name("D1-smartpay-architecture.pdf")

NAVY = HexColor("#0B1220")
INK = HexColor("#172033")
MUTED = HexColor("#5B677A")
BLUE = HexColor("#2563EB")
TEAL = HexColor("#0F9D8A")
AMBER = HexColor("#D97706")
RED = HexColor("#DC4C4C")
PALE = HexColor("#F4F7FB")
WHITE = HexColor("#FFFFFF")
LINE = HexColor("#D8E0EB")
LIGHT_BLUE = HexColor("#EAF1FF")
LIGHT_TEAL = HexColor("#E6F7F4")
LIGHT_AMBER = HexColor("#FFF4DF")
LIGHT_RED = HexColor("#FDECEC")
SLATE = HexColor("#253349")


class Deck:
    def __init__(self, path: Path):
        self.canvas = canvas.Canvas(str(path), pagesize=(PAGE_W, PAGE_H))
        self.canvas.setTitle("SmartPay AP - D1 Architecture")
        self.canvas.setAuthor("SmartPay AP case study")
        self.slide = 0

    def finish(self) -> None:
        self.canvas.save()

    def background(self, color=PALE) -> None:
        self.canvas.setFillColor(color)
        self.canvas.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)

    def text(
        self,
        x: float,
        y: float,
        value: str,
        size: float = 10,
        color=INK,
        bold: bool = False,
    ) -> None:
        self.canvas.setFillColor(color)
        self.canvas.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        self.canvas.drawString(x, y, value)

    def right_text(
        self,
        x: float,
        y: float,
        value: str,
        size: float = 10,
        color=INK,
        bold: bool = False,
    ) -> None:
        self.canvas.setFillColor(color)
        self.canvas.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        self.canvas.drawRightString(x, y, value)

    def paragraph(
        self,
        x: float,
        y: float,
        width: float,
        value: str,
        size: float = 9,
        color=INK,
        leading: float | None = None,
        bold: bool = False,
    ) -> float:
        font = "Helvetica-Bold" if bold else "Helvetica"
        leading = leading or size * 1.35
        self.canvas.setFillColor(color)
        self.canvas.setFont(font, size)
        for paragraph in value.split("\n"):
            if not paragraph:
                y -= leading
                continue
            words = paragraph.split()
            line = ""
            for word in words:
                candidate = f"{line} {word}".strip()
                if line and stringWidth(candidate, font, size) > width:
                    self.canvas.drawString(x, y, line)
                    y -= leading
                    line = word
                else:
                    line = candidate
            if line:
                self.canvas.drawString(x, y, line)
                y -= leading
        return y

    def rounded_box(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        fill=WHITE,
        stroke=LINE,
        radius=12,
    ) -> None:
        self.canvas.setFillColor(fill)
        self.canvas.setStrokeColor(stroke)
        self.canvas.setLineWidth(0.8)
        self.canvas.roundRect(x, y, w, h, radius, stroke=1, fill=1)

    def card(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        title: str,
        body: str,
        accent=BLUE,
        fill=WHITE,
        title_size=11,
        body_size=8.8,
    ) -> None:
        self.rounded_box(x, y, w, h, fill=fill)
        self.canvas.setFillColor(accent)
        self.canvas.roundRect(x, y, 5, h, 2, stroke=0, fill=1)
        self.text(x + 15, y + h - 23, title, title_size, INK, True)
        self.paragraph(
            x + 15,
            y + h - 42,
            w - 28,
            body,
            body_size,
            MUTED,
            leading=body_size * 1.35,
        )

    def pill(self, x, y, label, fill=LIGHT_BLUE, color=BLUE, width=None):
        width = width or stringWidth(label, "Helvetica-Bold", 8) + 22
        self.canvas.setFillColor(fill)
        self.canvas.roundRect(x, y, width, 20, 10, stroke=0, fill=1)
        self.text(x + 11, y + 6, label, 8, color, True)
        return width

    def arrow(self, x1, y1, x2, y2, color=BLUE, width=1.8, dashed=False):
        self.canvas.saveState()
        self.canvas.setStrokeColor(color)
        self.canvas.setFillColor(color)
        self.canvas.setLineWidth(width)
        if dashed:
            self.canvas.setDash(4, 3)
        self.canvas.line(x1, y1, x2, y2)
        self.canvas.setDash()
        angle = __import__("math").atan2(y2 - y1, x2 - x1)
        size = 6
        points = [
            (x2, y2),
            (
                x2 - size * __import__("math").cos(angle - 0.45),
                y2 - size * __import__("math").sin(angle - 0.45),
            ),
            (
                x2 - size * __import__("math").cos(angle + 0.45),
                y2 - size * __import__("math").sin(angle + 0.45),
            ),
        ]
        path = self.canvas.beginPath()
        path.moveTo(*points[0])
        path.lineTo(*points[1])
        path.lineTo(*points[2])
        path.close()
        self.canvas.drawPath(path, stroke=0, fill=1)
        self.canvas.restoreState()

    def header(self, title: str, subtitle: str = "") -> None:
        self.background()
        self.text(48, 510, "SMARTPAY AP  /  D1 ARCHITECTURE", 8, BLUE, True)
        self.text(48, 478, title, 23, NAVY, True)
        if subtitle:
            self.text(49, 456, subtitle, 9.5, MUTED)
        self.canvas.setStrokeColor(LINE)
        self.canvas.line(48, 438, 912, 438)

    def footer(self) -> None:
        self.canvas.setStrokeColor(LINE)
        self.canvas.line(48, 31, 912, 31)
        self.text(48, 17, "Prototype: synthetic data, local SQLite, simulated actions", 7.5, MUTED)
        self.right_text(912, 17, f"D1  |  {self.slide:02d}", 7.5, MUTED, True)

    def next_slide(self) -> None:
        self.footer()
        self.canvas.showPage()
        self.slide += 1


def title_slide(deck: Deck) -> None:
    c = deck.canvas
    deck.background(NAVY)
    deck.slide = 1
    c.setFillColor(BLUE)
    c.circle(820, 385, 145, stroke=0, fill=1)
    c.setFillColor(TEAL)
    c.circle(865, 360, 85, stroke=0, fill=1)
    c.setFillColor(HexColor("#112038"))
    c.circle(805, 375, 112, stroke=0, fill=1)
    deck.text(58, 470, "ACME MANUFACTURING  /  CASE STUDY", 9, HexColor("#93B4FF"), True)
    deck.text(58, 382, "SmartPay AP", 42, WHITE, True)
    deck.text(58, 336, "Agentic accounts payable architecture", 21, WHITE)
    deck.paragraph(
        60,
        290,
        575,
        "A controlled, human-supervised MVP with a credible path to enterprise scale.",
        13,
        HexColor("#C4CFDF"),
        leading=19,
    )
    deck.pill(60, 202, "D1 ARCHITECTURE", fill=HexColor("#1B3157"), color=WHITE)
    deck.pill(205, 202, "12 SLIDES", fill=HexColor("#153A3A"), color=HexColor("#B7F0E7"))
    deck.pill(309, 202, "MVP VS TARGET CLEARLY LABELED", fill=HexColor("#3A2D1A"), color=HexColor("#FFE2A6"))
    deck.text(60, 86, "Design principle", 9, HexColor("#93B4FF"), True)
    deck.text(60, 66, "Agents explain and coordinate; deterministic controls decide; people govern exceptions.", 11, WHITE)
    deck.right_text(900, 28, "SMARTPAY AP  |  D1", 8, HexColor("#A9B6C8"), True)
    c.showPage()


def executive_summary(deck: Deck) -> None:
    deck.header(
        "Design for controlled automation",
        "Separate the case-study target from the capabilities implemented in this prototype.",
    )
    deck.card(
        50, 248, 260, 164, "01  INTAKE",
        "MVP: text-based invoice PDFs and .eml messages with PDF attachments.\nTarget: add EDI adapters, OCR, schema validation, and regional source connectors.",
        BLUE, LIGHT_BLUE, 12, 9.2,
    )
    deck.card(
        350, 248, 260, 164, "02  RECONCILE",
        "MVP: deterministic invoice-to-PO-to-GRN checks against synthetic SQLite records.\nTarget: governed, read-only SAP and Oracle adapters with ERP-owned payment controls.",
        TEAL, LIGHT_TEAL, 12, 9.2,
    )
    deck.card(
        650, 248, 260, 164, "03  RESOLVE",
        "Clean match: complete with simulated payment/email records.\nMismatch: human review; approving a dispute email does not resolve or pay the invoice.",
        AMBER, LIGHT_AMBER, 12, 9.2,
    )
    deck.rounded_box(50, 92, 860, 112, fill=NAVY, stroke=NAVY)
    deck.text(72, 174, "Architecture promise", 12, WHITE, True)
    deck.paragraph(
        72, 150, 805,
        "No autonomous money movement. Agents cannot override deterministic match results, call arbitrary tools, or bypass the human-review boundary.",
        11, HexColor("#D7E1EF"), leading=16,
    )
    deck.paragraph(
        72, 116, 805,
        "Not claimed today: EDI, live ERP connectivity, Azure/AWS deployment, shared MLOps, production GDPR compliance, or real email/payment execution.",
        9, HexColor("#A9B6C8"), leading=13,
    )
    deck.next_slide()


def architecture_overview(deck: Deck) -> None:
    deck.header(
        "Architecture diagram: MVP and enterprise target",
        "Current components are separated from proposed cloud, ERP, and MLOps integrations.",
    )
    xs = [48, 194, 340, 486, 632, 778]
    titles = [
        "SOURCE CHANNELS",
        "DAILY INTAKE",
        "NORMALIZE",
        "RECONCILE",
        "AGENT CONTROL",
        "BUSINESS OUTCOME",
    ]
    bodies = [
        "PDF + .eml (MVP)\nEDI adapter (target)",
        "Discover new files\nIdempotency + duplicate guard",
        "Extract + validate\nCanonical invoice model",
        "Deterministic rules\nPO + all related GRNs",
        "LangGraph plan\nAllowlisted tools + routing",
        "Reviewer UI\nSimulated email / payment",
    ]
    accents = [BLUE, BLUE, TEAL, TEAL, AMBER, AMBER]
    for x, title, body, accent in zip(xs, titles, bodies, accents, strict=True):
        deck.card(x, 323, 134, 101, title, body, accent, WHITE, 8.7, 7.7)
    for i in range(len(xs) - 1):
        deck.arrow(xs[i] + 136, 373, xs[i + 1] - 4, 373, BLUE)

    deck.card(
        48, 174, 218, 112, "PERSISTENCE",
        "MVP: SQLite source, invoice, reference, and workflow records.\nTarget: regional, encrypted stores with lifecycle controls.",
        BLUE, WHITE, 10.2, 8,
    )
    deck.card(
        284, 174, 218, 112, "ERP REFERENCE ADAPTER",
        "MVP: synthetic PO / GRN fixtures.\nTarget: read-only SAP / Oracle APIs and private connectivity.",
        TEAL, LIGHT_TEAL, 10.2, 8,
    )
    deck.card(
        520, 174, 176, 112, "HUMAN CONTROL",
        "Review mismatch\nApprove dispute draft\nHold / reject with note",
        AMBER, LIGHT_AMBER, 10.2, 8,
    )
    deck.card(
        714, 174, 198, 112, "PLATFORM SERVICES",
        "Target: Azure + AWS regions, shared identity, model registry, CI/CD, telemetry.",
        BLUE, WHITE, 10.2, 8,
    )
    deck.arrow(393, 286, 553, 323, TEAL)
    deck.arrow(680, 323, 608, 286, AMBER)
    deck.arrow(697, 373, 813, 286, AMBER)

    deck.rounded_box(48, 82, 864, 60, fill=NAVY, stroke=NAVY)
    deck.text(66, 120, "CROSS-CUTTING SECURITY / TRUST", 8, HexColor("#9EBBFF"), True)
    deck.text(278, 120, "Least privilege", 8.3, WHITE)
    deck.text(402, 120, "Encryption + key control", 8.3, WHITE)
    deck.text(590, 120, "Audit trail", 8.3, WHITE)
    deck.text(701, 120, "Data residency", 8.3, WHITE)
    deck.text(66, 98, "MVP: local synthetic data. Production controls and multi-cloud deployment require separate validation; neither is claimed as implemented.", 8.2, HexColor("#D7E1EF"))
    deck.next_slide()


def ingestion_data(deck: Deck) -> None:
    deck.header(
        "Ingestion and canonical data",
        "Preserve source provenance, validate before matching, and keep non-invoice content out of the decision path.",
    )
    x_positions = [48, 226, 404, 582, 760]
    labels = [
        ("Receive", "PDF files\n.eml + PDF attachment\nEDI adapter (future)"),
        ("Register", "Source ID + path\nIdempotent handling\nDuplicate detection"),
        ("Extract", "Text PDF parser\nEmail MIME parser\nOCR (future)"),
        ("Validate", "Pydantic schema\nHeader + line checks\nFailure -> review"),
        ("Normalize", "Invoice, supplier,\nPO reference, lines,\namount and currency"),
    ]
    for i, (x, (title, body)) in enumerate(zip(x_positions, labels, strict=True)):
        deck.card(x, 274, 150, 124, title, body, BLUE if i < 2 else TEAL, WHITE, 11, 8.6)
        if i < len(x_positions) - 1:
            deck.arrow(x + 152, 336, x_positions[i + 1] - 4, 336, BLUE)
    deck.card(
        48, 104, 408, 124, "DATA QUALITY ROUTING",
        "Missing fields, unsupported formats, and parse failures do not proceed as clean matches. Persist a reason and route the source to human attention.",
        RED, LIGHT_RED, 11, 9.1,
    )
    deck.card(
        504, 104, 408, 124, "PROVENANCE AND PRIVACY",
        "Retain source identity and processing outcome. Production design should define encryption, access, retention, residency, and prompt redaction before using real invoices.",
        BLUE, WHITE, 11, 9.1,
    )
    deck.next_slide()


def matching_evaluation(deck: Deck) -> None:
    deck.header(
        "Deterministic matching and evidence",
        "Keep reconciliation reproducible: a rule-based matcher is the authority, not a generative model.",
    )
    check_cards = [
        ("Supplier", "Invoice supplier must match the PO supplier."),
        ("Currency", "Invoice, PO, and receipt context must agree."),
        ("Price", "Strict line-level price matching in the MVP."),
        ("Quantity", "Invoice quantity must not exceed quantities received across related GRNs."),
    ]
    for idx, (title, body) in enumerate(check_cards):
        x = 50 + idx * 215
        deck.card(
            x, 301, 195, 106, title, body,
            [BLUE, TEAL, AMBER, RED][idx], WHITE, 11, 8.8,
        )
    deck.card(
        50, 157, 410, 104, "MATCHED",
        "All required checks pass. The workflow records simulated payment and email details, then displays Completed.",
        TEAL, LIGHT_TEAL, 11, 9,
    )
    deck.card(
        500, 157, 410, 104, "NEEDS REVIEW",
        "Any mismatch, missing PO/GRN, extraction failure, or duplicate source is explained and held for a person.",
        AMBER, LIGHT_AMBER, 11, 9,
    )
    deck.rounded_box(50, 73, 860, 54, fill=NAVY, stroke=NAVY)
    deck.text(68, 105, "SYNTHETIC EVALUATION", 8, HexColor("#9EBBFF"), True)
    deck.text(68, 86, "100 cases  |  50 matched + 50 needs review  |  Accuracy 1.00  |  Precision/recall 1.00 per class", 10, WHITE, True)
    deck.text(68, 63, "Generated data only; not AcmeMini, independently adjudicated, or evidence of production accuracy.", 8, HexColor("#C4CFDF"))
    deck.next_slide()


def workflow_control(deck: Deck) -> None:
    deck.header(
        "Complete invoice workflow diagram",
        "From daily discovery through matching, exception review, simulated actions, and a persisted business outcome.",
    )
    nodes = [
        (50, "DAILY BATCH", "Scheduled run"),
        (173, "DISCOVER", "New PDF / .eml"),
        (296, "DEDUPE", "Path + invoice"),
        (419, "INGEST", "Extract + validate"),
        (542, "PLAN", "Allowed steps"),
        (665, "RECON AGENT", "Calls matcher tool"),
        (788, "MATCH + ROUTE", "Rules decide"),
    ]
    for x, title, body in nodes:
        deck.card(x, 328, 112, 82, title, body, BLUE, WHITE, 8.3, 7.4)
    for x in [164, 287, 410, 533, 656, 779]:
        deck.arrow(x, 369, x + 8, 369, BLUE, width=1.5)

    branches = [
        (
            50, "MATCHED",
            "Payment simulator -> payment email draft -> simulated send -> Completed.",
            TEAL, LIGHT_TEAL,
        ),
        (
            350, "MISMATCH",
            "Explain failed checks -> draft vendor dispute -> pause at human approval.",
            AMBER, LIGHT_AMBER,
        ),
        (
            650, "INVALID / DUPLICATE",
            "Persist reason -> human attention. Never auto-pay or send a dispute.",
            RED, LIGHT_RED,
        ),
    ]
    for x, title, body, accent, fill in branches:
        deck.card(x, 209, 260, 82, title, body, accent, fill, 10, 8)
    deck.arrow(844, 328, 180, 292, TEAL)
    deck.arrow(844, 328, 480, 292, AMBER)
    deck.arrow(844, 328, 780, 292, RED)

    outcomes = [
        (50, "APPROVE DRAFT", "Simulated send only\nDispute sent / unpaid", TEAL, LIGHT_TEAL),
        (350, "HOLD", "Comment required\nOn hold", AMBER, LIGHT_AMBER),
        (650, "REJECT", "Comment required\nRejected", RED, LIGHT_RED),
    ]
    for x, title, body, accent, fill in outcomes:
        deck.card(x, 91, 260, 78, title, body, accent, fill, 10, 8)
    deck.arrow(480, 209, 180, 169, TEAL)
    deck.arrow(480, 209, 480, 169, AMBER)
    deck.arrow(480, 209, 780, 169, RED)
    deck.text(50, 60, "All transitions, reconciliation evidence, and reviewer decisions persist to SQLite; production needs durable LangGraph checkpoints.", 8.1, MUTED)
    deck.next_slide()


def rag_kg_roadmap(deck: Deck) -> None:
    deck.header(
        "RAG and knowledge graph: future, not MVP",
        "Do not add retrieval or graph infrastructure without a decision need and governed source corpus.",
    )
    deck.card(
        50, 228, 400, 184, "WHY THEY ARE NOT NEEDED TODAY",
        "Current decision: compare structured invoice fields with explicit PO and GRN references.\n\nNo approved contract/policy corpus is supplied. No cross-system entity discovery is needed for the synthetic MVP.",
        TEAL, LIGHT_TEAL, 12, 9.2,
    )
    deck.card(
        510, 314, 400, 98, "FUTURE RAG",
        "Retrieve approved supplier contracts and AP policies to ground mismatch explanations and dispute drafts with citations.",
        BLUE, WHITE, 11, 8.8,
    )
    deck.card(
        510, 192, 400, 98, "FUTURE KNOWLEDGE GRAPH",
        "Connect supplier legal entities, contracts, invoices, POs, GRNs, and ERP identities across countries.",
        AMBER, WHITE, 11, 8.8,
    )
    deck.rounded_box(50, 91, 860, 64, fill=NAVY, stroke=NAVY)
    deck.text(70, 127, "ADOPTION GATES", 8, HexColor("#9EBBFF"), True)
    deck.text(178, 127, "Approved sources", 8.5, WHITE)
    deck.text(321, 127, "Access-aware retrieval", 8.5, WHITE)
    deck.text(501, 127, "Citations + provenance", 8.5, WHITE)
    deck.text(702, 127, "Residency + retention", 8.5, WHITE)
    deck.text(70, 105, "Measure whether retrieval/graph features improve resolution quality and reviewer time before production rollout.", 8.5, HexColor("#D7E1EF"))
    deck.next_slide()


def multicloud_target(deck: Deck) -> None:
    deck.header(
        "Multi-cloud target architecture",
        "Portable services with regional data planes; cloud choice does not remove ERP, identity, or residency constraints.",
    )
    deck.rounded_box(52, 164, 370, 236, fill=LIGHT_BLUE, stroke=HexColor("#B8CCF7"))
    deck.text(74, 375, "AZURE REGION", 12, BLUE, True)
    deck.card(72, 286, 145, 66, "AKS / services", "Containerized APIs", BLUE, WHITE, 9.5, 7.7)
    deck.card(235, 286, 160, 66, "Regional data", "Object store + queue", BLUE, WHITE, 9.5, 7.7)
    deck.card(72, 198, 145, 66, "Key Vault", "Regional key control", BLUE, WHITE, 9.5, 7.7)
    deck.card(235, 198, 160, 66, "Private links", "ERP / data access", BLUE, WHITE, 9.5, 7.7)

    deck.rounded_box(538, 164, 370, 236, fill=LIGHT_TEAL, stroke=HexColor("#A9DED5"))
    deck.text(560, 375, "AWS REGION", 12, TEAL, True)
    deck.card(558, 286, 145, 66, "EKS / services", "Same container contract", TEAL, WHITE, 9.5, 7.7)
    deck.card(721, 286, 160, 66, "Regional data", "S3 + queue", TEAL, WHITE, 9.5, 7.7)
    deck.card(558, 198, 145, 66, "KMS", "Regional key control", TEAL, WHITE, 9.5, 7.7)
    deck.card(721, 198, 160, 66, "Private links", "ERP / data access", TEAL, WHITE, 9.5, 7.7)

    deck.rounded_box(52, 79, 856, 54, fill=NAVY, stroke=NAVY)
    deck.text(70, 110, "SHARED CONTROL PLANE (TARGET)", 8, HexColor("#9EBBFF"), True)
    deck.text(301, 110, "Policy + identity federation", 8.5, WHITE)
    deck.text(502, 110, "Model / prompt registry", 8.5, WHITE)
    deck.text(701, 110, "Observability + audit", 8.5, WHITE)
    deck.text(70, 91, "MVP today: single-machine Streamlit + SQLite. Multi-cloud, regional deployment, and shared MLOps are proposed, not implemented.", 8.5, HexColor("#D7E1EF"))
    deck.next_slide()


def security_privacy(deck: Deck) -> None:
    deck.header(
        "Security, privacy, and responsible AI",
        "GDPR is a design constraint for the target, not a compliance claim about this local synthetic-data prototype.",
    )
    items = [
        ("Identity", "SSO, role-based access, least privilege, separation of reviewer and operator duties.", BLUE),
        ("Data protection", "TLS in transit, managed encryption keys at rest, regional storage and backups.", TEAL),
        ("Minimization", "Limit invoice fields sent to LLMs; redact identifiers where feasible; prohibit model training on AP data by default.", AMBER),
        ("Retention", "Define purpose, retention schedules, deletion, legal hold, and data-subject request handling.", RED),
        ("Auditability", "Record source hash, model/prompt versions, tool calls, reconciliation evidence, reviewer action, and outcome.", BLUE),
        ("Human control", "No autonomous payment; approved dispute send is separate from invoice resolution; ERP remains payment authority.", TEAL),
    ]
    positions = [(50, 285), (350, 285), (650, 285), (50, 139), (350, 139), (650, 139)]
    for (title, body, accent), (x, y) in zip(items, positions, strict=True):
        deck.card(x, y, 260, 122, title, body, accent, WHITE, 10.5, 8.35)
    deck.text(50, 78, "Before real data: DPIA / DPO review, regional threat model, vendor DPA, access testing, retention approval, and legal validation.", 8.4, MUTED)
    deck.next_slide()


def mlops_evaluation(deck: Deck) -> None:
    deck.header(
        "Evaluation and MLOps operating model",
        "Use synthetic evaluation to verify implementation; require representative adjudicated data before operational claims.",
    )
    phases = [
        ("OFFLINE", "Versioned labeled set\nField extraction checks\nMatch precision / recall\nPrompt + tool regression"),
        ("SHADOW", "Read-only ERP references\nCompare to AP decisions\nMeasure false matches\nReviewer disagreement"),
        ("CONTROLLED", "Human-approved actions\nMonitor queue + latency\nTrack vendor outcomes\nRollback by version"),
    ]
    for i, (title, body) in enumerate(phases):
        x = 52 + i * 292
        deck.card(x, 274, 260, 122, title, body, [BLUE, TEAL, AMBER][i], WHITE, 11, 8.5)
        if i < 2:
            deck.arrow(x + 263, 333, x + 288, 333, BLUE)
    deck.rounded_box(52, 122, 856, 106, fill=LIGHT_BLUE, stroke=HexColor("#B8CCF7"))
    deck.text(72, 202, "OBSERVE", 9, BLUE, True)
    deck.text(150, 202, "Parse failure rate", 8.7, INK)
    deck.text(300, 202, "Mismatch precision / recall", 8.7, INK)
    deck.text(512, 202, "Review / dispute aging", 8.7, INK)
    deck.text(718, 202, "Cost per processed invoice", 8.7, INK)
    deck.text(72, 174, "ALERT", 9, RED, True)
    deck.paragraph(
        150, 174, 720,
        "Extraction drift, changing vendor formats, rising false-match rate, latency, queue backlog, model/provider errors, and unexpected tool behavior.",
        8.7, MUTED, leading=13,
    )
    deck.text(72, 140, "MVP: deterministic synthetic tests and an offline mock mode. Shared model registry, drift pipeline, and production telemetry are future work.", 8.2, MUTED)
    deck.next_slide()


def cost_scale(deck: Deck) -> None:
    deck.header(
        "Scale and cost: measure before committing",
        "At 1 million invoices/month, design around burst capacity and cost per resolved invoice, not average throughput alone.",
    )
    deck.rounded_box(52, 307, 245, 104, fill=NAVY, stroke=NAVY)
    deck.text(75, 374, "1,000,000 / MONTH", 10, HexColor("#9EBBFF"), True)
    deck.text(75, 337, "~0.39 / SECOND", 20, WHITE, True)
    deck.text(75, 319, "30-day average; peak is higher", 8, HexColor("#C4CFDF"))
    deck.card(
        330, 307, 578, 104, "COST MODEL",
        "Monthly cost = document extraction + LLM tokens + workflow compute + ERP/API calls + storage/retention + observability + operations.",
        BLUE, WHITE, 11, 9,
    )
    levers = [
        ("Avoid unnecessary LLM calls", "Deterministic extraction and matching; use LLMs for bounded planning or explanation."),
        ("Right-size model work", "Measure tokens and latency by path; reserve larger models for justified exceptions."),
        ("Scale regionally", "Autoscale workers on queue depth; use idempotent jobs and backpressure."),
        ("Control retention", "Apply lifecycle policies to source documents, logs, and evaluation artifacts."),
    ]
    for i, (title, body) in enumerate(levers):
        x = 52 + (i % 2) * 438
        y = 179 - (i // 2) * 99
        deck.card(x, y, 405, 78, title, body, [TEAL, BLUE, AMBER, RED][i], WHITE, 9.5, 7.8)
    deck.text(52, 55, "No dollar estimate without agreed cloud region, model, OCR method, retention, peak factor, and support assumptions.", 8.3, MUTED)
    deck.next_slide()


def rollout_tradeoffs(deck: Deck) -> None:
    deck.header(
        "Trade-offs and phased rollout",
        "Prove decision quality and controls before expanding automation or geography.",
    )
    phases = [
        ("0  PROTOTYPE", "Synthetic sources\nLocal SQLite\nRule-based matching\nSimulated actions", BLUE),
        ("1  SHADOW", "One AP unit\nRead-only ERP\nGold-label real cases\nNo vendor contact", TEAL),
        ("2  CONTROLLED", "Human approval\nERP-native payment\nEmail sandbox\nRegional controls", AMBER),
        ("3  EXPAND", "Country-by-country\nScale + SLOs\nRAG / KG if justified\nContinuous audit", RED),
    ]
    for i, (title, body, accent) in enumerate(phases):
        x = 50 + i * 220
        deck.card(x, 286, 198, 120, title, body, accent, WHITE, 10, 8.4)
        if i < 3:
            deck.arrow(x + 200, 345, x + 216, 345, BLUE)
    deck.rounded_box(50, 119, 860, 122, fill=NAVY, stroke=NAVY)
    deck.text(72, 213, "KEY TRADE-OFFS", 9, HexColor("#9EBBFF"), True)
    deck.paragraph(
        72, 190, 810,
        "LangGraph over a free-form agent swarm: explicit state, routing, and human interrupts are easier to audit. Deterministic matching over an LLM decision: repeatable, testable, and safer for money movement. Local SQLite over cloud services: fast MVP iteration, but not a production multi-region store.",
        9.2, WHITE, leading=14,
    )
    deck.text(72, 142, "GO / NO-GO: independently adjudicated data, agreed risk thresholds, privacy/legal review, ERP authorization model, tested fail-safe behavior, and measured peak cost.", 8.5, HexColor("#D7E1EF"))
    deck.next_slide()


def main() -> None:
    deck = Deck(OUTPUT)
    title_slide(deck)
    deck.slide += 1
    executive_summary(deck)
    architecture_overview(deck)
    ingestion_data(deck)
    matching_evaluation(deck)
    workflow_control(deck)
    rag_kg_roadmap(deck)
    multicloud_target(deck)
    security_privacy(deck)
    mlops_evaluation(deck)
    cost_scale(deck)
    rollout_tradeoffs(deck)
    deck.finish()
    print(f"Created {OUTPUT}")


if __name__ == "__main__":
    main()
