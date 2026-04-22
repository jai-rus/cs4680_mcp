"""
CoreKorean MCP Server
A session-focused Korean vocabulary tutor — fully local, no external API.

Tools:
  - get_vocab_session  → pick 10 words from the vocab bank by level & topic
  - generate_quiz      → build a randomized 10-question quiz from those words
  - check_answer       → score a learner's answer and return plain feedback

Run:
  python server.py
"""

import json
import random
import re
import uuid
from pathlib import Path
from typing import Any

from fastmcp import FastMCP

# ── Data ───────────────────────────────────────────────────────────────────────

VOCAB_PATH = Path(__file__).parent / "vocab_bank.json"

with VOCAB_PATH.open(encoding="utf-8") as f:
    VOCAB_BANK: dict = json.load(f)

VALID_LEVELS = list(VOCAB_BANK.keys())          # ["beginner", "intermediate"]
VALID_TOPICS = ["food", "travel", "daily_life", "testing_empty", "any"]
QUESTION_TYPES = ["multiple_choice", "fill_blank", "translate"]

mcp = FastMCP("CoreKorean")

# ── Helpers ────────────────────────────────────────────────────────────────────

def _pool(level: str, topic: str) -> list[dict]:
    level_data = VOCAB_BANK.get(level, {})
    if topic == "any":
        words: list[dict] = []
        for bucket in level_data.values():
            words.extend(bucket)
        return words
    return level_data.get(topic, [])


def _normalize(s: str) -> str:
    """Lowercase and strip punctuation for loose answer comparison."""
    return re.sub(r"[^\w\s]", "", s).lower().strip()


# ── Tool 1: get_vocab_session ──────────────────────────────────────────────────

@mcp.tool()
def get_vocab_session(
    level: str = "beginner",
    topic: str = "any",
) -> dict[str, Any]:
    """
    Return 10 Korean vocabulary words for a learning session.

    Each word includes its Korean script, romanization, English meaning,
    part of speech, and a static example sentence with translation.

    Args:
        level: 'beginner' or 'intermediate'
        topic: 'food', 'travel', 'daily_life', or 'any'

    Returns:
        session_id, level, topic, word_count, and a list of word objects.
    """
    level = level.lower().strip()
    topic = topic.lower().strip().replace(" ", "_")

    if level not in VALID_LEVELS:
        return {"error": f"Invalid level '{level}'. Choose from: {', '.join(VALID_LEVELS)}."}
    if topic not in VALID_TOPICS:
        return {"error": f"Invalid topic '{topic}'. Choose from: {', '.join(VALID_TOPICS)}."}

    pool = _pool(level, topic)
    if not pool:
        return {"error": f"No words found for level='{level}', topic='{topic}'."}

    selected = random.sample(pool, min(10, len(pool)))
    session_id = str(uuid.uuid4())[:8]

    words = [
        {
            "id": f"{session_id}_w{i}",
            "korean": w["korean"],
            "romanization": w["romanization"],
            "english": w["english"],
            "part_of_speech": w["part_of_speech"],
            "example": w["example"],
        }
        for i, w in enumerate(selected)
    ]

    return {
        "session_id": session_id,
        "level": level,
        "topic": topic,
        "word_count": len(words),
        "words": words,
    }


# ── Tool 2: generate_quiz ──────────────────────────────────────────────────────

@mcp.tool()
def generate_quiz(
    vocab_list: list[dict],
    question_types: list[str] | None = None,
) -> dict[str, Any]:
    """
    Generate a randomized 10-question quiz from a vocabulary session.

    Question types:
      - multiple_choice  Korean word -> pick the correct English meaning
      - fill_blank       English meaning -> type the Korean word
      - translate        Korean word + romanization -> type the English meaning

    Args:
        vocab_list:     The 'words' list from get_vocab_session.
        question_types: List of types to use. Defaults to all three.

    Returns:
        quiz_id, question_count, and a list of question objects.
    """
    if not vocab_list:
        return {"error": "vocab_list is empty. Call get_vocab_session first."}
    if len(vocab_list) < 4:
        return {"error": "Need at least 4 words to generate a quiz with distractors."}

    if not question_types:
        question_types = QUESTION_TYPES
    else:
        invalid = [qt for qt in question_types if qt not in QUESTION_TYPES]
        if invalid:
            return {"error": f"Unknown question type(s): {invalid}. Valid: {QUESTION_TYPES}."}

    quiz_id = str(uuid.uuid4())[:8]
    words = random.sample(vocab_list, min(10, len(vocab_list)))
    questions = []

    for i, word in enumerate(words):
        q_type = question_types[i % len(question_types)]
        q_id = f"{quiz_id}_q{i + 1}"
        others = [w for w in vocab_list if w["korean"] != word["korean"]]

        if q_type == "multiple_choice":
            distractors = random.sample(others, min(3, len(others)))
            options = [word["english"]] + [d["english"] for d in distractors]
            random.shuffle(options)
            questions.append({
                "question_id": q_id,
                "type": "multiple_choice",
                "prompt": f"What does '{word['korean']}' ({word['romanization']}) mean?",
                "options": options,
                "answer": word["english"],
                "korean_word": word["korean"],
            })

        elif q_type == "fill_blank":
            questions.append({
                "question_id": q_id,
                "type": "fill_blank",
                "prompt": f"Type the Korean word for: {word['english']}",
                "hint": f"Romanization: {word['romanization']}",
                "options": None,
                "answer": word["korean"],
                "korean_word": word["korean"],
            })

        else:  # translate
            questions.append({
                "question_id": q_id,
                "type": "translate",
                "prompt": f"Translate into English: {word['korean']} ({word['romanization']})",
                "options": None,
                "answer": word["english"],
                "korean_word": word["korean"],
            })

    return {
        "quiz_id": quiz_id,
        "question_count": len(questions),
        "questions": questions,
    }


# ── Tool 3: check_answer ───────────────────────────────────────────────────────

@mcp.tool()
def check_answer(
    question: dict,
    user_answer: str,
) -> dict[str, Any]:
    """
    Score a learner's answer to a quiz question.

    Comparison is case-insensitive and punctuation-tolerant.
    Returns whether the answer is correct, the right answer if not,
    and the point value earned for this question (10 if correct, 0 if not).

    Args:
        question:    A question object from generate_quiz.
        user_answer: The learner's submitted answer.

    Returns:
        question_id, is_correct, user_answer, correct_answer, score_delta.
    """
    if not question:
        return {"error": "question is required."}
    if not user_answer or not user_answer.strip():
        return {"error": "user_answer cannot be empty."}

    missing = {"question_id", "type", "answer", "korean_word"} - question.keys()
    if missing:
        return {"error": f"question is missing fields: {missing}"}

    user_answer = user_answer.strip()
    correct_answer: str = question["answer"]
    is_correct = _normalize(user_answer) == _normalize(correct_answer)

    result: dict[str, Any] = {
        "question_id": question["question_id"],
        "is_correct": is_correct,
        "user_answer": user_answer,
        "correct_answer": correct_answer,
        "score_delta": 10 if is_correct else 0,
    }

    if not is_correct:
        result["feedback"] = f"The correct answer is '{correct_answer}'."

    return result

if __name__ == "__main__":
    mcp.run()