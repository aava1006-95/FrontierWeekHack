
from api.storage.classroom_store import (
    DEMO_CLASSROOM_ID,
)

from api.storage.learning_store import (
    DEMO_TEACHER_ID,
)


def select_demo_student(classroom_store):

    students = classroom_store.list_students(
        classroom_id=DEMO_CLASSROOM_ID,
        teacher_id=DEMO_TEACHER_ID,
    )

    if not students:
        raise RuntimeError(
            "No students enrolled in demo classroom"
        )

    print("\n" + "=" * 50)
    print("DEEPDIVE - DEMO STUDENT SELECTION")
    print("=" * 50)

    print("\nChoose a synthetic student:\n")

    for index, student in enumerate(
        students,
        start=1,
    ):

        print(
            f"{index}. "
            f"{student['display_name']}"
        )

    while True:

        choice = input(
            "\nStudent number: "
        ).strip()

        if choice.isascii() and choice.isdigit():

            try:
                index = int(choice) - 1

            except ValueError:
                print("Please select a valid student.")
                continue

            if 0 <= index < len(students):

                return students[index]["student_id"]

        print("Please select a valid student.")
