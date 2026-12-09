from __future__ import annotations

import os
from pathlib import Path
import tempfile

# Point test run to an isolated temporary SQLite DB before importing `app.main`
_tmp_dir = tempfile.mkdtemp(prefix="arena_stf_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp_dir) / 'test_arena.db'}"

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app.services.pdf_generator import generate_commercial_trade_pdf  # noqa: E402


def _login(client: TestClient, identifier: str, password: str) -> str:
    res = client.post("/api/auth/login", json={"identifier": identifier, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_end_to_end_registration_approval_trade_folder_whatif_consultation_and_pdf():
    with TestClient(app) as client:
        # 1. Bilingual validation check on legal registration without organization_name
        bad_reg = client.post(
            "/api/auth/register",
            json={
                "person_type": "legal",
                "organization_name": "",
                "first_name": "رضا",
                "last_name": "علوی",
                "national_or_passport_id": "AB123456",
                "country_code": "+98",
                "phone": "9127778899",
                "email": "reza@alavi-petro.ir",
                "password": "Password123!",
                "activity_sector": "petrochemical",
                "wants_consultation": False,
                "accepted_terms": True,
            },
        )
        assert bad_reg.status_code == 422
        detail = bad_reg.json()["detail"]
        assert "نام شرکت" in detail["message_fa"]
        assert "Organization" in detail["message_en"]

        # 2. Valid registration (Legal entity + Consultation Request)
        reg = client.post(
            "/api/auth/register",
            json={
                "person_type": "legal",
                "organization_name": "پتروشیمی ستاره خلیج",
                "first_name": "رضا",
                "last_name": "علوی",
                "national_or_passport_id": "1290045612",
                "country_code": "+98",
                "phone": "09127778899",
                "email": "reza@alavi-petro.ir",
                "password": "Password123!",
                "activity_sector": "petrochemical",
                "wants_consultation": True,
                "consultation_topic": "مشاوره صادرات متانول CFR",
                "consultation_details": "بررسی شرایط بارنامه و بیمه",
                "accepted_terms": True,
            },
        )
        assert reg.status_code == 201, reg.text
        reg_data = reg.json()
        user_token = reg_data["access_token"]
        sub_id = reg_data["user"]["subscription_id"]
        cons_id = reg_data["consultation_request_id"]
        assert reg_data["user"]["subscription_status"] == "pending"
        assert cons_id is not None

        # 3. Pending user cannot create cases yet (403)
        blocked = client.get("/api/cases", headers={"Authorization": f"Bearer {user_token}"})
        assert blocked.status_code == 403

        # 4. Admin logs in and approves subscription
        admin_token = _login(client, "admin@arena-petro.ir", "Arena@2026!")
        app_res = client.post(
            f"/api/admin/subscriptions/{sub_id}/approve",
            json={"note": "تأیید مدارک حقوقی شرکت"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert app_res.status_code == 200
        assert app_res.json()["status"] == "approved"

        # 5. User logs in using PHONE number + tests Forgot/Reset Password flow
        phone_login = client.post(
            "/api/auth/login",
            json={"identifier": "+989127778899", "password": "Password123!"},
        )
        assert phone_login.status_code == 200

        forgot = client.post("/api/auth/forgot", json={"email": "reza@alavi-petro.ir"})
        assert forgot.status_code == 200
        reset_tok = forgot.json()["demo_reset_token"]
        reset_res = client.post(
            "/api/auth/reset",
            json={"token": reset_tok, "new_password": "NewPassword456!"},
        )
        assert reset_res.status_code == 200
        user_token = _login(client, "reza@alavi-petro.ir", "NewPassword456!")

        # 6. Advisor sees consultation request and responds; user sees updated status
        advisor_token = _login(client, "advisor@arena-petro.ir", "Arena@2026!")
        resp_cons = client.post(
            f"/api/consultations/{cons_id}/respond",
            json={"status": "answered", "advisor_response": "پیشنهاد می‌شود بازرسی SGS مبدأ درج شود."},
            headers={"Authorization": f"Bearer {advisor_token}"},
        )
        assert resp_cons.status_code == 200
        my_cons = client.get("/api/consultations", headers={"Authorization": f"Bearer {user_token}"}).json()
        assert any(c["id"] == cons_id and c["status"] == "answered" for c in my_cons)

        # 7. Tenant isolation: approved user cannot view specialist's seeded case #1
        iso_res = client.get("/api/cases/1", headers={"Authorization": f"Bearer {user_token}"})
        assert iso_res.status_code == 403

        # 8. User creates a new Trade Case & uploads Invoice (25,000 kg), Packing List (25,500 kg), B/L (25,000 kg)
        case_res = client.post(
            "/api/cases",
            json={
                "title": "محموله تستی اوره صادراتی",
                "counterparty": "Gulf Petro Trading",
                "commodity": "Granular Urea",
                "incoterms": "CFR",
                "currency": "USD",
            },
            headers={"Authorization": f"Bearer {user_token}"},
        )
        assert case_res.status_code == 201
        case_id = case_res.json()["id"]

        inv_pdf = generate_commercial_trade_pdf(
            "COMMERCIAL INVOICE", "Test",
            [("Invoice No", "INV-10"), ("Gross Weight", "25,000 kg"), ("HS Code", "3102.10.00"), ("Total Value", "USD 100,000")],
        )
        pl_pdf = generate_commercial_trade_pdf(
            "PACKING LIST", "Test",
            [("Packing List No", "PL-10"), ("Gross Weight", "25,500 kg"), ("HS Code", "3102.10.00")],
        )
        bl_pdf = generate_commercial_trade_pdf(
            "BILL OF LADING", "Test",
            [("B/L No", "BL-10"), ("Gross Weight", "25,000 kg"), ("HS Code", "3102.10.00")],
        )

        for dtype, pdf_data in [("invoice", inv_pdf), ("packing_list", pl_pdf), ("bill_of_lading", bl_pdf)]:
            up = client.post(
                f"/api/cases/{case_id}/documents",
                data={"doc_type": dtype},
                files={"file": (f"{dtype}.pdf", pdf_data, "application/pdf")},
                headers={"Authorization": f"Bearer {user_token}"},
            )
            assert up.status_code == 201, up.text

        risk_before = client.get(f"/api/cases/{case_id}/risk", headers={"Authorization": f"Bearer {user_token}"}).json()
        assert risk_before["total_score"] >= 20
        assert any(b["field_key"] == "gross_weight" for b in risk_before["breakdown"])

        # 9. What-If Simulation lowers risk score and reports resolved_count == 1 without permanent mutation
        whatif = client.post(
            f"/api/cases/{case_id}/whatif",
            json={"query_text": "اگر وزن Packing List اصلاح شود چه می‌شود؟", "apply_permanently": False},
            headers={"Authorization": f"Bearer {user_token}"},
        )
        assert whatif.status_code == 200
        sim = whatif.json()["simulation"]
        assert sim["simulated_score"] < sim["previous_score"]
        assert sim["resolved_count"] >= 1

        # 10. Manual field edit (`PATCH /api/fields/{id}`) triggers automatic recalculation & logs AuditLog
        ext = client.get(f"/api/cases/{case_id}/extraction", headers={"Authorization": f"Bearer {user_token}"}).json()
        pl_doc = next(d for d in ext["documents"] if d["doc_type"] == "packing_list")
        pl_gw_field = next(f for f in pl_doc["fields"] if f["field_key"] == "gross_weight")

        patch_res = client.patch(
            f"/api/fields/{pl_gw_field['id']}",
            json={"value": "25,000 kg"},
            headers={"Authorization": f"Bearer {user_token}"},
        )
        assert patch_res.status_code == 200
        updated_case = patch_res.json()["case"]
        assert updated_case["latest_risk"]["total_score"] < risk_before["total_score"]
        assert not any(d["field_key"] == "gross_weight" for d in updated_case["discrepancies"])
        assert any(log["action"] == "FIELD_MANUALLY_EDITED" for log in updated_case["audit_logs"])

        # 11. Generate Persian PDF Report with embedded Vazirmatn font
        pdf_rep = client.get(
            f"/api/cases/{case_id}/report.pdf?lang=fa",
            headers={"Authorization": f"Bearer {user_token}"},
        )
        assert pdf_rep.status_code == 200
        assert pdf_rep.headers["content-type"] == "application/pdf"
        assert pdf_rep.content.startswith(b"%PDF-")
        assert b"Vazirmatn" in pdf_rep.content

        # 12. Regression test: Proxy strips or overwrites Authorization header while X-Arena-Token is sent
        me_via_arena_hdr = client.get(
            "/api/me",
            headers={
                "Authorization": "Bearer proxy-injected-unrelated-token",
                "X-Arena-Token": user_token,
            },
        )
        assert me_via_arena_hdr.status_code == 200
        assert me_via_arena_hdr.json()["user"]["email"] == "reza@alavi-petro.ir"

        # And preview/PDF via ?access_token= works even if proxy injects Authorization header
        pdf_via_query = client.get(
            f"/api/cases/{case_id}/report.pdf?lang=fa&access_token={user_token}",
            headers={"Authorization": "Bearer proxy-injected-unrelated-token"},
        )
        assert pdf_via_query.status_code == 200
