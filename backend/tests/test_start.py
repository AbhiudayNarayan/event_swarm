def test_app_starts_and_answers(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"status": "Backend is running!"}


def test_uploaded_files_are_not_published(client):
    assert client.get("/uploads/participants.csv").status_code == 404
