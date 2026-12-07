# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Who hears about which event of an acceptance (C5): the recipient rules, without a database."""

import re
from types import SimpleNamespace
from unittest import mock

import pytest
from django.template.loader import render_to_string

from plane.utils.approval import notifications as rules
from plane.utils.approval.notifications import (
    APPROVED,
    CORRECTIONS_REQUESTED,
    DELEGATED,
    DIRECT,
    RACI,
    STEP_APPROVED,
    STEP_UNLOCKED,
    VERSION_ADDED,
    correction_excerpt,
    direct_recipients,
    email_preference_allows,
    merge_events,
    visible_user_ids,
)

pytestmark = pytest.mark.unit

# the worked example: who approves which step
APPROVERS = {"tresc": "anna", "prawne": "bartek", "brand": "celina", "prepress": "darek", "wlasciciel": "owner"}
OWNERS = {"owner", "boss"}
SUBSCRIBERS = {"fan", "anna"}


def recipients(event, step_ids=()):
    return direct_recipients(
        event, owner_ids=OWNERS, approver_by_step=APPROVERS, step_ids=step_ids, subscriber_ids=SUBSCRIBERS
    )


class TestDirectRecipients:
    def test_a_new_version_goes_to_the_approvers_of_the_steps_that_need_approval(self):
        assert recipients(VERSION_ADDED, ["tresc", "prepress"]) == {"anna": ["tresc"], "darek": ["prepress"]}

    def test_a_step_that_keeps_its_approval_is_not_asked_again(self):
        assert recipients(VERSION_ADDED, ["prawne"]) == {"bartek": ["prawne"]}

    def test_one_approver_of_several_steps_is_told_once_with_all_of_them(self):
        approvers = {"a": "anna", "b": "anna", "c": "bartek"}

        found = direct_recipients(VERSION_ADDED, owner_ids=(), approver_by_step=approvers, step_ids=["a", "b", "c"])

        assert found == {"anna": ["a", "b"], "bartek": ["c"]}

    def test_an_unlocked_step_goes_to_its_approver_only(self):
        assert recipients(STEP_UNLOCKED, ["brand"]) == {"celina": ["brand"]}

    def test_a_step_that_no_longer_exists_is_skipped(self):
        assert recipients(STEP_UNLOCKED, ["removed"]) == {}

    def test_corrections_go_to_the_owners_and_every_approver_not_to_subscribers(self):
        assert set(recipients(CORRECTIONS_REQUESTED)) == {"owner", "boss", "anna", "bartek", "celina", "darek"}

    def test_the_approval_goes_to_the_owners_the_approvers_and_the_subscribers(self):
        assert set(recipients(APPROVED)) == {"owner", "boss", "anna", "bartek", "celina", "darek", "fan"}

    def test_a_step_approved_goes_to_nobody_directly(self):
        assert recipients(STEP_APPROVED, ["tresc"]) == {}


class TestMergeEvents:
    def test_the_person_who_acted_is_told_nothing(self):
        direct = {CORRECTIONS_REQUESTED: recipients(CORRECTIONS_REQUESTED)}

        merged = merge_events(direct, {}, {}, actor_id="anna")

        assert "anna" not in merged
        assert set(merged) == {"owner", "boss", "bartek", "celina", "darek"}

    def test_a_person_who_qualifies_for_several_events_hears_the_most_important(self):
        direct = {
            VERSION_ADDED: {"anna": ["tresc"]},
            STEP_UNLOCKED: {"anna": ["tresc"], "bartek": ["prawne"]},
            APPROVED: {"anna": []},
        }

        merged = merge_events(direct, {}, {})

        assert merged == {
            "anna": (APPROVED, DIRECT, []),
            "bartek": (STEP_UNLOCKED, DIRECT, ["prawne"]),
        }

    def test_corrections_outrank_a_new_version_and_a_new_version_outranks_an_unlocked_step(self):
        direct = {
            CORRECTIONS_REQUESTED: {"x": []},
            VERSION_ADDED: {"x": ["a"], "y": ["b"]},
            STEP_UNLOCKED: {"y": ["b"], "z": ["c"]},
        }

        merged = merge_events(direct, {}, {})

        assert {user: entry[0] for user, entry in merged.items()} == {
            "x": CORRECTIONS_REQUESTED,
            "y": VERSION_ADDED,
            "z": STEP_UNLOCKED,
        }

    def test_a_department_member_is_told_through_their_role_with_the_steps_of_the_event(self):
        merged = merge_events({}, {VERSION_ADDED: {"dept"}}, {VERSION_ADDED: ["tresc", "prawne"]})

        assert merged == {"dept": (VERSION_ADDED, RACI, ["tresc", "prawne"])}

    def test_a_person_who_is_addressed_directly_is_not_told_again_as_a_department(self):
        merged = merge_events({VERSION_ADDED: {"anna": ["tresc"]}}, {VERSION_ADDED: {"anna", "dept"}}, {})

        assert merged["anna"] == (VERSION_ADDED, DIRECT, ["tresc"])
        assert merged["dept"][1] == RACI

    def test_the_actor_is_not_told_as_a_department_either(self):
        assert merge_events({}, {APPROVED: {"anna"}}, {}, actor_id="anna") == {}

    def test_ids_may_be_uuids(self):
        import uuid

        user = uuid.uuid4()
        assert merge_events({APPROVED: {user: []}}, {}, {}, actor_id=user) == {}
        assert str(user) in merge_events({APPROVED: {user: []}}, {}, {})


