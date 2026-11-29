from app.models.model import ChatMessageRecord
from database import SessionLocal


def archive_chat_turn(
    session_id: str,
    user_message: str,
    assistant_message: str,
) -> None:
    with SessionLocal.begin() as db:
        db.add_all(
            [
                ChatMessageRecord(
                    session_id=session_id,
                    role="user",
                    content=user_message,
                ),
                ChatMessageRecord(
                    session_id=session_id,
                    role="assistant",
                    content=assistant_message,
                ),
            ],
        )