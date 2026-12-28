"""Isolated integration check. No credentials, external API or persistent database."""

import os
import tempfile
from unittest.mock import patch

import pymupdf
from fastapi.testclient import TestClient

with tempfile.TemporaryDirectory() as tmp:
    os.environ.update(DATABASE_URL=f"sqlite:///{tmp}/test.db", APP_PASSWORD="test")
    import gemini_app as server

    with TestClient(server.app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/").status_code == 401
        client.auth = ("demo", "test")
        assert client.get("/").status_code == 200
        with pymupdf.open() as pdf:
            pdf.new_page().insert_text((50, 50), "Revenue USD 10 million for 2024.")
            binary = pdf.tobytes()
        result = server.Metrics(
            revenue="USD 10 million",
            net_income=None,
            operating_income=None,
            cash_flow=None,
            total_assets=None,
            total_liabilities=None,
            growth_drivers=[],
            risk_factors=[],
        )
        with patch.object(server, "generate", return_value=result.model_dump_json()):
            for _ in range(2):
                response = client.post(
                    "/api/upload", files={"file": ("2024_Test.pdf", binary)}
                )
                assert response.status_code == 200, response.text
        assert len(client.get("/api/metrics").json()) == 1
        assert "USD 10 million" in client.get("/").text
        with patch.object(server, "generate", return_value="USD 10 million") as mock:
            payload = {"question": "Revenue?", "company": "Test", "year": 2024}
            assert (
                client.post("/api/chat", json=payload).json()["answer"]
                == "USD 10 million"
            )
            assert "Test 2024 p.1" in mock.call_args.args[0]
            payload["year"] = 2023
            assert "Upload" in client.post("/api/chat", json=payload).json()["answer"]
            mock.assert_called_once()
    server.db.dispose()
print("Smoke checks passed")
