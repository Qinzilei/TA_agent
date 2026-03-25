#!/usr/bin/env python3
"""
TA Grading Agent
Automatically downloads student submissions from Canvas,
runs them against a solution, grades with Claude, and posts results.
"""

import os
import sys
import json
import tempfile
from pathlib import Path
from dotenv import load_dotenv

from canvas_client import CanvasClient
from runner import run_file, compare_outputs
from grader import grade_submission

load_dotenv()


def load_config() -> dict:
    required = [
        "CANVAS_URL",
        "CANVAS_API_TOKEN",
        "CANVAS_COURSE_ID",
        "CANVAS_ASSIGNMENT_ID",
        "ANTHROPIC_API_KEY",
        "SOLUTION_FILE",
        "RUBRIC_FILE",
    ]
    config = {}
    missing = []
    for key in required:
        val = os.getenv(key)
        if not val:
            missing.append(key)
        config[key] = val

    if missing:
        print(f"Missing required environment variables: {', '.join(missing)}")
        print("Copy .env.example to .env and fill in your values.")
        sys.exit(1)

    config["CANVAS_COURSE_ID"] = int(config["CANVAS_COURSE_ID"])
    config["CANVAS_ASSIGNMENT_ID"] = int(config["CANVAS_ASSIGNMENT_ID"])
    config["MAX_POINTS"] = int(os.getenv("MAX_POINTS", "100"))
    config["TIME_LIMIT_SECONDS"] = int(os.getenv("TIME_LIMIT_SECONDS", "10"))
    return config


def main():
    config = load_config()

    # Load solution and rubric
    solution_path = config["SOLUTION_FILE"]
    rubric_path = config["RUBRIC_FILE"]

    if not Path(solution_path).exists():
        print(f"Solution file not found: {solution_path}")
        sys.exit(1)
    if not Path(rubric_path).exists():
        print(f"Rubric file not found: {rubric_path}")
        sys.exit(1)

    solution_code = Path(solution_path).read_text()
    rubric = Path(rubric_path).read_text()

    # Run solution once to get expected output
    print("Running solution to get expected output...")
    solution_result = run_file(solution_path, timeout=config["TIME_LIMIT_SECONDS"])
    if solution_result.return_code != 0:
        print(f"Warning: solution exited with error:\n{solution_result.stderr}")

    # Connect to Canvas
    canvas = CanvasClient(config["CANVAS_URL"], config["CANVAS_API_TOKEN"])

    print(f"\nFetching submissions for assignment {config['CANVAS_ASSIGNMENT_ID']}...")
    submissions = canvas.get_submissions(
        config["CANVAS_COURSE_ID"], config["CANVAS_ASSIGNMENT_ID"]
    )
    print(f"Found {len(submissions)} submitted assignments.\n")

    results = []

    with tempfile.TemporaryDirectory() as tmpdir:
        for i, submission in enumerate(submissions, 1):
            user_id = submission.user_id
            user_name = getattr(submission, "user", {}).get("name", f"User {user_id}")
            print(f"[{i}/{len(submissions)}] Grading: {user_name} (id={user_id})")

            # Download student file
            student_file = canvas.download_submission_file(submission, tmpdir)
            if not student_file:
                print("  No file attached, skipping.")
                continue

            student_code = Path(student_file).read_text()

            # Run student code
            student_result = run_file(student_file, timeout=config["TIME_LIMIT_SECONDS"])
            comparison = compare_outputs(student_result, solution_result)

            # Grade with Claude
            print("  Grading with Claude...")
            grade = grade_submission(
                student_code=student_code,
                solution_code=solution_code,
                run_comparison=comparison,
                rubric=rubric,
                max_points=config["MAX_POINTS"],
            )

            print(f"  Score: {grade['score']}/{config['MAX_POINTS']}")

            # Post grade and comment to Canvas
            canvas.post_grade(
                course_id=config["CANVAS_COURSE_ID"],
                assignment_id=config["CANVAS_ASSIGNMENT_ID"],
                user_id=user_id,
                grade=grade["score"],
                comment=grade["feedback"],
            )

            results.append({
                "user_id": user_id,
                "user_name": user_name,
                "score": grade["score"],
                "feedback": grade["feedback"],
                "output_matched": comparison["match"],
            })
            print()

    # Save results summary
    summary_path = "grading_results.json"
    with open(summary_path, "w") as f:
        json.dump(results, f, indent=2)

    avg = sum(r["score"] for r in results) / len(results) if results else 0
    print(f"Done! Graded {len(results)} submissions.")
    print(f"Average score: {avg:.1f}/{config['MAX_POINTS']}")
    print(f"Results saved to {summary_path}")


if __name__ == "__main__":
    main()
