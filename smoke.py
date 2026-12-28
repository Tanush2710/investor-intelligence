"""Isolated integration check. No credentials, external API or persistent database."""

import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import httpx
import pymupdf
from fastapi.testclient import TestClient

with tempfile.TemporaryDirectory() as tmp:
    os.environ.update(
        DATABASE_URL=f"sqlite:///{tmp}/test.db",
        APP_PASSWORD="test",
        GEMINI_API_KEY="unused-host-key",
    )
    import gemini_app as server

    with TestClient(server.app, base_url="https://testserver") as client:
        assert client.get("/health").status_code == 200
        assert client.get("/").status_code == 401
        client.auth = ("demo", "test")
        assert client.get("/").status_code == 200
        key = "AQ.test-key-visitor-one"  # Synthetic authorization key, not a credential.
        payload = {"question": "Revenue?", "company": "Test", "year": 2024}
        assert client.post("/api/chat", json=payload).status_code == 400
        assert client.post("/api/upload").status_code == 400
        client.headers["X-Gemini-Key"] = "AQ.invalid key with spaces"
        assert client.post("/api/chat", json=payload).status_code == 400
        client.headers["X-Gemini-Key"] = key
        with pymupdf.open() as pdf:
            pdf.new_page().insert_text((50, 50), "Revenue USD 10 million for 2024.")
            binary = pdf.tobytes()
        from ipo_analysis import Period, ReportExtraction
        def sample_period(year, revenue, net_income, cash_flow):
            return Period(year=year, period="full_year", basis="consolidated",
                          unit="USD million", revenue=revenue, net_income=net_income,
                          operating_income=2, cash_flow=cash_flow, total_assets=20,
                          total_liabilities=10,total_debt=5,equity=10,ebitda=3,
                          current_assets=6,current_liabilities=3,cash_equivalents=2,capex=1,interest_expense=0.5,source_pages=[1])
        result = ReportExtraction(company="Test",document_year=2024,document_type="IPO prospectus",
            summary="Example issuer [PDF p.1]",financials=[sample_period(2023,8,1,1),sample_period(2024,10,2,-1)],
            ipo_facts=["Fresh issue: USD 5 million [PDF p.1]"],growth_drivers=[],risk_factors=[],growth_analysis=[{"category":"Capacity","evidence":"Expansion disclosed","implication":"Execution remains uncertain","source_pages":[1]}],risk_analysis=[{"category":"Invalid citation","evidence":"Invalid","implication":"Invalid","source_pages":[99]}],valuation_analysis=[])
        assert "Hello!" in client.post("/api/chat",json={"question":"hi"}).json()["answer"]
        def gemini_reply(body):
            return httpx.Response(
                200,
                request=httpx.Request("POST", "https://example.test"),
                json={"candidates": [{"content": {"parts": [{"text": body}]}}]},
            )

        files = {"file": ("Annual report arbitrary name.pdf", binary)}
        with patch.object(
            server.httpx, "post", return_value=gemini_reply(result.model_dump_json())
        ) as post:
            for _ in range(2):
                response = client.post("/api/upload", files=files)
                assert response.status_code == 200, response.text
                assert post.call_args.kwargs["headers"] == {"x-goog-api-key": key}
                assert key not in post.call_args.args[0]
                assert key not in str(post.call_args.kwargs["json"])
        reports=client.get("/api/metrics").json()
        assert len(reports)==1
        assert reports[0]["document_type"]=="IPO prospectus"
        assert any(x["label"]=="FY2024 Revenue growth" and x["value"]=="+25.0%" for x in reports[0]["insights"])
        assert any(x["label"]=="FY2024 Cash conversion" for x in reports[0]["insights"])
        assert reports[0]["growth_analysis"][0]["category"]=="Capacity"
        assert not reports[0]["risk_analysis"] and reports[0]["numeric_risks"] and reports[0]["numeric_growth"]
        assert any(x["label"]=="FY2024 Current ratio" and x["value"]=="2.00×" for x in reports[0]["insights"])
        assert reports[0]["source_filename"]=="Annual report arbitrary name.pdf"
        page = client.get("/").text
        assert "10.00 USD million" in page and key not in page and 'id="geminiKey"' in page
        with patch.object(
            server.httpx, "post", return_value=gemini_reply("USD 10 million")
        ) as post:
            assert (
                client.post("/api/chat", json=payload).json()["answer"]
                == "USD 10 million"
            )
            assert post.call_args.kwargs["headers"] == {"x-goog-api-key": key}
            assert "Test 2024 p.1" in str(post.call_args.kwargs["json"])
            assert (
                "Upload"
                in client.post("/api/chat", json={**payload, "year": 2023}).json()[
                    "answer"
                ]
            )
            post.assert_called_once()
        with patch.object(
            server.httpx, "post", return_value=httpx.Response(403, text=key)
        ):
            rejected = client.post("/api/chat", json=payload)
            assert rejected.status_code == 403 and key not in rejected.text
        with TestClient(server.app, base_url="https://testserver") as other:
            other.auth = ("demo", "test")
            assert "10.00 USD million" not in other.get("/").text
            assert other.get("/api/metrics").json() == []
            other.headers["X-Gemini-Key"] = "test-key-visitor-two"
            with patch.object(
                server.httpx,
                "post",
                return_value=gemini_reply(
                    result.model_copy(update={"financials":[sample_period(2024,2,1,1)]}).model_dump_json()
                ),
            ) as post:
                assert (
                    "Upload" in other.post("/api/chat", json=payload).json()["answer"]
                )
                post.assert_not_called()
                assert other.post("/api/upload", files=files).status_code == 200
                assert post.call_args.kwargs["headers"] == {
                    "x-goog-api-key": "test-key-visitor-two"
                }
                assert "2.00 USD million" in other.get("/").text
            assert "10.00 USD million" in client.get("/").text
        with TestClient(server.app,base_url="https://testserver") as general:
            general.auth=("demo","test")
            general.get("/")
            general.headers["X-Gemini-Key"]=key
            with patch.object(server.httpx,"post",return_value=gemini_reply("General explanation")) as post:
                assert general.post("/api/chat",json={"question":"What is ROE?","mode":"general","company":"Missing"}).json()["answer"]=="General explanation"
                assert "No uploaded evidence" in str(post.call_args.kwargs["json"])
        assert key.encode() not in Path(tmp, "test.db").read_bytes()
    # Check distinct upstream errors without logging or returning a credential.
    from fastapi import HTTPException
    for status, expected, message in [
        (400, 502, "HTTP 400"),
        (404, 502, "model is not available"),
        (429, 429, "quota reached"),
        (503, 502, "HTTP 503"),
    ]:
        with patch.object(server.httpx, "post", return_value=httpx.Response(status, text=key)) as post:
            try:
                server.generate("test", key=key, visitor=str(status), structured=True)
            except HTTPException as exc:
                assert exc.status_code == expected and message in exc.detail and key not in exc.detail
            else:
                raise AssertionError("Expected a Gemini error")
            assert "temperature" not in post.call_args.kwargs["json"]["generationConfig"]
            assert "responseJsonSchema" in post.call_args.kwargs["json"]["generationConfig"]
    # A large text PDF with more than 400 pages is accepted.
    with TestClient(server.app,base_url="https://testserver") as big:
        big.auth=("demo","test")
        big.get("/")
        big.headers["X-Gemini-Key"]=key
        with pymupdf.open() as pdf:
            for i in range(405):
                pdf.new_page().insert_text((50,50),"Revenue 2024 10; net profit 2; cash flow -1.")
            large=pdf.tobytes()
        with patch.object(server.httpx,"post",return_value=gemini_reply(result.model_dump_json())):
            assert big.post("/api/upload",files={"file":("large RHP.pdf",large)}).status_code==200
        assert big.get("/api/metrics").json()[0]["page_count"]==405
    from ipo_analysis import derive
    assert not derive([sample_period(2024,10,2,1).model_copy(update={"unit":None})])
    server.db.dispose()
print("Smoke checks passed")
