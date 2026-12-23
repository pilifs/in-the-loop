"""Rebuild the versions behind local resource admissions without running historical code."""
import ast
import hashlib

from . import runner_inventory
from .rules import CLOCK_CONTRACT


# The combinations of jobs/pipeline.py and all workload modules at the runner
# revisions in 73efcaffb19e. Hash whole files in code_digest order and format.
# In these versions Runner.fits charges plan CPUs and at least memoryLimit.
# Verification may reserve more for a build. The two groups have different
# code_files inventories, before and after the export reader joined the runner.
_LEGACY_CORE = {
    "2b0d6cdeb6b7d9ff80d220c2c7a6a3832f1f9d375d8f8b9b1b9cdac16334b77b",
    "3690c429825987343fe4d1c5a8b71b128c87f51c440a3dd855533dbf4a392918",
    "526466241b11ccd47d73647c5036c6b092e98f390518dc9cece7ef6260de77dd",
    "530e8239aec6e0844e3cb7f26eebb9515ebf89bad4762b501b690b6be6c74f0c",
    "534e0ead1512bc5e5785b4571ff45bbe4b32635514ef7a2a835b14c0e243e7a3",
    "62ee1dc81d68b741e1da3558a8b4103575e09df327415e057c7fb130c4502d75",
    "9969a2534baaaf285123173eff09c1848bbec6422ebe63ca87db1330431e725b",
    "a64ec79540ce4114fd9176cd15b0a4ef41e51cf7482532ddf1c878cb00f0d116",
    "c1c9dc2e3497305aadc62dc9b2f9be22d0649c6163c5efd8daa012be6fa89621",
    "d5055eee86f22388239ca7efedaf73991dcd047902ff0915731f61d4ac7eb2e4",
    "e643a2665ea7a766b6ca3bb560253cb8b2319e460c3929ad04331f79169029e4",
    "e8b5f9b659aeeaa8982ae477de40b40cd56ea197abb186eb6aafb8a21a8d727e",
    "ef94b3bbad9222e4aa5f352f47c866d4de59bebd8fc36c4377925ff5cb615397",
    "f15bf0ee1d7f6754f12614490ed93d2e7dc8f8ec1f74f6d9b2e771569db7c9d2",
    "f5b6dd91331214d6e1aaaaf6f8d2ec4cc3e5313f9b2746599cda563a371aaa95",
}
_LEGACY_EXPANDED = {
    "3ef24e30e0ca7156529a8389b12da8e73b53efb18125730df932efb2c4026536",
    "5c54d314f109bde602a1baea88dbfa49943806fdfa71c95315c0e3d4b9899dd9",
    "d97a9cdf4e886399797a2700ca517092e0234d574ef74e6d50842ab9165aedd0",
    "e5305bab403fbf4da5257beca3b0186237e57d668828690fd23ee9731f9171e8",
    "e8deb3ee709c6ff1153de876dcccace2c8f621927148ca49466c7d9e76ce14cc",
}


# The first runner that records actual reservations. Include both shared
# gates in the policy signature for this format.
_RECORDED = {
    "2521b214b990b843972cfadeda49848a40529a079712689b0adfee0ec06f080e",
    "76c03655e13f51d8280d70963aaddd157976437403118f000ec4177d1697b6b1",  # normalized step inputs
    "82ffbbf06ef7a3d1dae7dec97e28df55620ce39034e8870d58fc42129cf60f9f",  # optional stall preview
}


def project(inventory):
    if inventory is None:
        return dict(digests=[], gate=None)
    if inventory.recorded in _RECORDED:
        return dict(digests=[inventory.expanded], gate="recorded")
    if inventory.gate in _LEGACY_CORE:
        return dict(digests=[inventory.core], gate="legacy")
    if inventory.gate in _LEGACY_EXPANDED:
        return dict(digests=[inventory.expanded], gate="legacy")
    return dict(digests=inventory.digests, gate=None)


# The scoped contract retains the entire admission program and every
# workload byte. These separate commands do not run during local admission.
# Check ordinary, inert definitions before excluding them. No decorators,
# default expressions, annotations or new top-level statements can hide here.
_SEPARATE = {"cmd_collect", "collect_locked", "write_index", "cmd_resolve",
             "keeper_scope", "keeper_inventory", "result_indexes"}


def _option(prior, statement):
    """Only plain CLI declarations with literal arguments in another command."""
    match prior:
        case ast.Assign(targets=[ast.Name(id="p")], value=ast.Call(
                func=ast.Attribute(value=ast.Name(id="sub"), attr="add_parser"),
                args=[ast.Constant(value="resolve" | "collect")])):
            command = prior.value.args[0].value
        case _:
            return False
    if not isinstance(statement, ast.Expr) or not isinstance(statement.value, ast.Call):
        return False
    call = statement.value
    if not (isinstance(call.func, ast.Attribute) and call.func.attr == "add_argument"
            and isinstance(call.func.value, ast.Name) and call.func.value.id == "p"
            and len(call.args) == 1 and isinstance(call.args[0], ast.Constant)
            and call.args[0].value == "--keeper"):
        return False
    if not all(isinstance(k.value, ast.Constant) and isinstance(k.value.value, str) for k in call.keywords):
        return False
    options = {k.arg: k.value.value for k in call.keywords}
    if len(options) != len(call.keywords):
        return False
    options.pop("help", None)
    return options == ({"action": "store_true"} if command == "collect" else {"metavar": "DIGEST"})


