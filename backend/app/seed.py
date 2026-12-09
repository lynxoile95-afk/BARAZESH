from __future__ import annotations

from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from .config import settings
from .models import (
    ConsultationRequest,
    Deadline,
    Organization,
    RuleDefinition,
    Subscription,
    TradeCase,
    User,
)
from .routers.cases import _ingest_document_into_case
from .security import (
    blind_index,
    encrypt_pii,
    hash_password,
    mask_identifier,
    mask_phone,
    normalize_phone,
)
from .services.case_orchestrator import recalculate_trade_case
from .services.consistency_engine import DEFAULT_RULES
from .services.pdf_generator import generate_commercial_trade_pdf


def generate_sample_pdfs() -> dict[str, bytes]:
    """Generates authentic commercial PDF specimens on disk and returns their bytes."""
    docs: dict[str, bytes] = {}

    docs["sample_invoice_25000kg.pdf"] = generate_commercial_trade_pdf(
        doc_heading="COMMERCIAL INVOICE",
        subtitle="Pardis Petrochemical Export Division — Persian Gulf Hub",
        fields_list=[
            ("Invoice No", "INV-2026-8841"),
            ("Document Date", "2026-11-22"),
            ("Seller", "Pardis Petrochemical Export Co."),
            ("Buyer", "Al-Noor Gulf Chemicals Trading LLC"),
            ("Commodity", "Prilled & Granular Urea 46% Nitrogen"),
            ("HS Code", "3102.10.00"),
            ("Quantity", "25 MT"),
            ("Gross Weight", "25,000 kg"),
            ("Net Weight", "24,800 kg"),
            ("Total Value", "USD 112,500"),
            ("Currency", "USD"),
            ("Incoterms", "CFR Jebel Ali"),
            ("Port of Loading", "Bandar Abbas"),
            ("Port of Discharge", "Jebel Ali"),
        ],
    )

    docs["sample_packing_list_25500kg.pdf"] = generate_commercial_trade_pdf(
        doc_heading="PACKING LIST",
        subtitle="Terminal Bagging & Palletization Dispatch Sheet",
        fields_list=[
            ("Packing List No", "PL-2026-8841"),
            ("Document Date", "2026-11-23"),
            ("Seller", "Pardis Petrochemical Export Co."),
            ("Buyer", "Al-Noor Gulf Chemicals Trading LLC"),
            ("Commodity", "Prilled & Granular Urea 46% Nitrogen"),
            ("HS Code", "3102.10.00"),
            ("Quantity", "25 MT"),
            ("Gross Weight", "25,500 kg"),
            ("Net Weight", "24,800 kg"),
            ("Port of Loading", "Bandar Abbas"),
            ("Port of Discharge", "Jebel Ali"),
        ],
    )

    docs["sample_bill_of_lading_25000kg.pdf"] = generate_commercial_trade_pdf(
        doc_heading="OCEAN BILL OF LADING",
        subtitle=" Strait Maritime Line — Clean On Board",
        fields_list=[
            ("B/L No", "SML-BND-90421"),
            ("Document Date", "2026-11-25"),
            ("Seller", "Pardis Petrochemical Export Co."),
            ("Buyer", "Al-Noor Gulf Chemicals Trading LLC"),
            ("Commodity", "Prilled & Granular Urea 46% Nitrogen"),
            ("HS Code", "3102.10.00"),
            ("Quantity", "25 MT"),
            ("Gross Weight", "25,000 kg"),
            ("Net Weight", "24,800 kg"),
            ("Port of Loading", "Bandar Abbas"),
            ("Port of Discharge", "Jebel Ali"),
        ],
    )

    docs["sample_customs_permit.pdf"] = generate_commercial_trade_pdf(
        doc_heading="CUSTOMS EXPORT DECLARATION / PERMIT",
        subtitle="Single Window Cross-Border Trade Customs Authority",
        fields_list=[
            ("Permit No", "IR-CUS-4058812"),
            ("Document Date", "2026-11-24"),
            ("Seller", "Pardis Petrochemical Export Co."),
            ("Buyer", "Al-Noor Gulf Chemicals Trading LLC"),
            ("Commodity", "Granular Urea Fertilizer"),
            ("HS Code", "3102.90.00"),
            ("Gross Weight", "25,000 kg"),
            ("Total Value", "USD 112,500"),
            ("Currency", "USD"),
            ("Incoterms", "CFR"),
            ("Port of Loading", "Bandar Abbas"),
            ("Port of Discharge", "Port Rashid [scan-blur]"),
        ],
    )

    docs["sample_sales_contract.pdf"] = generate_commercial_trade_pdf(
        doc_heading="PETROCHEMICAL SALES CONTRACT",
        subtitle="Master Spot Supply Agreement — ZAGROUS Verified",
        fields_list=[
            ("Contract No", "CNT-ZAGROUS-2026-44"),
            ("Document Date", "2026-11-15"),
            ("Seller", "Pardis Petrochemical Export Co."),
            ("Buyer", "Al-Noor Gulf Chemicals Trading LLC"),
            ("Commodity", "Prilled & Granular Urea 46% Nitrogen"),
            ("HS Code", "3102.10.00"),
            ("Quantity", "25 MT"),
            ("Gross Weight", "25 MT"),
            ("Total Value", "USD 112,500"),
            ("Currency", "USD"),
            ("Incoterms", "CFR Jebel Ali"),
            ("Port of Loading", "Bandar Abbas"),
            ("Port of Discharge", "Jebel Ali"),
        ],
    )

    for fname, data in docs.items():
        (settings.sample_docs_dir / fname).write_bytes(data)

    return docs


