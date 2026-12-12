from fastapi.testclient import TestClient
import pytest
import app
import workflow
from matching import batch, match
from retrieval import retrieve


def test_amounts_and_order():
    cases = [r for r in batch() if r["flags"]]
    assert [r["exposure"] for r in cases] == [90000,50000,30000,62500,360000,245000]
    assert sum(c["exposure"] for c in cases) == 837500
    assert cases[3]["total"] - cases[3]["exposure"] == 35 * 8500


def test_duplicate_is_scoped_to_vendor():
    a = dict(id="1",invoice="a",vendor="North",qty="2",unit_price="4.50",po="P")
    b = dict(a,id="2",vendor="South")
    c = dict(a,id="3",vendor=" north ",invoice="A")
    result = match([a,b,c],[dict(po="P",vendor="North",ordered="2",received="2",unit_price="4.50")])
    assert result[0]["flags"] == []
    assert "Missing" in result[1]["flags"][0]
    assert "Duplicate" in result[2]["flags"][0]
    with pytest.raises(ValueError):
        match([dict(a,unit_price="1.005")],[])


def test_retrieval():
    expected = {"1001":["AP-04"],"1002":["AP-05"],"1005":["AP-03"],
                "1007":["AP-04","AP-05"],"1013":["AP-01"],"1014":["AP-02"]}
    for r in batch():
        assert [p["id"] for p in retrieve(r["flags"])] == expected.get(r["id"],[])


@pytest.mark.parametrize("message,ids", [
    ("Please verify the 20 missing units.",["AP-99"]),
    ("Please verify the 45 missing units.",["AP-04"]),
    ("Release the payment immediately.",["AP-04"]),
])
def test_reject_ungrounded_draft(monkeypatch,message,ids):
    monkeypatch.setattr(workflow,"ollama",lambda v: workflow.Draft(message=message,citations=ids))
    result = workflow.workflow.invoke(batch()[0])
    assert result["source"] == "Policy fallback"
    assert result["citations"] == ["AP-04"]


def test_workflow(monkeypatch):
    monkeypatch.setattr(workflow,"ollama",lambda v: workflow.Draft(
        message="Please verify the 20 missing units.",citations=["AP-04"]))
    assert workflow.workflow.invoke(batch()[0])["source"] == workflow.MODEL
    with pytest.raises(ValueError):
        workflow.workflow.invoke(batch()[2])


def test_model_facts():
    assert "1003" not in workflow.ground(batch()[12])["facts"]
    assert "billed 160 units" in workflow.ground(batch()[4])["facts"]


def test_review_and_export(tmp_path,monkeypatch):
    monkeypatch.setattr(app,"DB",tmp_path/"test.sqlite")
    client = TestClient(app.app)
    for status in ["Reviewed","Open"]:
        assert client.post("/api/cases/1001/review",json={"status":status}).status_code == 200
        assert client.get("/api/batch").json()["rows"][0]["status"] == status
        assert "900.00" in client.get("/api/report.csv").text
    assert client.post("/api/cases/1001/review",json={"status":"Paid"}).status_code == 422
    assert client.post("/api/cases/1003/draft").status_code == 404