class TestVisibility:
    def see(self, candidates, **given):
        base = {"restricted_guest_ids": (), "workspace_admin_ids": (), "creator_id": None, "participant_ids": ()}
        return visible_user_ids(candidates, **{**base, **given})

    def test_everyone_sees_the_work_item_where_guests_see_everything(self):
        assert self.see(["a", "b"]) == {"a", "b"}

    def test_a_guest_who_sees_only_their_own_work_items_does_not_see_it(self):
        assert self.see(["member", "guest"], restricted_guest_ids=["guest"]) == {"member"}

    def test_unless_they_created_it(self):
        assert self.see(["guest"], restricted_guest_ids=["guest"], creator_id="guest") == {"guest"}

    def test_or_approve_or_own_the_acceptance(self):
        found = self.see(["g1", "g2", "g3"], restricted_guest_ids=["g1", "g2", "g3"], participant_ids=["g1", "g2"])

        assert found == {"g1", "g2"}

    def test_or_are_a_workspace_admin(self):
        assert self.see(["guest"], restricted_guest_ids=["guest"], workspace_admin_ids=["guest"]) == {"guest"}

    def test_ids_of_different_types_compare_by_their_text(self):
        import uuid

        user = uuid.uuid4()
        assert self.see([str(user)], restricted_guest_ids=[user]) == set()
        assert self.see([user], restricted_guest_ids=[user], participant_ids=[str(user)]) == {str(user)}


class TestEmailPreferences:
    def preference(self, **given):
        base = {"property_change": False, "state_change": False, "issue_completed": False, "comment": True}
        return SimpleNamespace(**{**base, **given})

    def test_a_person_who_switched_the_kinds_off_gets_no_email(self):
        for event in (VERSION_ADDED, STEP_UNLOCKED, STEP_APPROVED, CORRECTIONS_REQUESTED, APPROVED):
            assert email_preference_allows(self.preference(), event) is False, event

    def test_property_or_state_changes_bring_every_event(self):
        for given in ({"property_change": True}, {"state_change": True}):
            for event in (VERSION_ADDED, STEP_UNLOCKED, STEP_APPROVED, CORRECTIONS_REQUESTED, APPROVED):
                assert email_preference_allows(self.preference(**given), event) is True, (given, event)

    def test_completed_work_items_bring_only_the_final_approval(self):
        preference = self.preference(issue_completed=True)

        assert email_preference_allows(preference, APPROVED) is True
        assert email_preference_allows(preference, CORRECTIONS_REQUESTED) is False
        assert email_preference_allows(preference, VERSION_ADDED) is False

    def test_a_person_without_preferences_gets_no_email(self):
        assert email_preference_allows(None, APPROVED) is False


class TestRaciMapping:
    def test_departments_hear_what_the_matrix_calls_a_request_and_a_decision(self):
        assert rules.RACI_EVENTS[VERSION_ADDED] == ("approval_requested",)
        assert rules.RACI_EVENTS[STEP_APPROVED] == ("approval_decided",)
        assert rules.RACI_EVENTS[CORRECTIONS_REQUESTED] == ("approval_decided",)
        assert set(rules.RACI_EVENTS[APPROVED]) == {"approval_decided", "completed"}

    def test_an_unlocked_step_is_a_message_to_its_approver_alone(self):
        assert rules.RACI_EVENTS[STEP_UNLOCKED] == ()

    def test_every_event_the_matrix_knows_is_one_raci_calls_by_that_name(self):
        from plane.utils.raci_notifications import DEFAULT_MATRIX

        used = {name for names in rules.RACI_EVENTS.values() for name in names}
        assert used <= set(DEFAULT_MATRIX)

    def test_every_event_has_a_priority(self):
        assert set(rules.EVENT_PRIORITY) == set(rules.RACI_EVENTS)


class TestCorrectionExcerpt:
    def test_the_text_is_one_line(self):
        assert correction_excerpt("Cut off\n\nthe  barcode ") == "Cut off the barcode"

    def test_a_long_text_is_cut(self):
        text = correction_excerpt("word " * 400)

        assert len(text) <= rules.MAX_COMMENT_IN_EMAIL
        assert text.endswith("…")

    def test_nothing_stays_nothing(self):
        assert correction_excerpt(None) == ""


