from server import get_vocab_session, generate_quiz, check_answer


def show(title, value):
    print(f"\n=== {title} ===")
    print(value)


# 1) normal usage
session = get_vocab_session(level="beginner", topic="food")
show("normal usage - get_vocab_session", session)

if "words" in session and session["words"]:
    quiz = generate_quiz(vocab_list=session["words"])
    show("normal usage - generate_quiz", quiz)

    if "questions" in quiz and quiz["questions"]:
        q = quiz["questions"][0]
        result = check_answer(question=q, user_answer=q["answer"])
        show("normal usage - check_answer", result)


# 2) missing arguments
# get_vocab_session has defaults, so call it with no args
show("missing arguments - get_vocab_session()", get_vocab_session())

# generate_quiz with missing/empty vocab_list equivalent
show("missing arguments - generate_quiz([])", generate_quiz(vocab_list=[]))

# check_answer with missing question
show("missing arguments - check_answer(question=None, user_answer='test')",
     check_answer(question=None, user_answer="test"))

# check_answer with empty answer
if "words" in session and session["words"]:
    quiz_for_missing = generate_quiz(vocab_list=session["words"])
    if "questions" in quiz_for_missing and quiz_for_missing["questions"]:
        q_missing = quiz_for_missing["questions"][0]
        show("missing arguments - check_answer(..., user_answer='   ')",
             check_answer(question=q_missing, user_answer="   "))


# 3) invalid values
show("invalid values - bad level",
     get_vocab_session(level="advanced", topic="food"))

show("invalid values - bad topic",
     get_vocab_session(level="beginner", topic="sports"))

show("invalid values - bad question type",
     generate_quiz(
         vocab_list=session["words"],
         question_types=["essay"]
     ))

show("invalid values - too few words for distractors",
     generate_quiz(vocab_list=session["words"][:3]))

bad_question = {
    "question_id": "bad_q1",
    "type": "translate",
    # missing 'answer' and 'korean_word'
}
show("invalid values - malformed question object",
     check_answer(question=bad_question, user_answer="anything"))


# 4) empty results
# This should return no words if that topic bucket exists but is empty,
# or an error saying no words found.
show("empty results - beginner testing_empty",
     get_vocab_session(level="beginner", topic="testing_empty"))

show("empty results - intermediate testing_empty",
     get_vocab_session(level="intermediate", topic="testing_empty"))