from pathlib import Path
from jinja2 import Environment, FileSystemLoader
from bidagent.models import Report

_TPL_DIR = Path(__file__).parent / "templates"
_env = Environment(loader=FileSystemLoader(str(_TPL_DIR)), trim_blocks=True, lstrip_blocks=True)


def render_report(report: Report) -> str:
    return _env.get_template("dimension_report.md.j2").render(report=report)
