from tests.fixtures.phase_0_4_fixture import build_fixture, phase_statuses

def test_fixture_has_version_bound_facts_and_evidence():
    fixture=build_fixture(); assert fixture.context == {"repository_id":"fixture-repo","target_commit":"a"*40}; assert fixture.accepted_mapping["status"]=="accepted"; assert fixture.candidate_mapping["status"]=="candidate"; assert all(item["target_commit"]=="a"*40 for item in fixture.evidence)
def test_phase_five_is_blocked_without_transport(): assert phase_statuses()[-1] == {"phase":5,"status":"blocked","reason":"external publication transport is not configured","next_action":"configure_provider_transport"}
