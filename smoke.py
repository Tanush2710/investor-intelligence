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

        def gemini_reply(body):
            return httpx.Response(
                200,
                request=httpx.Request("POST", "https://example.test"),
                json={"candidates": [{"content": {"parts": [{"text": body}]}}]},
            )

        files = {"file": ("2024_Test.pdf", binary)}
        with patch.object(
            server.httpx, "post", return_value=gemini_reply(result.model_dump_json())
        ) as post:
            for _ in range(2):
                response = client.post("/api/upload", files=files)
                assert response.status_code == 200, response.text
                assert post.call_args.kwargs["headers"] == {"x-goog-api-key": key}
                assert key not in post.call_args.args[0]
                assert key not in str(post.call_args.kwargs["json"])
        assert len(client.get("/api/metrics").json()) == 1
        page = client.get("/").text
        assert "USD 10 million" in page and key not in page and 'id="geminiKey"' in page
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
            assert "USD 10 million" not in other.get("/").text
            assert other.get("/api/metrics").json() == []
            other.headers["X-Gemini-Key"] = "test-key-visitor-two"
            with patch.object(
                server.httpx,
                "post",
                return_value=gemini_reply(
                    result.model_copy(
                        update={"revenue": "USD 2 million"}
                    ).model_dump_json()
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
                assert "USD 2 million" in other.get("/").text
            assert "USD 10 million" in client.get("/").text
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
    server.db.dispose()
print("Smoke checks passed")
