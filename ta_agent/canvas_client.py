import os
import requests
from pathlib import Path
from canvasapi import Canvas


class CanvasClient:
    def __init__(self, url: str, token: str):
        self.canvas = Canvas(url, token)
        self.base_url = url.rstrip("/")
        self.headers = {"Authorization": f"Bearer {token}"}

    def get_course(self, course_id: int):
        return self.canvas.get_course(course_id)

    def get_submissions(self, course_id: int, assignment_id: int) -> list:
        course = self.canvas.get_course(course_id)
        assignment = course.get_assignment(assignment_id)
        submissions = assignment.get_submissions(include=["attachments", "user"])
        return [s for s in submissions if s.workflow_state == "submitted"]

    def download_submission_file(self, submission, download_dir: str) -> str | None:
        attachments = getattr(submission, "attachments", [])
        if not attachments:
            return None

        # Download the first attachment (the student's submitted file)
        attachment = attachments[0]
        user_id = submission.user_id
        filename = f"{user_id}_{attachment['filename']}"
        filepath = Path(download_dir) / filename

        response = requests.get(attachment["url"], headers=self.headers)
        response.raise_for_status()

        filepath.write_bytes(response.content)
        return str(filepath)

    def post_grade(
        self,
        course_id: int,
        assignment_id: int,
        user_id: int,
        grade: float,
        comment: str,
    ):
        course = self.canvas.get_course(course_id)
        assignment = course.get_assignment(assignment_id)
        submission = assignment.get_submission(user_id)
        submission.edit(
            submission={"posted_grade": grade},
            comment={"text_comment": comment},
        )
        print(f"  Posted grade {grade} for user {user_id}")
