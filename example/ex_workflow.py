r"""
The example workflow (the cowork block panel standard's smallest complete workflow): two Blocks, X1 "Read the points"
and X2 "Summary", each a block panel on the shared base (common\cowork_ui\step_panel.py) with a build block and the
operator's Approve. It shows what a new workflow must provide; everything else (the overview, the panels' regions,
states and buttons, the status register, the AI agent's queue, the audits) is the kit's.

A workflow provides:
    cowork_project.json        its declaration (key, folder, modules, how a config is recognised)
    ex_workflow.py             this file: the step list, the Workflow object, use()
    ex_steps.py                one StepDef per Block: its blocks a, b ... (title, check, build, views, why / gives)
    ex_catalog.py              the artifact catalog (what each block makes, from what)
    engines                    plain command lines (ex_x1_read.py, ex_x2_summary.py)
    docs\steps\<folder>.md     "What is this step?" for each Block
    situations()               situation rows: a state of the record and the panel's expected answer

    python example\ex_workflow.py --config example\site\site.json status
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "common"))
sys.path.insert(0, HERE)
import cowork_paths  # noqa: E402
cowork_paths.setup()
from cowork_ui import workflow as _engine  # noqa: E402

# id, folder, name, what it does, panel script (None = not built yet), milestone
STEPS_EX = [
    ("X1", "X1_points", "Read the points", "Read the source points (x, y, height); check their count and extent",
     "ex_panel.py", 1),
    ("X2", "X2_summary", "Summary", "Mean and highest height, how many above a threshold; built on X1's points",
     "ex_panel.py", 1),
]


class ExampleWorkflow(_engine.Workflow):
    name = "Example workflow"
    steps = STEPS_EX
    panel_dir = HERE
    docs_dir = os.path.join(HERE, "docs", "steps")
    overview_doc = "workflow"
    remarks_file = "remarks.json"
    cwd = ROOT

    def open_step(self, cfg_path, sid, mode):
        """The panel of a Block: ex_panel.py --step <sid>."""
        args = ["--config", cfg_path, "--step", sid] + (["--mode", mode] if mode else [])
        return _engine.start_script(os.path.join(HERE, "ex_panel.py"), args, cwd=ROOT)

    def scope(self, cfg, sid):
        """Cowork Panel Table B11: a Block is per site or per scenario (a workflow with scenarios says which)."""
        return "per site"

    def block_defs(self, cfg):
        """Every Block's blocks, without a window (for the audits)."""
        import ex_steps
        from cowork_ui import step_panel
        return {sid: step_panel.headless_blocks(cfg, cls(cfg, "site.json")) for sid, cls in ex_steps.STEPS.items()}

    def step_def(self, cfg, cfg_path, sid):
        import ex_steps
        return ex_steps.STEPS[sid](cfg, cfg_path)

    def situations(self, cfg):
        import ex_situations
        return ex_situations.rows(cfg)


_engine.use(ExampleWorkflow())
from cowork_ui.workflow import *  # noqa: E402,F401,F403

if __name__ == "__main__":
    _engine.main()
