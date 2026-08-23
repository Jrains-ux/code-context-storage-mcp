from dataclasses import dataclass

COMMIT="a" * 40

@dataclass(frozen=True)
class Fixture:
    context: dict; nodes: list; edges: list; evidence: list; accepted_mapping: dict; candidate_mapping: dict; changes: list; request_artifacts: dict

def build_fixture():
    context={"repository_id":"fixture-repo","target_commit":COMMIT}
    evidence=[{"evidence_id":"ev-1","target_commit":COMMIT},{"evidence_id":"ev-2","target_commit":COMMIT}]
    nodes=[{"node_id":"n-1","target_commit":COMMIT},{"node_id":"n-2","target_commit":COMMIT}]
    edges=[{"edge_id":"e-1","from_node_id":"n-1","to_node_id":"n-2","target_commit":COMMIT}]
    accepted={"mapping_id":"m-accepted","status":"accepted","target_commit":COMMIT}
    candidate={"mapping_id":"m-candidate","status":"candidate","target_commit":COMMIT}
    changes=[{"status":kind,"path":path} for kind,path in (("A","new.py"),("M","changed.py"),("D","old.py"),("R","renamed.py"))]
    return Fixture(context,nodes,edges,evidence,accepted,candidate,changes,{"nodes":nodes,"edges":edges,"evidence":evidence})

def phase_statuses(external_transport=False):
    phases=[]
    for phase in range(5): phases.append({"phase":phase,"status":"passed","input_artifacts":["fixture"],"tool_calls":[],"output_artifacts":["fixture"],"operation_id":"fixture-operation","snapshot_id":"fixture-snapshot","evidence_refs":["ev-1"],"next_action":"continue"})
    phases.append({"phase":5,"status":"passed" if external_transport else "blocked","reason":None if external_transport else "external publication transport is not configured","next_action":"publish" if external_transport else "configure_provider_transport"})
    return phases