def _help(statement):
    """Only these two strings vary. The calls, options and other arguments stay pinned."""
    match statement:
        case ast.Expr(value=ast.Call(
                func=ast.Attribute(value=ast.Name(id="p"), attr="add_argument"),
                args=[ast.Constant(value="--session" | "--from-file")],
                keywords=[ast.keyword(arg="help", value=ast.Constant(value=str()) as text)])):
            return text


def _program(raw, program, *, exclude_submission=False):
    """Mask unrelated statements using syntax boundaries, preserving all other bytes."""
    lines = raw.split(b"\n")
    omit, seen = set(), set()
    for node in program.body:
        if not isinstance(node, ast.FunctionDef):
            continue
        if exclude_submission and node.name in {"submitted_by", "submitting_run", "setup_submission"}:
            # Preserve every byte up to and including the function header.
            # These bodies run when producing requests, never when deciding
            # which recorded requests fit or when a step should time out.
            first = node.body[0].lineno
            if first <= node.lineno or node.name in seen or node.decorator_list:
                return None
            seen.add(node.name)
            omit.update(range(first - 1, node.end_lineno))
        elif node.name in _SEPARATE or exclude_submission and node.name == "submission_turn":
            arguments = node.args
            if (node.name in seen or node.decorator_list or node.returns or getattr(node, "type_params", ())
                    or arguments.defaults or arguments.kwonlyargs or arguments.posonlyargs or arguments.vararg
                    or arguments.kwarg or any(a.annotation for a in arguments.args)
                    or len({a.arg for a in arguments.args}) != len(arguments.args)):
                return None
            seen.add(node.name)
            end = node.end_lineno
            while end < len(lines) and lines[end] == b"":
                end += 1
            omit.update(range(node.lineno - 1, end))
        elif node.name == "main":
            for prior, statement in zip(node.body, node.body[1:]):
                if exclude_submission and (text := _help(statement)) and text.lineno == text.end_lineno:
                    line = lines[text.lineno - 1]
                    lines[text.lineno - 1] = line[:text.col_offset] + b'""' + line[text.end_col_offset:]
                if not _option(prior, statement):
                    continue
                # The declaration occupies a whole line immediately after
                # selecting a parser. Preserve that selection in the digest.
                line = lines[statement.lineno - 1]
                if (statement.lineno == statement.end_lineno == prior.end_lineno + 1
                        and statement.col_offset == 4 and statement.end_col_offset == len(line)):
                    omit.add(statement.lineno - 1)
    if not {"cmd_collect", "collect_locked", "cmd_resolve", "write_index"} <= seen:
        return None
    return b"\n".join(line for i, line in enumerate(lines) if i not in omit)


def _signature(files, program):
    if program is None:
        return None
    h = hashlib.sha256(b"itl-local-admission/v1\0")
    for path in sorted(files):
        if path == "jobs/pipeline.py":
            source = program
        elif path.startswith("jobs/workloads/") or path in ("jobs/worker_slots.py", "jobs/runner_capacity.py"):
            source = files[path]
        else:
            continue
        h.update(f"{path}\0{len(source)}\0".encode())
        h.update(source)
    return h.hexdigest()


# The reviewed programs at c5298419bd6a and 0f2fbeba6f18 respectively.
# Exact historical inventories keep their original wire representation.
_CONTRACTS = {
    CLOCK_CONTRACT: "recorded",
    "ea8c63af48c4c93859f467c8f52a819f74a238e83196db6c19971ce08dbc5890": "legacy",
    "8d2eb88da701bc1bae894d61163886c888b236d08e54d7ed121e25c6a89ec10b": "recorded",
}


