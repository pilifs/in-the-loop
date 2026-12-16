"""Rebuild the versions behind local resource admissions without running historical code."""
from . import runner_inventory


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


def read(tree, commits):
    """A missing tree leaves just its own gap."""
    keys = dict.fromkeys(c for c in commits if isinstance(c, str))
    inventories = runner_inventory.read(tree, keys)
    return {key: project(inventories.get(key)) for key in keys}