def seed_initial_data(db: Session) -> None:
    """Idempotently seeds dynamic rules, sample PDFs, demo accounts, consultations, and 3 trade cases."""
    sample_pdfs = generate_sample_pdfs()

    if db.query(RuleDefinition).count() == 0:
        for r in DEFAULT_RULES:
            db.add(RuleDefinition(**r))
        db.commit()

    if db.query(User).count() > 0:
        return

    org_espadana = Organization(
        name="پارس پتروتجارت اسپادانا",
        registration_code="10260489120",
        sector="petrochemical",
    )
    org_sepahan = Organization(
        name="پالایش و بازرگانی نفت سپاهان",
        registration_code="10260883411",
        sector="oil",
    )
    org_zagros = Organization(
        name="گاز و میعانات زاگرس جنوبی",
        registration_code="14009921840",
        sector="gas",
    )
    db.add_all([org_espadana, org_sepahan, org_zagros])
    db.flush()

    def _make_user(
        first: str,
        last: str,
        email: str,
        phone: str,
        nid: str,
        role: str,
        sector: str,
        person_type: str = "legal",
        org_id: int | None = None,
        sub_status: str = "approved",
    ) -> User:
        norm_p = normalize_phone(phone)
        u = User(
            person_type=person_type,
            first_name=first,
            last_name=last,
            national_id_encrypted=encrypt_pii(nid),
            national_id_masked=mask_identifier(nid),
            phone_encrypted=encrypt_pii(norm_p),
            phone_masked=mask_phone(norm_p),
            phone_hash=blind_index(norm_p),
            email=email,
            password_hash=hash_password("Arena@2026!"),
            activity_sector=sector,
            role=role,
            organization_id=org_id,
            accepted_terms=True,
        )
        db.add(u)
        db.flush()
        db.add(
            Subscription(
                user_id=u.id,
                organization_id=org_id,
                status=sub_status,
                plan_name="enterprise_trade",
                reviewed_at=datetime.now(timezone.utc) if sub_status == "approved" else None,
            )
        )
        return u

    admin_user = _make_user(
        "کیوان", "صفوی", "admin@arena-petro.ir", "+989131112233", "1270984512", "admin", "petrochemical", "legal", org_espadana.id
    )
    specialist_user = _make_user(
        "سارا", "نقش‌جهانی", "specialist@arena-petro.ir", "+989132223344", "1284451903", "specialist", "petrochemical", "legal", org_espadana.id
    )
    advisor_user = _make_user(
        "دکتر امیرحسین", "مشتاق", "advisor@arena-petro.ir", "+989123334455", "0069182736", "advisor", "oil", "natural", None
    )
    trader_user = _make_user(
        "فرهاد", "زند", "trader@sepahan-oil.ir", "+989134445566", "P98441209", "user", "oil", "legal", org_sepahan.id, "approved"
    )
    pending_user = _make_user(
        "نیلوفر", "بهبهانی", "pending@zagros-gas.ir", "+989175556677", "2298841205", "user", "gas", "legal", org_zagros.id, "pending"
    )
    db.flush()

    # Seed Consultations
    now = datetime.now(timezone.utc)
    db.add_all([
        ConsultationRequest(
            user_id=pending_user.id,
            organization_id=org_zagros.id,
            sector="gas",
            topic="ساختار قرارداد CFR برای صادرات میعانات گازی عسلویه",
            details="نیازمند بررسی شرایط تضمین کیفیت (SGS) و تلرانس بارگیری در بارنامه دریایی هستیم.",
            status="new",
        ),
        ConsultationRequest(
            user_id=specialist_user.id,
            organization_id=org_espadana.id,
            sector="petrochemical",
            topic="تطبیق کد تعرفه اوره گرانول ۴۶٪ در گمرک شهید رجایی و جبل‌علی",
            details="در پیش‌نویس اظهارنامه کد 3102.90 ثبت شده اما اینویس و بارنامه 3102.10 هستند.",
            status="in_review",
            advisor_id=advisor_user.id,
            advisor_response="در حال تطبیق یادداشت‌های توضیحی سیستم هماهنگ‌شده (HS 2022) فصل ۳۱ هستیم.",
        ),
        ConsultationRequest(
            user_id=trader_user.id,
            organization_id=org_sepahan.id,
            sector="oil",
            topic="پوشش ریسک دموراژ در فروش روغن پایه SN500 به هند",
            details="پیشنهاد بند Laytime و تلرانس وزنی در اعتبار اسنادی دیداری.",
            status="answered",
            advisor_id=advisor_user.id,
            advisor_response=(
                "پیشنهاد می‌شود تلرانس وزنی ±۰٫۵٪ در متن LC قید شده و گواهی توزین مستقل بندر مبدأ (Draft Survey) "
                "ملاک تسویه قرار گیرد تا از توقف در بندر ناواشیوا جلوگیری شود."
            ),
            responded_at=now - timedelta(days=1),
        ),
    ])

    # Case 1: Flagship High-Risk Case (Weight 25,000 vs 25,500 + HS Code mismatch + approaching deadline)
    case1 = TradeCase(
        reference_code="STF-2026-101",
        title="صادرات محموله اوره گرانول ۴۶٪ — ترمینال جبل‌علی",
        counterparty="Al-Noor Gulf Chemicals Trading LLC",
        commodity="Prilled & Granular Urea 46% Nitrogen",
        incoterms="CFR",
        currency="USD",
        estimated_value=112500.0,
        status="has_issues",
        owner_user_id=specialist_user.id,
        organization_id=org_espadana.id,
        notes="پرونده دارای مغایرت وزن در Packing List (۲۵٬۵۰۰ کیلوگرم در برابر ۲۵٬۰۰۰ کیلوگرم) و مغایرت کد تعرفه در مجوز است.",
    )
    db.add(case1)
    db.flush()
    _ingest_document_into_case(db, case1, specialist_user, "invoice", "sample_invoice_25000kg.pdf", sample_pdfs["sample_invoice_25000kg.pdf"])
    _ingest_document_into_case(db, case1, specialist_user, "packing_list", "sample_packing_list_25500kg.pdf", sample_pdfs["sample_packing_list_25500kg.pdf"])
    _ingest_document_into_case(db, case1, specialist_user, "bill_of_lading", "sample_bill_of_lading_25000kg.pdf", sample_pdfs["sample_bill_of_lading_25000kg.pdf"])
    _ingest_document_into_case(db, case1, specialist_user, "permit", "sample_customs_permit.pdf", sample_pdfs["sample_customs_permit.pdf"])

    # Case 2: Ready-to-submit Low-Risk Case (demonstrates 50 MT == 50,000 kg unit conversion!)
    case2 = TradeCase(
        reference_code="STF-2026-102",
        title="واردات کاتالیست واحد RFCC پالایشگاه — قرارداد ارزی",
        counterparty="EuroCat Process Catalysts GmbH",
        commodity="Zeolite RFCC Fluid Cracking Catalyst",
        incoterms="CIF",
        currency="EUR",
        estimated_value=420000.0,
        status="ready_to_submit",
        owner_user_id=specialist_user.id,
        organization_id=org_espadana.id,
        notes="تمامی اسناد شامل تبدیل واحد ۵۰ تن در قرارداد به ۵۰٬۰۰۰ کیلوگرم در اسناد حمل کاملاً منطبق هستند.",
    )
    db.add(case2)
    db.flush()
    common_cat = [
        ("Seller", "EuroCat Process Catalysts GmbH"),
        ("Buyer", "Pars PetroTejarat Espadana"),
        ("Commodity", "Zeolite RFCC Fluid Cracking Catalyst"),
        ("HS Code", "3815.19.00"),
        ("Incoterms", "CIF"),
        ("Port of Loading", "Hamburg"),
        ("Port of Discharge", "Bandar Imam Khomeini"),
    ]
    inv_c2 = generate_commercial_trade_pdf(
        "COMMERCIAL INVOICE", "EuroCat GmbH",
        [("Invoice No", "EC-9910"), ("Document Date", "2026-11-18"), ("Quantity", "50 MT"), ("Gross Weight", "50,000 kg"), ("Net Weight", "48,500 kg"), ("Total Value", "EUR 420,000"), ("Currency", "EUR")] + common_cat,
    )
    pl_c2 = generate_commercial_trade_pdf(
        "PACKING LIST", "EuroCat GmbH",
        [("Packing List No", "PL-EC-9910"), ("Document Date", "2026-11-18"), ("Quantity", "50 MT"), ("Gross Weight", "50,000 kg"), ("Net Weight", "48,500 kg")] + common_cat,
    )
    bl_c2 = generate_commercial_trade_pdf(
        "BILL OF LADING", "Hapag-Lloyd",
        [("B/L No", "HLCU-HAM-7721"), ("Document Date", "2026-11-20"), ("Quantity", "50 MT"), ("Gross Weight", "50,000 kg"), ("Net Weight", "48,500 kg")] + common_cat,
    )
    cnt_c2 = generate_commercial_trade_pdf(
        "SALES CONTRACT", "Supply Frame Agreement",
        [("Contract No", "CNT-EC-2026"), ("Document Date", "2026-11-05"), ("Quantity", "50 MT"), ("Gross Weight", "50 MT"), ("Total Value", "EUR 420,000"), ("Currency", "EUR")] + common_cat,
    )
    _ingest_document_into_case(db, case2, specialist_user, "invoice", "eurocat_invoice.pdf", inv_c2)
    _ingest_document_into_case(db, case2, specialist_user, "packing_list", "eurocat_packing_list.pdf", pl_c2)
    _ingest_document_into_case(db, case2, specialist_user, "bill_of_lading", "eurocat_bl.pdf", bl_c2)
    _ingest_document_into_case(db, case2, specialist_user, "contract", "eurocat_contract.pdf", cnt_c2)
    # Mark shipment deadline completed on Case 2 so it has 0 risk points
    for dl in db.query(Deadline).filter(Deadline.case_id == case2.id).all():
        if dl.days_remaining <= 7:
            dl.status = "completed"
    recalculate_trade_case(db, case2)

    # Case 3: Corporate Trader User's Case (Medium Risk — demonstrates tenant isolation!)
    case3 = TradeCase(
        reference_code="STF-2026-103",
        title="فروش صادراتی روغن پایه SN500 — بندر مومبای",
        counterparty="Bharat BaseOil Imports Pvt Ltd",
        commodity="Group I Base Oil SN500",
        incoterms="FOB",
        currency="USD",
        estimated_value=685000.0,
        status="has_issues",
        owner_user_id=trader_user.id,
        organization_id=org_sepahan.id,
        notes="بارنامه دریایی هنوز توسط خط کشتیرانی صادر نشده و مبلغ پیش‌فاکتور با قرارداد اختلاف جزئی دارد.",
    )
    db.add(case3)
    db.flush()
    inv_c3 = generate_commercial_trade_pdf(
        "COMMERCIAL INVOICE", "Sepahan Oil Export",
        [
            ("Invoice No", "SEP-500-21"),
            ("Document Date", "2026-11-24"),
            ("Seller", "Sepahan Oil Refining & Trading"),
            ("Buyer", "Bharat BaseOil Imports Pvt Ltd"),
            ("Commodity", "Group I Base Oil SN500"),
            ("HS Code", "2710.19.81"),
            ("Gross Weight", "1,000,000 kg"),
            ("Total Value", "USD 692,000"),
            ("Currency", "USD"),
            ("Incoterms", "FOB"),
        ],
    )
    cnt_c3 = generate_commercial_trade_pdf(
        "SALES CONTRACT", "Sepahan Oil Export",
        [
            ("Contract No", "SEP-CNT-88"),
            ("Document Date", "2026-11-12"),
            ("Seller", "Sepahan Oil Refining & Trading"),
            ("Buyer", "Bharat BaseOil Imports Pvt Ltd"),
            ("Commodity", "Group I Base Oil SN500"),
            ("HS Code", "2710.19.81"),
            ("Gross Weight", "1,000 MT"),
            ("Total Value", "USD 685,000"),
            ("Currency", "USD"),
            ("Incoterms", "FOB"),
        ],
    )
    _ingest_document_into_case(db, case3, trader_user, "invoice", "sepahan_sn500_invoice.pdf", inv_c3)
    _ingest_document_into_case(db, case3, trader_user, "contract", "sepahan_sn500_contract.pdf", cnt_c3)

    db.commit()
