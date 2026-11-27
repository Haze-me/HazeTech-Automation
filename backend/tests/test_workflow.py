"""Outreach, follow-ups, dashboard, analytics and the inbox."""
from datetime import timedelta

from app.models import Conversation, ConversationMessage, FollowUp, Lead
from app.services.timeutils import now, today

API = "/api/v1"


def draft(client, lead_id, **extra):
    response = client.post(f"{API}/outreach", json={"lead_id": lead_id, "body": "Hello & welcome #1", **extra})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def lead_now(client, lead_id):
    return client.get(f"{API}/leads/{lead_id}").json()


def test_a_draft_and_its_whatsapp_link_do_not_count_as_contact(client, make_lead):
    lead = make_lead(phone="08031234567")
    message = draft(client, lead["id"])
    link = client.get(f"{API}/outreach/{message}/whatsapp-link").json()
    assert link["url"] == "https://wa.me/2348031234567?text=Hello%20%26%20welcome%20%231"
    assert link["number_source"] == "phone number"
    assert lead_now(client, lead["id"])["status"] == "new"
    assert client.get(f"{API}/analytics").json()["contacted"] == 0
    assert client.patch(f"{API}/outreach/{message}", json={"body": "Edited"}).json()["body"] == "Edited"


def test_marking_sent_updates_the_lead_but_never_claims_delivery(client, make_lead):
    lead = make_lead()
    message = draft(client, lead["id"])
    sent = client.post(f"{API}/outreach/{message}/mark-sent", json={}).json()
    assert (sent["status"], sent["response_status"], sent["delivery_status"]) == ("sent_manually", "awaiting", None)
    updated = lead_now(client, lead["id"])
    assert updated["status"] == "contacted" and updated["last_contacted_at"]
    assert client.post(f"{API}/outreach/{message}/mark-sent", json={}).status_code == 409
    assert client.patch(f"{API}/outreach/{message}", json={"body": "rewrite"}).status_code == 409
    assert client.delete(f"{API}/outreach/{message}").status_code == 409


def test_sent_time_may_be_past_but_not_future(client, make_lead):
    lead = make_lead()
    future = (now() + timedelta(days=1)).isoformat()
    first = draft(client, lead["id"])
    assert client.post(f"{API}/outreach/{first}/mark-sent", json={"sent_at": future}).status_code == 422
    assert client.post(f"{API}/outreach/{first}/mark-sent", json={"sent_at": "2026-01-01T10:00:00"}).status_code == 422
    assert client.post(f"{API}/outreach/{first}/mark-sent",
                       json={"sent_at": "2026-01-01T10:00:00+01:00"}).status_code == 200


def test_do_not_contact_and_opted_out_are_enforced(client, make_lead):
    for index, flags in enumerate(({"do_not_contact": True}, {"consent_status": "opted_out"})):
        lead = make_lead(business_name=f"Lead {index}", phone=f"0803123456{index}", **flags)
        message = draft(client, lead["id"])
        assert client.get(f"{API}/outreach/{message}/whatsapp-link").status_code == 409
        assert client.post(f"{API}/outreach/{message}/mark-sent", json={}).status_code == 409
        assert lead_now(client, lead["id"])["last_contacted_at"] is None


def test_recording_and_undoing_a_reply(client, make_lead):
    lead = make_lead()
    message = draft(client, lead["id"])
    url = f"{API}/outreach/{message}/response"
    assert client.put(url, json={"response_status": "replied"}).status_code == 409
    client.post(f"{API}/outreach/{message}/mark-sent", json={})
    client.put(url, json={"response_status": "replied"})
    assert lead_now(client, lead["id"])["status"] == "replied"
    assert client.get(f"{API}/analytics").json()["response_rate"] == 100.0
    client.put(url, json={"response_status": "no_response"})
    assert lead_now(client, lead["id"])["status"] == "contacted"
    assert client.get(f"{API}/analytics").json()["replied"] == 0


def test_saved_template_is_personalised(client, make_lead):
    lead = make_lead(city="Enugu", website_status="no_website")
    auto = client.get(f"{API}/outreach/suggestion/{lead['id']}").json()
    assert "couldn't find a dedicated website for Ade Bakery" in auto["body"]
    client.put(f"{API}/settings/business", json={
        "business_name": "HazeTech", "sender_name": "Sam",
        "message_template": "Hi {greeting_name} in {city}, {sender_name} at {my_business}. {unknown}"})
    saved = client.get(f"{API}/outreach/suggestion/{lead['id']}", params={"kind": "saved"}).json()
    assert saved["body"] == "Hi there in Enugu, Sam at HazeTech. {unknown}"


def follow(client, bucket):
    return client.get(f"{API}/follow-ups", params={"bucket": bucket}).json()


def test_follow_up_buckets_and_previous_interaction(client, make_lead, db):
    lead = make_lead()
    db.add(FollowUp(lead_id=lead["id"], due_date=today() - timedelta(days=2), notes="late"))
    db.commit()
    for days in (0, 3):
        client.post(f"{API}/follow-ups", json={"lead_id": lead["id"],
                                               "due_date": str(today() + timedelta(days=days))})
    message = draft(client, lead["id"])
    client.post(f"{API}/outreach/{message}/mark-sent", json={})
    result = follow(client, "overdue")
    assert result["counts"] == {"overdue": 1, "today": 1, "upcoming": 1, "completed": 0, "pending": 3}
    assert "Hello & welcome" in result["items"][0]["previous_interaction"]
    assert lead_now(client, lead["id"])["next_follow_up_date"] == str(today() - timedelta(days=2))
    assert client.get(f"{API}/dashboard").json()["followups_due"] == 2


