import logging
import math
import re

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.ai_provider import AIProviderError, embed_texts, generate_answer
from app.core.config import settings
from app.core.document_access import can_read, readable_documents_clause
from app.db.models import (
    Conversation,
    Document,
    DocumentChunk,
    Message,
    MessageCitation,
    User,
)
from app.db.session import get_db
from app.schemas import (
    ChatAnswer,
    ChatAsk,
    ChatMessageOut,
    CitationOut,
    ConversationHistoryOut,
    ConversationSummaryOut,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/chatbot", tags=["AI chatbot"])
STOP_WORDS = {"the", "and", "for", "are", "how", "what", "where", "can", "does", "with", "from", "that", "this", "have", "your", "you"}


def tokens(value: str) -> set[str]:
    return {word for word in re.findall(r"[\w-]{3,}", value.lower()) if word not in STOP_WORDS}


def cosine(left: list[float], right: list[float]) -> float:
    if not left or len(left) != len(right):
        return 0.0
    denominator = math.sqrt(sum(value * value for value in left) * sum(value * value for value in right))
    return sum(a * b for a, b in zip(left, right, strict=True)) / denominator if denominator else 0.0


def _citation(chunk: DocumentChunk, document: Document, score: float) -> CitationOut:
    return CitationOut(
        document_id=document.id,
        title=document.title,
        chunk_id=chunk.id,
        excerpt=chunk.chunk_text[:900],
        page_number=chunk.page_number,
        section_title=chunk.section_title,
        relevance_score=round(score, 4),
    )


def _history_message(db: Session, message: Message, user: User) -> ChatMessageOut:
    citations: list[CitationOut] = []
    message_text = message.message_text
    if message.sender_type == "assistant":
        rows = db.execute(
            select(DocumentChunk, Document, MessageCitation.relevance_score)
            .join(MessageCitation, MessageCitation.document_chunk_id == DocumentChunk.id)
            .join(Document, Document.id == DocumentChunk.document_id)
            .where(MessageCitation.message_id == message.id)
        ).all()
        accessible_rows = [
            (chunk, document, score)
            for chunk, document, score in rows
            if can_read(user, document, db)
        ]
        citations = [
            _citation(chunk, document, float(score or 0))
            for chunk, document, score in accessible_rows
        ]
        if len(accessible_rows) != len(rows):
            message_text = "Some source permissions have changed since this answer was created. Please ask again for an updated answer."
    return ChatMessageOut(
        id=message.id,
        sender_type=message.sender_type,
        message_text=message_text,
        created_at=message.created_at,
        citations=citations,
    )


@router.get("/conversations", response_model=list[ConversationSummaryOut])
def list_conversations(
    limit: int = Query(30, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    rows = db.scalars(
        select(Conversation).where(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc()).limit(limit)
    ).all()
    return [ConversationSummaryOut(id=row.id, title=row.title, updated_at=row.updated_at) for row in rows]


@router.get("/conversations/{conversation_id}", response_model=ConversationHistoryOut)
def get_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conversation = db.get(Conversation, conversation_id)
    if conversation is None or conversation.user_id != user.id:
        raise HTTPException(404, "Conversation not found")
    messages = db.scalars(
        select(Message).where(Message.conversation_id == conversation.id).order_by(Message.created_at, Message.id)
    ).all()
    return ConversationHistoryOut(
        id=conversation.id,
        title=conversation.title,
        updated_at=conversation.updated_at,
        messages=[_history_message(db, message, user) for message in messages],
    )


@router.post("/ask", response_model=ChatAnswer)
def ask(payload: ChatAsk, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if payload.conversation_id is None:
        conversation = Conversation(user_id=user.id, title=payload.question.strip()[:180])
        db.add(conversation)
        db.flush()
    else:
        conversation = db.get(Conversation, payload.conversation_id)
        if conversation is None or conversation.user_id != user.id:
            raise HTTPException(404, "Conversation not found")

    history_rows = db.scalars(
        select(Message).where(Message.conversation_id == conversation.id)
        .order_by(Message.created_at.desc(), Message.id.desc()).limit(8)
    ).all()
    history = []
    for row in reversed(history_rows):
        visible = _history_message(db, row, user)
        history.append({
            "role": "assistant" if row.sender_type == "assistant" else "user",
            "text": visible.message_text[:1000],
        })

    rows = db.execute(
        select(DocumentChunk, Document)
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(readable_documents_clause(user, db))
        .order_by(Document.id, DocumentChunk.chunk_index)
    ).all()
    query_tokens = tokens(payload.question)
    query_vector: list[float] | None = None
    if settings.ai_embedding_model and settings.ai_api_key:
        try:
            query_vector = embed_texts([payload.question])[0]
        except AIProviderError as error:
            logger.warning("Query embedding unavailable: %s", error)

    ranked = []
    for chunk, document in rows:
        content_tokens = tokens(chunk.chunk_text)
        lexical = len(query_tokens & content_tokens) / max(len(query_tokens), 1)
        vector_score = cosine(query_vector, chunk.embedding_vector) if query_vector and chunk.embedding_vector else 0.0
        score = vector_score if query_vector and chunk.embedding_vector else lexical
        if score >= 0.18:
            ranked.append((score, lexical, chunk, document))
    ranked.sort(key=lambda row: (row[0], row[1]), reverse=True)
    selected = ranked[: max(1, min(settings.ai_retrieval_top_k, 8))]
    citations = [_citation(chunk, document, score) for score, _, chunk, document in selected]

    answer = "I couldn’t find a reliable answer in the available university documents. Please check with your department or the relevant university office."
    abstained = True
    model_name = "grounded-retrieval-fallback"
    if selected:
        evidence = [
            {"label": f"S{index + 1}", "title": document.title, "text": chunk.chunk_text[:1400]}
            for index, (_, _, chunk, document) in enumerate(selected)
        ]
        if settings.ai_chat_model and settings.ai_api_key:
            try:
                answer = generate_answer(payload.question, evidence, history)
                model_name = settings.ai_chat_model
            except AIProviderError as error:
                logger.warning("AI answer unavailable; using excerpts: %s", error)
                answer = "I found these relevant published excerpts. Please use the cited sources for their full context.\n\n" + "\n\n".join(
                    f"[{index + 1}] {citation.excerpt}" for index, citation in enumerate(citations)
                )
        else:
            answer = "I found these relevant published excerpts. Please use the cited sources for their full context.\n\n" + "\n\n".join(
                f"[{index + 1}] {citation.excerpt}" for index, citation in enumerate(citations)
            )
        abstained = False

    user_message = Message(
        conversation_id=conversation.id,
        sender_user_id=user.id,
        sender_type="user",
        message_text=payload.question,
    )
    assistant_message = Message(
        conversation_id=conversation.id,
        sender_type="assistant",
        message_text=answer,
        model_name=model_name,
    )
    db.add_all([user_message, assistant_message])
    db.flush()
    for (score, _, chunk, _), citation in zip(selected, citations, strict=True):
        db.add(MessageCitation(
            message_id=assistant_message.id,
            document_chunk_id=chunk.id,
            relevance_score=score,
        ))
    db.commit()
    logger.info("chatbot response user_id=%s conversation_id=%s sources=%s", user.id, conversation.id, len(citations))
    return ChatAnswer(conversation_id=conversation.id, answer=answer, abstained=abstained, citations=citations)