class TestTheHook:
    def test_the_task_is_queued_after_the_transaction_commits(self):
        approval = SimpleNamespace(id="approval-1")
        actor = SimpleNamespace(id="user-1")
        version = SimpleNamespace(id="version-1")
        callbacks = []

        with mock.patch.object(rules.transaction, "on_commit", side_effect=callbacks.append):
            rules.queue_approval_notifications(approval, actor, version, [{"event": APPROVED, "step_ids": []}])

        with mock.patch("plane.bgtasks.approval_notification_task.notify_approval_events.delay") as delay:
            assert delay.call_count == 0, "nothing is queued while the transaction is open"
            assert len(callbacks) == 1
            callbacks[0]()

        delay.assert_called_once_with(
            approval_id="approval-1",
            actor_id="user-1",
            version_id="version-1",
            events=[{"event": APPROVED, "step_ids": []}],
        )

    def test_a_broker_that_is_down_does_not_fail_the_change(self):
        callbacks = []
        with mock.patch.object(rules.transaction, "on_commit", side_effect=callbacks.append):
            rules.queue_approval_notifications(
                SimpleNamespace(id="a"), SimpleNamespace(id="u"), None, [{"event": APPROVED, "step_ids": []}]
            )

        with (
            mock.patch(
                "plane.bgtasks.approval_notification_task.notify_approval_events.delay", side_effect=OSError("down")
            ),
            mock.patch.object(rules, "log_exception") as log,
        ):
            callbacks[0]()

        assert log.call_count == 1


def _visible(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<!--.*?-->", "", html, flags=re.S))).strip()


class TestTheEmail:
    def render(self, language, approvals, lead_actor="Jan Kowalski"):
        return render_to_string(
            "emails/notifications/issue-updates.html",
            {
                "email_language": language,
                "lead_actor": lead_actor,
                "data": [],
                "actors_involved": 1,
                "issue": {"issue_identifier": "ACC-7", "name": "Label artwork", "issue_url": "https://x/i"},
                "receiver": {"email": "a@b.c"},
                "issue_url": "https://x/i",
                "user_preference": "https://x/p",
                "comments": [],
                "approvals": approvals,
            },
        )

    def approval(self, event, **extra):
        return {
            "key": f"approval_updates.{event}",
            "actor_detail": {"first_name": "Jan", "last_name": "Kowalski", "avatar_url": ""},
            "actor_name": "Jan Kowalski",
            "version": 2,
            "step": "Brand",
            "comment": "",
            **extra,
        }

    @pytest.mark.parametrize(
        "event", ["version_added", "step_unlocked", "step_approved", "corrections_requested", "approved", "escalated"]
    )
    def test_each_event_is_written_in_the_language_of_the_receiver(self, event):
        polish = _visible(self.render("pl", [self.approval(event)]))
        english = _visible(self.render("en", [self.approval(event)]))

        assert "Akceptacja" in polish and "Approval" in english
        assert not re.search(r"\{(actor|version|step)\}", polish + english)
        assert "approval_updates" not in polish
        assert polish != english
        assert "2" in polish and "2" in english

    def test_a_delegated_step_names_the_person_and_the_step_in_both_languages(self):
        polish = _visible(self.render("pl", [self.approval("delegated")]))
        english = _visible(self.render("en", [self.approval("delegated")]))

        assert "Jan Kowalski delegated the approval step Brand to you." in english
        assert "Jan Kowalski" in polish and "Brand" in polish and polish != english
        assert "approval_updates" not in polish + english

    def test_the_actor_and_the_step_are_named(self):
        text = _visible(self.render("en", [self.approval("step_approved")]))

        assert "Jan Kowalski approved the step Brand on version 2" in text

    def test_the_text_of_a_request_for_corrections_is_shown_escaped(self):
        html = self.render("en", [self.approval("corrections_requested", comment="Fix <b>this</b> & that")])

        assert "Fix &lt;b&gt;this&lt;/b&gt; &amp; that" in html

    def test_an_event_of_the_system_names_nobody_who_made_updates(self):
        text = _visible(self.render("en", [self.approval("escalated", actor_name="")], lead_actor=""))

        assert "has passed (version 2)" in text and "Brand" in text
        assert "Updates were made" not in text

    def test_an_email_without_acceptance_events_has_no_such_box(self):
        text = _visible(self.render("en", []))

        assert "Approval" not in text


class TestDelegated:
    """C8a: the new approver of a handed-over step hears about it; nobody else does."""

    def test_the_event_goes_to_the_approver_the_step_has_now(self):
        assert recipients(DELEGATED, ["brand"]) == {"celina": ["brand"]}

    def test_a_step_that_is_gone_tells_nobody(self):
        assert recipients(DELEGATED, ["removed"]) == {}

    def test_departments_hear_nothing(self):
        assert rules.RACI_EVENTS[DELEGATED] == ()

    def test_the_person_who_delegated_is_never_told(self):
        direct = {DELEGATED: recipients(DELEGATED, ["brand"])}

        assert merge_events(direct, {}, {}, actor_id="celina") == {}
        assert merge_events(direct, {}, {}, actor_id="anna") == {"celina": (DELEGATED, DIRECT, ["brand"])}

    def test_the_event_has_a_place_in_the_priority_list(self):
        assert DELEGATED in rules.EVENT_PRIORITY
