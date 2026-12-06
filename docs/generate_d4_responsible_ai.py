from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas


PAGE_W = 960
PAGE_H = 540
OUTPUT = Path(__file__).with_name("D4-responsible-ai-brief.pdf")

NAVY = HexColor("#0B1220")
INK = HexColor("#172033")
MUTED = HexColor("#5B677A")
BLUE = HexColor("#2563EB")
TEAL = HexColor("#0F9D8A")
AMBER = HexColor("#D97706")
PALE = HexColor("#F4F7FB")
WHITE = HexColor("#FFFFFF")
LINE = HexColor("#D8E0EB")
LIGHT_BLUE = HexColor("#EAF1FF")
LIGHT_TEAL = HexColor("#E6F7F4")
LIGHT_AMBER = HexColor("#FFF4DF")


def wrap_text(text: str, font: str, size: float, width: float) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if current and stringWidth(candidate, font, size) > width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def draw_paragraph(
    page: canvas.Canvas,
    text: str,
    x: float,
    y: float,
    width: float,
    size: float = 9.2,
    color=MUTED,
    leading: float = 11.6,
) -> float:
    page.setFillColor(color)
    page.setFont("Helvetica", size)
    for line in wrap_text(text, "Helvetica", size, width):
        page.drawString(x, y, line)
        y -= leading
    return y


def draw_card(
    page: canvas.Canvas,
    x: float,
    y: float,
    title: str,
    current: str,
    production: str,
    accent,
    width: float = 424,
    height: float = 180,
) -> None:
    page.setFillColor(WHITE)
    page.setStrokeColor(LINE)
    page.setLineWidth(0.8)
    page.roundRect(x, y, width, height, 12, stroke=1, fill=1)
    page.setFillColor(accent)
    page.roundRect(x, y, 5, height, 2, stroke=0, fill=1)

    left = x + 17
    text_width = width - 34
    page.setFillColor(INK)
    page.setFont("Helvetica-Bold", 12)
    page.drawString(left, y + height - 23, title)

    current_label_y = y + height - 46
    page.setFillColor(TEAL)
    page.setFont("Helvetica-Bold", 7.5)
    page.drawString(left, current_label_y, "PROTOTYPE")
    current_end = draw_paragraph(
        page,
        current,
        left,
        current_label_y - 15,
        text_width,
        size=8.9,
        leading=10.7,
    )

    production_label_y = min(current_end - 5, y + 78)
    page.setFillColor(AMBER)
    page.setFont("Helvetica-Bold", 7.5)
    page.drawString(left, production_label_y, "BEFORE PRODUCTION")
    draw_paragraph(
        page,
        production,
        left,
        production_label_y - 15,
        text_width,
        size=8.9,
        leading=10.7,
    )


def draw_header(
    page: canvas.Canvas,
    slide_number: int,
    title: str,
    subtitle: str,
) -> None:
    page.setFillColor(PALE)
    page.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)
    page.setFillColor(BLUE)
    page.setFont("Helvetica-Bold", 8)
    page.drawString(46, 511, "SMARTPAY AP  /  D4 RESPONSIBLE AI")
    page.setFillColor(INK)
    page.setFont("Helvetica-Bold", 23)
    page.drawString(46, 478, title)
    draw_paragraph(
        page,
        subtitle,
        46,
        457,
        PAGE_W - 92,
        size=9,
        color=MUTED,
        leading=11,
    )
    page.setStrokeColor(LINE)
    page.line(46, 39, PAGE_W - 46, 39)
    page.setFillColor(MUTED)
    page.setFont("Helvetica", 7.5)
    page.drawString(46, 24, "Prototype evidence is synthetic; production controls are recommendations.")
    page.drawRightString(PAGE_W - 46, 24, f"D4  /  {slide_number:02d}")


