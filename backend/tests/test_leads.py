from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.normalize import phone_key, website_key

URL = "/api/v1/leads"


def names(client, **params):
    return [l["business_name"] for l in client.get(URL, params=params).json()["items"]]


@pytest.mark.parametrize("value", ["08031234567", "0803 123 4567", "+234 803 123 4567",
                                   "2348031234567", "+234 (0)803-123-4567", "00234 803 123 4567",
                                   "8031234567"])
def test_nigerian_numbers_share_one_key(value):
    assert phone_key(value) == "2348031234567"


def test_invalid_numbers_and_shared_hosts():
    for value in ("abc", "123", "12345678", ""):
        assert phone_key(value) is None
    assert phone_key("+44 20 7946 0958") == "442079460958"
    assert website_key("https://www.Ade.com/menu") == "ade.com"
    assert website_key("https://facebook.com/ade") != website_key("https://facebook.com/bola")
    assert website_key("https://facebook.com") is None


def test_create_and_read(client, make_lead):
    lead = make_lead(email="Hi@Ade.com", website_url="ade.com", next_follow_up_date="2099-01-01")
    assert lead["email"] == "hi@ade.com"
    assert lead["website_url"] == "https://ade.com"
    assert lead["status"] == "new" and lead["created_at"]
    assert client.get(f"{URL}/{lead['id']}").json()["next_follow_up_date"] == "2099-01-01"
    assert client.get(f"{URL}/999").status_code == 404


@pytest.mark.parametrize("body", [
    {}, {"business_name": "   "}, {"business_name": "A", "email": "nope"},
    {"business_name": "A", "phone": "call me"}, {"business_name": "A", "website_url": "javascript:alert(1)"},
    {"business_name": "A", "social_url": "ftp://x.com"}, {"business_name": "A", "status": "won"},
    {"business_name": "A", "unknown_field": 1}, {"business_name": "A", "consent_status": "opted_in"},
    {"business_name": "A", "next_follow_up_date": "2000-01-01"},
])
def test_invalid_input_is_rejected(client, body):
    assert client.post(URL, json=body).status_code == 422
    assert client.get(URL).json()["total"] == 0


def test_partial_update_changes_only_what_is_sent(client, make_lead):
    lead = make_lead(city="Enugu", notes="keep me")
    updated = client.patch(f"{URL}/{lead['id']}", json={"contact_person": "Ada"}).json()
    assert (updated["contact_person"], updated["city"], updated["notes"]) == ("Ada", "Enugu", "keep me")
    assert updated["business_name"] == "Ade Bakery"
    assert client.patch(f"{URL}/{lead['id']}", json={"business_name": ""}).status_code == 422


def test_consent_is_dated(client, make_lead):
    lead = make_lead()
    updated = client.patch(f"{URL}/{lead['id']}",
                           json={"consent_status": "opted_in", "consent_source": "Web form"}).json()
    assert updated["consent_at"]


@pytest.mark.parametrize("first,second", [
    ({"phone": "08031234567"}, {"phone": "+234 803 123 4567"}),
    ({"phone": "08031234567"}, {"whatsapp": "2348031234567"}),
    ({"whatsapp": "08031234567"}, {"phone": "08031234567"}),
    ({"email": "a@ade.com"}, {"email": "A@ADE.com"}),
])
def test_exact_duplicates_are_always_blocked(client, make_lead, first, second):
    make_lead(**first)
    response = client.post(URL, json={"business_name": "Other", **second, "allow_possible_duplicate": True})
    assert response.status_code == 409
    assert response.json()["code"] == "duplicate"


@pytest.mark.parametrize("first,second", [
    ({"city": "Enugu"}, {"business_name": "ade  BAKERY!", "city": "enugu"}),
    ({"website_url": "https://ade.com"}, {"business_name": "Branch", "website_url": "www.ade.com/lagos"}),
])
def test_possible_duplicates_warn_but_can_be_saved(client, make_lead, first, second):
    make_lead(**first)
    body = {"business_name": "Ade Bakery", **second}
    response = client.post(URL, json=body)
    assert response.json()["code"] == "possible_duplicate"
    assert client.post(URL, json={**body, "allow_possible_duplicate": True}).status_code == 201


def test_update_cannot_create_a_duplicate(client, make_lead):
    make_lead(phone="08031234567")
    other = make_lead(business_name="Other")
    response = client.patch(f"{URL}/{other['id']}", json={"whatsapp": "08031234567"})
    assert response.status_code == 409


def test_one_lead_may_use_the_same_number_twice(make_lead):
    make_lead(phone="08031234567", whatsapp="08031234567")


def test_simultaneous_creates_cannot_both_succeed(client):
    def create(field):
        with TestClient(app, cookies=client.cookies) as other:
            return other.post(URL, json={"business_name": field, field: "08031234567"}).status_code
    # Different columns, so only the advisory lock (not a unique index) can stop this.
    for _ in range(5):
        with ThreadPoolExecutor(2) as pool:
            assert sorted(pool.map(create, ["phone", "whatsapp"])) == [201, 409]
        lead = client.get(URL).json()["items"][0]
        client.delete(f"{URL}/{lead['id']}")
        client.post(f"{URL}/{lead['id']}/erase", json={"confirm_name": lead["business_name"]})


