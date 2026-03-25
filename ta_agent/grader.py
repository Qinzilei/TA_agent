import anthropic


def grade_submission(
    student_code: str,
    solution_code: str,
    run_comparison: dict,
    rubric: str,
    max_points: int,
) -> dict:
    """Use Claude to grade a submission based on the rubric."""
    client = anthropic.Anthropic()

    output_summary = ""
    if run_comparison["student_timed_out"]:
        output_summary = "Student's code timed out during execution."
    elif run_comparison["student_crashed"]:
        output_summary = (
            f"Student's code crashed with error:\n{run_comparison['student_error']}"
        )
    elif run_comparison["match"]:
        output_summary = f"Output MATCHES solution.\nOutput: {run_comparison['student_output']}"
    else:
        output_summary = (
            f"Output does NOT match solution.\n"
            f"Student output: {run_comparison['student_output']}\n"
            f"Expected output: {run_comparison['solution_output']}"
        )

    prompt = f"""You are a TA grading a student homework submission. Grade it according to the rubric and provide feedback.

## Rubric
{rubric}

## Maximum Points
{max_points}

## Solution Code
```python
{solution_code}
```

## Student Code
```python
{student_code}
```

## Execution Results
{output_summary}

## Instructions
1. Grade the student's submission according to the rubric.
2. Provide a score out of {max_points} points.
3. Write constructive, encouraging feedback explaining what they did well and what to improve.
4. Keep feedback concise (3-5 sentences).

Respond in this exact format:
SCORE: <number>
FEEDBACK: <your feedback here>"""

    response = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=1024,
        thinking={"type": "adaptive"},
        messages=[{"role": "user", "content": prompt}],
    )

    text = next(b.text for b in response.content if b.type == "text")

    # Parse score and feedback
    lines = text.strip().split("\n", 1)
    score_line = lines[0]
    feedback_line = lines[1] if len(lines) > 1 else "FEEDBACK: No feedback provided."

    score = float(score_line.replace("SCORE:", "").strip())
    feedback = feedback_line.replace("FEEDBACK:", "").strip()

    # Clamp score to valid range
    score = max(0, min(score, max_points))

    return {"score": score, "feedback": feedback}
