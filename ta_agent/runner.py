import subprocess
import tempfile
import shutil
from pathlib import Path
from dataclasses import dataclass


@dataclass
class RunResult:
    stdout: str
    stderr: str
    return_code: int
    timed_out: bool


def run_file(filepath: str, timeout: int = 10) -> RunResult:
    """Run a Python file safely with a timeout."""
    try:
        result = subprocess.run(
            ["python3", filepath],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return RunResult(
            stdout=result.stdout,
            stderr=result.stderr,
            return_code=result.returncode,
            timed_out=False,
        )
    except subprocess.TimeoutExpired:
        return RunResult(stdout="", stderr="", return_code=-1, timed_out=True)
    except Exception as e:
        return RunResult(stdout="", stderr=str(e), return_code=-1, timed_out=False)


def compare_outputs(student_result: RunResult, solution_result: RunResult) -> dict:
    """Compare student output against solution output."""
    student_out = student_result.stdout.strip()
    solution_out = solution_result.stdout.strip()

    return {
        "match": student_out == solution_out,
        "student_output": student_out,
        "solution_output": solution_out,
        "student_error": student_result.stderr.strip(),
        "student_timed_out": student_result.timed_out,
        "student_crashed": student_result.return_code != 0 and not student_result.timed_out,
    }