def controls_and_boundaries(page: canvas.Canvas) -> None:
    draw_header(
        page,
        1,
        "Decision controls, fairness, and privacy",
        "The prototype uses synthetic data and simulated actions. It does not claim production fairness, GDPR compliance, or deployment readiness.",
    )
    cards = [
        (
            46,
            261,
            "Fairness & decision quality",
            "Explicit PO/GRN rules produce named checks and mismatch reasons. The 100-case synthetic evaluation does not establish fairness or real-world accuracy.",
            "Measure false-match and review rates by supplier, currency, country, language, and document quality using independently labeled data. Investigate disparities and provide an appeal path.",
            BLUE,
        ),
        (
            490,
            261,
            "Privacy & security",
            "Included documents and ERP references are synthetic. Workflow state is stored in a local SQLite database; do not add real supplier data or credentials to the repository.",
            "Define lawful purpose, minimize and redact fields, encrypt data, restrict role-based access, manage secrets, set retention/deletion rules, and assess residency and subprocessors.",
            TEAL,
        ),
        (
            46,
            69,
            "Human oversight & safe actions",
            "Mismatches pause for review. Approve-draft records only a simulated email; hold/reject require a comment. Payment and email actions are simulations.",
            "Never let an LLM authorize payment. Use least privilege, allowlisted actions, separation of duties, explicit approval thresholds, and safe escalation for uncertainty.",
            AMBER,
        ),
        (
            490,
            69,
            "Transparency & recourse",
            "Reviewers see deterministic check results and mismatch explanations. Draft text is reviewable; no opaque model score releases funds.",
            "Show source evidence and rule versions, label generated text, support reviewer correction and contest, and make explanations accessible and localized.",
            BLUE,
        ),
    ]
    for x, y, title, current, production, accent in cards:
        draw_card(page, x, y, title, current, production, accent)
    page.showPage()


def operations_and_governance(page: canvas.Canvas) -> None:
    draw_header(
        page,
        2,
        "Auditability, monitoring, and operations",
        "These controls are required before processing real invoices, connecting an ERP, deploying to cloud, or enabling real payment/email integrations.",
    )
    cards = [
        (
            46,
            261,
            "Audit trail",
            "SQLite persists workflow outcomes and reviewer decisions, but the prototype has no immutable, complete audit log. Active LangGraph checkpoints are in memory.",
            "Record source IDs/hashes, extracted evidence, rule/prompt/model versions, results, reviewer identity/time/comment, and approved action. Protect log integrity and enforce access and retention.",
            BLUE,
        ),
        (
            490,
            261,
            "Model-operations monitoring",
            "Tests cover controlled synthetic cases and mock agents; there is no production telemetry or deployed model service.",
            "Monitor extraction failures, false negatives, review/override rates by relevant data slices, drift, tool/schema violations, latency, and cost. Set alert thresholds and assign owners.",
            TEAL,
        ),
        (
            46,
            69,
            "Change & incident management",
            "The matcher is deterministic, not trained ML. No model registry, deployment pipeline, cloud operations, or rollback process is implemented.",
            "Version data, rules, prompts, and models. Evaluate changes offline and in staging; require sign-off, canary, rollback, incident containment, and a way to pause automation.",
            AMBER,
        ),
        (
            490,
            69,
            "GDPR & governance",
            "The project has no live ERP/cloud integration and does not certify GDPR compliance. Synthetic metrics are not production evidence.",
            "Before launch, complete DPIA and data-flow review; define controller/processor roles, lawful basis, subject-rights handling, retention, breach response, transfer controls, and residency.",
            BLUE,
        ),
    ]
    for x, y, title, current, production, accent in cards:
        draw_card(page, x, y, title, current, production, accent)
    page.showPage()


def generate_brief(output_path: Path = OUTPUT) -> None:
    page = canvas.Canvas(str(output_path), pagesize=(PAGE_W, PAGE_H))
    page.setTitle("SmartPay AP - D4 Responsible AI Brief")
    page.setAuthor("SmartPay AP case study")
    controls_and_boundaries(page)
    operations_and_governance(page)
    page.save()


if __name__ == "__main__":
    generate_brief()
