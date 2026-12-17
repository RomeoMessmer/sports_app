def test_legal_details_are_public(app, client, monkeypatch):
    legal = {"name": "Erika Muster", "address": ["Musterweg 1", "12345 Musterstadt"],
             "email": "erika@example.com", "host": "Beispiel GmbH"}
    monkeypatch.setitem(app.config, "LEGAL", legal)
    response = client.get("/home/legal")
    assert response.status_code == 200
    assert response.get_json() == {**legal, "demo": False}