# The CLOCK_CONTRACT program, with only submitter metadata factored out.
# This recognizes the same review interface across job provenance changes.
# Keep the submission command itself pinned. The second program differs
# from bf6f7667 only inside cmd_submit (validate before publishing readiness).
_CLOCK_SCOPES = {
    "f3db8225ceaa3ec739d83fe00d6759335f1069d7da98a17b5baf89c896bfa8b9",
    "36f4dcc8f6580e9f1d18898ec1dcbc7f45145191e2d21b54e6868f8f1c9607d9",
    # The operator-selected release rehearsal retains the generic reservation and the same clocks.
    "662760e4de298ae52e8d79e820b03cd09ddb99078f9654ec820a7bb53b9b97e5",
    # Batch retry identity checks and resubmit help. The same admission program and clocks as 6ca65f92.
    "ede9e040e9652d1861001b28f993db905330644f36afbe670406a117e3bd97dc",
    # Optional observations after direct submission and resubmission. No admission or clock changes.
    "37cf504e9abbdda82fd953791c4a1584f6584997a156f6819b13ee6efbea1a24",
    # Distinguish the requester on reuse and record whether a retry moved its row. Same admission and clocks.
    "1fc28bf2fb556387e85b5d362ff42a048d35986516e9663b08ba427508d24ef8",
    # Runner.prepare records successful export of pinned results. No admission or clock changes.
    "c5cc7bdfb8ae87d27f5a9e82cc5b3382e491c5f82fd4eaeac8c17c767b2190af",
    # Share identical result listings across heads. The same jobs are done and the same admission rules apply.
    "9e19be8a60d0259051c3060a5247dffa970ece6f4b1c7b5fd4fc20c24d76272e",
    # Wake after worker release. Reservations, step deadlines and memory pressure checks retain their clocks.
    "b004493be156f16d12bdfad970da6b54b536d66de7969adafca1ef92f46cc425",
    # Keep visible results trees first across saves and isolate each temporary. Admission and clocks are unchanged.
    "2ca29b03f0fee455ad6e32dadcd3d5ca80f7ed351a565e6b9ce03088eed3532a",
    # 64dbcf61 observes submissions before publication. No runner admission changes.
    "9372d1e88e5412180ba8a385c1ff9db8b57388dd280348cd2db9ff885c621ab1",
    # 3709590a observes completion after the runner has released the claim and reservations.
    "c2b7f109345b2ee9e16fb85753e48f4ec91e3cd232420dc6341cb6403e96330e",
    # 78e64647 adds collection waits and advisory wakes outside admission and execution.
    "33cbbde57e2ba4ce09ee26dbb1f71c81b32f2ea4dbc18656a6e3ba2724b2f374",
    # 600acb41 limits keeper inventory to tracked and non-ignored artifacts after execution.
    "aabca5452f4f73e96909eafcde7f89439e7e59c87c007a3872d235c51f444039",
    # Report pinned refusals between worker polls and on exit. No change to resource charges or timeout clocks.
    "19a47de33dfbb23565f47676d67c19533c3a8e1b18d552d5e29cbf7595f85d7d",
    # 4441df49 rewords the post-step CPU quota warning. Its threshold and the admission clocks are unchanged.
    "d8f49a2b487ee442d6a7a6a65b9ef8191b5b3d20e319356741dc25d7d1ec7cda",
    # Whole-brief mode is gone, with its two checks before a submission. No admission or clock changes.
    "c4422b87c72cd383b6339f93c7448e2908324968bc497655dd2fa906bfc85a32",
    # Permits of early setups replace the family gate, which only said which queued job waits. The same resource
    # charges and clocks.
    "a7566973d7d47daedf689faa7537eecbe0eebf70b8712f7735402e86984d31a7",
    # The assembly line's jobs, with their own staging folder and core limits, are gone. Other jobs keep the same
    # admission and clocks.
    "823433e2eda8bc0d99b38da8faf5632ff0d2ed2a1521ba391a1ecab47430220e",
    # Retired consumers cannot promote a paused setup's resolver. Resource charges and timeout clocks are unchanged.
    "70375057ccf38fcfb5b6a7b8508791568192faa0b2068ec322498603d5a465a0",
    # As it starts, a command asks itl once whether the agent that runs it is recorded. The runner declares that it is
    # nobody's command. Admission, resource charges and timeout clocks are unchanged.
    "94946dd6bff0e916df7edbc5ba095a197151139b92d9ffb95bca60855d4a8725",
}


def _contract(files):
    raw = files["jobs/pipeline.py"]
    if len(raw) > 1 << 20 or b"\r" in raw:
        return None
    try:
        program = ast.parse(raw.decode("utf-8"))
    except (SyntaxError, ValueError, RecursionError):
        return None
    original = _signature(files, _program(raw, program))
    if original is None or original in _CONTRACTS:
        return original
    if _signature(files, _program(raw, program, exclude_submission=True)) in _CLOCK_SCOPES:
        return CLOCK_CONTRACT
    return original


def inventories(tree, commits, *, sources=(), marker=None):
    """Keep the exact code digest independent of local rule recognition."""
    checked = {}

    def identify(inventory, files):
        version = project(inventory)
        if version["gate"] is None:
            key = inventory.recorded
            if key not in checked:
                checked[key] = _contract(files)
            pin = checked[key]
            if pin in _CONTRACTS:
                version = dict(gate=_CONTRACTS[pin], digests=[inventory.expanded],
                               contract="itl-local-admission/v1", contractSha256=pin)
        return inventory, version

    return runner_inventory.read(tree, commits, sources=sources, marker=marker, project=identify)


def read(tree, commits):
    """A missing tree leaves just its own gap."""
    keys = dict.fromkeys(c for c in commits if isinstance(c, str))
    index = inventories(tree, keys)
    return {key: index[key][1] if key in index else project(None) for key in keys}
