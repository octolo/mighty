"""Email webhook status updates must not reload missive generic links."""

import json

import pytest
from django.contrib.contenttypes.models import ContentType
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from mighty.applications.messenger.choices import (
    MODE_EMAIL,
    STATUS_OPEN,
    STATUS_SENT,
)
from mighty.models import Missive
from octolo.models import (
    Company,
    Contact,
    Meeting,
    MeetingParticipant,
    MeetingType,
)


def _linked_email_missive():
    company = Company.objects.create(denomination='Webhook Query Corp')
    meeting_type = MeetingType.objects.bulk_create([
        MeetingType(group=company, name='Board'),
    ])[0]
    meeting = Meeting.objects.bulk_create([
        Meeting(
            group=company,
            meeting_type=meeting_type,
            named_id='board-webhook',
            date=timezone.now(),
        ),
    ])[0]
    contact = Contact.objects.bulk_create([
        Contact(group=company, last_name='Martin', first_name='Lea'),
    ])[0]
    participant = MeetingParticipant.objects.bulk_create([
        MeetingParticipant(group=company, meeting=meeting, contact=contact),
    ])[0]
    missive = Missive(
        mode=MODE_EMAIL,
        status=STATUS_SENT,
        target='lea.martin@example.com',
        subject='Convocation',
        partner_id='<webhook-query@example.com>',
        content_type=ContentType.objects.get_for_model(MeetingParticipant),
        object_id=participant.pk,
    )
    missive.save()
    return Missive.objects.get(pk=missive.pk)


def _related_lookup_count(queries):
    tables = (
        'octolo_meetingparticipant',
        'octolo_contact',
        'octolo_meeting"',
        'octolo_company',
        'django_content_type',
    )
    return sum(
        1 for query in queries if any(table in query['sql'] for table in tables)
    )


@pytest.mark.django_db
def test_email_webhook_status_update_does_not_reload_generic_links():
    missive = _linked_email_missive()
    assert missive.content_str

    client = Client()
    payload = {
        'event': 'opened',
        'email': missive.target,
        'message-id': missive.partner_id,
    }
    with CaptureQueriesContext(connection) as captured:
        response = client.post(
            '/wbh/messenger/email/',
            data=json.dumps(payload),
            content_type='application/json',
        )

    missive.refresh_from_db()
    assert response.status_code == 200
    assert missive.status == STATUS_OPEN
    assert _related_lookup_count(captured.captured_queries) == 0
    assert len(captured.captured_queries) <= 4