def test_complete_reschedule_and_cancel(client, make_lead):
    lead = make_lead(next_follow_up_date=str(today()))
    item = follow(client, "today")["items"][0]["id"]
    later = str(today() + timedelta(days=5))
    assert client.patch(f"{API}/follow-ups/{item}", json={"due_date": "2000-01-01"}).status_code == 422
    assert client.patch(f"{API}/follow-ups/{item}", json={"due_date": later}).json()["due_date"] == later
    done = client.post(f"{API}/follow-ups/{item}/complete",
                       json={"outcome": "Spoke", "next_due_date": later}).json()
    assert done["status"] == "completed" and done["completed_at"]
    assert client.post(f"{API}/follow-ups/{item}/complete", json={}).status_code == 409
    assert follow(client, "completed")["total"] == 1
    upcoming = follow(client, "upcoming")["items"][0]["id"]
    client.post(f"{API}/follow-ups/{upcoming}/cancel")
    assert lead_now(client, lead["id"])["next_follow_up_date"] is None


def test_a_failed_completion_changes_nothing(client, make_lead):
    make_lead(next_follow_up_date=str(today()))
    item = follow(client, "today")["items"][0]["id"]
    response = client.post(f"{API}/follow-ups/{item}/complete", json={"next_due_date": "2000-01-01"})
    assert response.status_code == 422
    assert follow(client, "today")["total"] == 1


def test_editing_the_lead_date_moves_the_follow_up(client, make_lead):
    lead = make_lead(next_follow_up_date=str(today()))
    later = str(today() + timedelta(days=9))
    client.patch(f"{API}/leads/{lead['id']}", json={"next_follow_up_date": later})
    result = follow(client, "pending")
    assert result["total"] == 1 and result["items"][0]["due_date"] == later


def test_dashboard_and_analytics_come_from_records(client, make_lead):
    empty = client.get(f"{API}/dashboard").json()
    assert [empty[k] for k in ("total_leads", "new_leads", "contacted_leads", "interested_prospects",
                               "converted_clients", "followups_due")] == [0] * 6
    assert client.get(f"{API}/analytics").json()["conversion_rate"] == 0.0

    make_lead(business_name="A", industry="Food", state="Lagos")
    make_lead(business_name="B", industry="food", state="lagos", status="contacted")
    make_lead(business_name="C", industry="Health", status="proposal_sent")
    make_lead(business_name="D", status="converted")
    gone = make_lead(business_name="E", status="converted")
    client.delete(f"{API}/leads/{gone['id']}")

    d = client.get(f"{API}/dashboard").json()
    assert (d["total_leads"], d["new_leads"], d["contacted_leads"], d["interested_prospects"],
            d["converted_clients"]) == (4, 1, 3, 2, 1)
    month = f"{today():%Y-%m}"
    assert d["lead_acquisition"][-1] == {"month": month, "added": 4, "converted": 1}
    assert len(d["lead_acquisition"]) == 6 and d["recent_activities"]

    a = client.get(f"{API}/analytics").json()
    # Converting does not imply a formal proposal was sent.
    assert (a["contacted"], a["replied"], a["proposals_sent"], a["converted"]) == (3, 2, 1, 1)
    assert (a["response_rate"], a["conversion_rate"]) == (66.7, 25.0)
    assert {"name": "Food", "count": 2} in a["by_industry"]
    assert {"name": "Lagos", "count": 2} in a["by_state"]
    assert len(a["monthly_outreach"]) == 12


def test_correcting_a_wrong_status_removes_it_from_the_numbers(client, make_lead):
    lead = make_lead(status="converted")
    client.patch(f"{API}/leads/{lead['id']}", json={"status": "contacted"})
    a = client.get(f"{API}/analytics").json()
    assert (a["converted"], a["interested"], a["contacted"]) == (0, 0, 1)


def test_months_follow_nigerian_time(client, make_lead, db):
    lead = make_lead()
    message = draft(client, lead["id"])
    # 23:30 UTC on the last day of a month is already the next month in Lagos.
    first = today().replace(day=1)
    previous_last = first - timedelta(days=1)
    client.post(f"{API}/outreach/{message}/mark-sent",
                json={"sent_at": f"{previous_last}T23:30:00+00:00"})
    row = client.get(f"{API}/analytics").json()["monthly_outreach"][-1]
    assert row == {"month": f"{first:%Y-%m}", "recorded": 1, "replies": 0}


def test_inbox_is_empty_and_cannot_send(client):
    listing = client.get(f"{API}/conversations").json()
    assert listing == {"items": [], "connected": False}
    assert client.post(f"{API}/conversations/1/reply", json={"body": "hi"}).status_code == 503
    assert client.post(f"{API}/conversations", json={}).status_code == 405


def test_inbox_reads_stored_records_and_searches(client, db):
    conversation = Conversation(contact_name="Test Contact", phone="2348000000000", last_message_at=now())
    conversation.messages.append(ConversationMessage(
        direction="inbound", body="Test message", sent_at=now(), provider_message_id="test-1"))
    db.add(conversation)
    db.commit()
    assert len(client.get(f"{API}/conversations", params={"search": "test"}).json()["items"]) == 1
    assert client.get(f"{API}/conversations", params={"search": "nobody"}).json()["items"] == []
    detail = client.get(f"{API}/conversations/{conversation.id}").json()
    assert detail["messages"][0]["body"] == "Test message"