def test_search_filter_sort_and_pages(client, make_lead):
    make_lead(business_name="Alpha Foods", industry="Food", city="Enugu", state="Enugu",
              phone="08031234567", status="qualified")
    make_lead(business_name="beta Clinic", industry="Health", city="Ikeja", state="Lagos",
              website_status="no_website")
    make_lead(business_name="Gamma Foods", industry="food", city="Ikeja", state="Lagos")
    assert names(client, search="clinic") == ["beta Clinic"]
    assert names(client, search="+2348031234567") == ["Alpha Foods"]
    assert names(client, search="%") == [] and names(client, search="_") == []
    assert names(client, industry="FOOD", state="Lagos") == ["Gamma Foods"]
    assert names(client, city="ikeja", website_status="no_website") == ["beta Clinic"]
    assert names(client, status="qualified") == ["Alpha Foods"]
    assert names(client, sort="business_name", direction="asc") == ["Alpha Foods", "beta Clinic", "Gamma Foods"]
    page = client.get(URL, params={"page": 2, "page_size": 2, "sort": "business_name", "direction": "asc"}).json()
    assert page["total"] == 3 and [i["business_name"] for i in page["items"]] == ["Gamma Foods"]
    assert client.get(URL, params={"page_size": 1000}).status_code == 422
    assert client.get(URL, params={"sort": "password_hash"}).status_code == 422


def test_delete_archives_and_can_be_restored(client, make_lead):
    lead = make_lead(phone="08031234567")
    assert client.delete(f"{URL}/{lead['id']}").status_code == 204
    assert names(client) == [] and names(client, archived=True) == ["Ade Bakery"]
    assert client.patch(f"{URL}/{lead['id']}", json={"notes": "x"}).status_code == 409
    # Still counts as a duplicate, so it cannot be silently re-added.
    again = client.post(URL, json={"business_name": "Again", "phone": "08031234567"}).json()
    assert again["matches"][0]["archived"] is True
    assert client.post(f"{URL}/{lead['id']}/restore").status_code == 200
    assert names(client) == ["Ade Bakery"]


def test_permanent_erase_is_guarded_and_removes_history(client, make_lead):
    lead = make_lead()
    erase = f"{URL}/{lead['id']}/erase"
    client.post("/api/v1/outreach", json={"lead_id": lead["id"], "body": "hi"})
    assert client.post(erase, json={"confirm_name": "Ade Bakery"}).status_code == 409
    client.delete(f"{URL}/{lead['id']}")
    assert client.post(erase, json={"confirm_name": "wrong"}).status_code == 422
    assert client.post(erase, json={"confirm_name": "ade bakery"}).status_code == 204
    assert client.get("/api/v1/outreach").json()["total"] == 0
    assert "Ade Bakery" not in client.get("/api/v1/dashboard").text


def upload(client, text, **params):
    return client.post(f"{URL}/import", params=params, files={"file": ("leads.csv", text.encode("utf-8-sig"))})


def test_csv_preview_saves_nothing_and_matches_the_import(client, make_lead):
    make_lead(phone="08031234567", city="Enugu")
    text = ("Business Name,Phone Number,City,Lead Status\n"
            "New Co,08099999999,Lagos,Qualified\n"
            "Same number,08031234567,Lagos,\n"
            "New Co twice,08099999999,Lagos,\n"
            "Ade Bakery,,Enugu,\n"
            ",08011111111,,\n"
            "Bad phone,abc,,\n")
    preview = upload(client, text).json()
    assert preview["created"] == 1
    assert [s["type"] for s in preview["skipped"]] == ["duplicate", "duplicate", "possible_duplicate",
                                                       "invalid", "invalid"]
    assert client.get(URL).json()["total"] == 1
    assert upload(client, text, dry_run=False).json()["created"] == 1
    assert client.get(URL).json()["total"] == 2
    assert names(client, status="qualified") == ["New Co"]
    assert upload(client, text, dry_run=False, include_possible=True).json()["created"] == 1


@pytest.mark.parametrize("content,status", [
    (b"", 422), (b"name_of_thing\nx\n", 422), (b"business_name,name\na,b\n", 422),
    (b"business_name\n\xff\xfe\x00", 422), (b"business_name\n" + b"a" * (2 * 1024 * 1024), 413),
])
def test_bad_files_are_refused(client, content, status):
    response = client.post(f"{URL}/import", files={"file": ("x.csv", content)})
    assert response.status_code == status


def test_export_is_filtered_and_blocks_spreadsheet_formulas(client, make_lead):
    make_lead(business_name="=HYPERLINK(1)", city="Lagos", phone="+2348031234567")
    make_lead(business_name="Elsewhere", city="Enugu")
    text = client.get(f"{URL}/export", params={"city": "Lagos"}).text
    assert "'=HYPERLINK(1)" in text and "'+2348031234567" in text
    assert "Elsewhere" not in text


def test_an_export_can_be_imported_again(client, make_lead):
    lead = make_lead(business_name="@Shop", phone="+2348031234567", status="interested")
    exported = client.get(f"{URL}/export").text.lstrip("﻿")
    client.delete(f"{URL}/{lead['id']}")
    client.post(f"{URL}/{lead['id']}/erase", json={"confirm_name": "@Shop"})
    assert upload(client, exported, dry_run=False).json()["created"] == 1
    saved = client.get(URL).json()["items"][0]
    assert (saved["business_name"], saved["phone"], saved["status"]) == ("@Shop", "+2348031234567", "interested")
