"""Check the handoff: stops the run when the member before this step does not give what the member after it takes."""
from __future__ import annotations

from ..logic_conscientia_steps import contract_feeds
from ..schemas_conscientia_steps import StepInput, StepOutput, StepProblem

STEP_ID = "contract-validator"
NAME = "Check the handoff"
KIND = "check"  # the data of the member before it goes on to the member after it
INPUT_CONTRACT, OUTPUT_CONTRACT = "contract", "label"
READS_TASK = "It compares what the box before it gives with what the box after it takes."
ROLE = ("Conscientia step: checks that the member before it gives the kind of data the member after it takes, and stops "
        "the run when it doesn't; a short task such as 'Check the handoff' is enough")
SUMMARY = ("Conscientia step: checks that the box before it gives the kind of data the box after it takes, and "
           "stops the run when it doesn't.")


def run(step: StepInput) -> StepOutput:
    """Each record is one handoff: {"producer", "output_contract", "consumer", "input_contract", "also_takes"?}."""
    if not step.data:
        raise StepProblem("There is no handoff to check: this step needs a member before it and one after it.")
    problems = []
    for handoff in step.data:
        gives, takes = handoff.get("output_contract") or "", handoff.get("input_contract") or ""
        if not gives or not takes:
            problems.append(f"{handoff.get('producer')} -> {handoff.get('consumer')}: a contract is missing.")
        elif not contract_feeds(gives, takes, handoff.get("also_takes") or ()):
            problems.append(f"{handoff.get('consumer')} needs '{takes}', but {handoff.get('producer')} gives '{gives}'.")
    if problems:
        return StepOutput(False, "Contract mismatch: " + " ".join(problems) + " Fix the squad's arrows.",
                          output_contract=OUTPUT_CONTRACT, data=({"label": "FAIL"},), halt=True)
    checked = "; ".join(f"{handoff['producer']} gives {handoff['output_contract']}, {handoff['consumer']} takes "
                        f"{handoff['input_contract']}" for handoff in step.data)
    return StepOutput(True, f"PASS: {checked}.", output_contract=OUTPUT_CONTRACT, data=({"label": "PASS"},))
