import os
import uuid
import shutil
import logging
import asyncio
import time

from pathlib import Path
from contextlib import asynccontextmanager
from threading import Thread

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware

from sqlalchemy.orm import Session
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user
)

from app.db.database import Base, engine, get_db
from app.db.models import (
    User,
    Organization,
    Document,
    Conversation,
    Message
)

from app.schemas import (
    RegisterRequest,
    LoginRequest,
    AuthResponse,
    UserResponse,
    ChatRequest
)

from app.services.rag import ingest, retrieve, warm_embedding_models
from app.services.llm import answer_question, AIProviderError
from app.services.vector_store import delete_document


logger = logging.getLogger(__name__)


# Database initialization runs in a daemon thread so a slow or
# unavailable PostgreSQL host cannot prevent Uvicorn from binding its port.
db_initialization = {"status": "pending", "error_type": None}


def initialize_database_schema():
    db_initialization["status"] = "initializing"
    try:
        Base.metadata.create_all(bind=engine)
        db_initialization["status"] = "ready"
        logger.info("Database schema initialization completed.")
    except Exception as exc:
        db_initialization["status"] = "failed"
        db_initialization["error_type"] = type(exc).__name__
        logger.exception(
            "Database schema initialization failed. "
            "Check the Render DATABASE_URL and PostgreSQL availability."
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    Thread(
        target=initialize_database_schema,
        name="database-schema-initializer",
        daemon=True
    ).start()
    Thread(
        target=warm_embedding_models,
        name="retrieval-model-warmup",
        daemon=True
    ).start()
    yield


app = FastAPI(
    title="NexusAI API",
    version="1.0.0",
    lifespan=lifespan
)

configured_origins = [
    origin.strip().rstrip("/")
    for origin in settings.frontend_origin.split(",")
    if origin.strip()
]

# Always allow the deployed production frontend, even if the optional
# FRONTEND_ORIGIN setting is accidentally left with a local/old value.
allowed_origins = list(dict.fromkeys([
    *configured_origins,
    "https://nexus-ai-beige-one.vercel.app"
]))

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "NexusAI"
    }


@app.get("/health/ready")
def readiness(db: Session = Depends(get_db)):
    if db_initialization["status"] != "ready":
        detail = {
            "status": db_initialization["status"],
            "database": "not ready"
        }
        if db_initialization["error_type"]:
            detail["error_type"] = db_initialization["error_type"]
        raise HTTPException(status_code=503, detail=detail)

    try:
        db.execute(select(1))
        return {"status": "ready", "database": "ok"}
    except SQLAlchemyError:
        logger.exception("Readiness check failed: database unavailable")
        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )


# ---------------- AUTHENTICATION ----------------

@app.post("/api/v1/auth/register", response_model=AuthResponse)
def register(
    body: RegisterRequest,
    db: Session = Depends(get_db)
):
    if db.scalar(
        select(User).where(User.email == body.email.lower())
    ):
        raise HTTPException(409, "Email already registered")

    org = Organization(
        id=str(uuid.uuid4()),
        name=body.organization_name
    )

    user = User(
        id=str(uuid.uuid4()),
        name=body.name,
        email=body.email.lower(),
        password_hash=hash_password(body.password),
        role="admin",
        organization_id=org.id
    )

    db.add_all([org, user])
    db.commit()
    db.refresh(user)

    return {
        "access_token": create_access_token(user),
        "user": user
    }


@app.post("/api/v1/auth/login", response_model=AuthResponse)
def login(
    body: LoginRequest,
    db: Session = Depends(get_db)
):
    user = db.scalar(
        select(User).where(User.email == body.email.lower())
    )

    if not user or not verify_password(
        body.password,
        user.password_hash
    ):
        raise HTTPException(401, "Incorrect email or password")

    return {
        "access_token": create_access_token(user),
        "user": user
    }


@app.post("/api/v1/auth/token")
def login_for_swagger(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    user = db.scalar(
        select(User).where(
            User.email == form_data.username.lower()
        )
    )

    if not user or not verify_password(
        form_data.password,
        user.password_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password"
        )

    return {
        "access_token": create_access_token(user),
        "token_type": "bearer"
    }


# ---------------- DOCUMENTS ----------------

@app.get("/api/v1/documents")
def list_documents(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    docs = db.scalars(
        select(Document)
        .where(
            Document.organization_id == user.organization_id
        )
        .order_by(Document.created_at.desc())
    ).all()

    return [
        {
            "id": d.id,
            "filename": d.filename,
            "status": d.status,
            "chunk_count": d.chunk_count,
            "created_at": d.created_at
        }
        for d in docs
    ]


@app.post("/api/v1/documents/upload")
def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    filename = Path(file.filename or "upload").name

    ext = (
        filename.lower().rsplit(".", 1)[-1]
        if "." in filename else ""
    )

    if ext not in {"pdf", "docx", "txt"}:
        raise HTTPException(
            400,
            "Only PDF, DOCX and TXT files are supported"
        )

    if not file.size or file.size > 20 * 1024 * 1024:
        raise HTTPException(
            400,
            "File must be non-empty and no larger than 20 MB"
        )

    doc_id = str(uuid.uuid4())

    org_dir = Path(settings.upload_dir) / user.organization_id
    org_dir.mkdir(parents=True, exist_ok=True)

    path = org_dir / f"{doc_id}_{filename}"

    with path.open("wb") as out:
        shutil.copyfileobj(file.file, out)

    doc = Document(
        id=doc_id,
        filename=filename,
        stored_path=str(path),
        status="processing",
        organization_id=user.organization_id,
        uploaded_by=user.id
    )

    db.add(doc)
    db.commit()

    try:
        count = ingest(
            str(path),
            filename,
            doc_id,
            user.organization_id
        )

        doc.status = "ready"
        doc.chunk_count = count
        db.commit()

    except Exception as exc:
        logger.exception("Document processing failed for %s", doc_id)
        db.rollback()

        # A user may have removed a document while a long ingestion was
        # running. Re-read it in a clean transaction before updating status.
        persisted_doc = db.get(Document, doc_id)
        if persisted_doc is not None:
            persisted_doc.status = "failed"
            try:
                db.commit()
            except SQLAlchemyError:
                db.rollback()
                logger.exception("Could not mark document %s as failed", doc_id)

        # Remove any partial vectors so failed uploads cannot pollute search.
        try:
            delete_document(doc_id, user.organization_id)
        except Exception:
            logger.exception("Could not clean up partial vectors for %s", doc_id)

        if persisted_doc is None:
            raise HTTPException(
                409,
                "This upload was removed before processing finished."
            ) from exc

        raise HTTPException(
            422,
            "Document processing failed. Check that the file contains extractable text."
        ) from exc

    return {
        "id": doc.id,
        "filename": doc.filename,
        "status": doc.status,
        "chunk_count": doc.chunk_count
    }


@app.delete("/api/v1/documents/{document_id}")
def remove_document(
    document_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    doc = db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.organization_id == user.organization_id
        )
    )

    if not doc:
        raise HTTPException(404, "Document not found")

    delete_document(doc.id, user.organization_id)

    try:
        os.remove(doc.stored_path)
    except OSError:
        pass

    db.delete(doc)
    db.commit()

    return {"deleted": True}


# ---------------- AI CHAT ----------------

@app.post("/api/v1/chat")
async def chat(
    body: ChatRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    started_at = time.perf_counter()

    try:
        if body.conversation_id:
            conv = db.scalar(
                select(Conversation).where(
                    Conversation.id == body.conversation_id,
                    Conversation.user_id == user.id,
                    Conversation.organization_id == user.organization_id
                )
            )

            if not conv:
                raise HTTPException(404, "Conversation not found")

            conversation_id = conv.id
        else:
            conversation_id = str(uuid.uuid4())
            conv = Conversation(
                id=conversation_id,
                user_id=user.id,
                organization_id=user.organization_id,
                title=body.question[:80]
            )
            db.add(conv)

        user_message = Message(
            id=str(uuid.uuid4()),
            conversation_id=conversation_id,
            role="user",
            content=body.question
        )
        db.add(user_message)
        db.commit()

    except HTTPException:
        db.rollback()
        raise
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to save user chat message")
        raise HTTPException(
            503,
            "Database temporarily unavailable. Please retry."
        )

    organization_id = user.organization_id
    retrieval_started = time.perf_counter()

    try:
        # Embeddings and Qdrant are synchronous libraries. Keep them off
        # the ASGI event loop so one slow search cannot stall other users.
        contexts = await asyncio.to_thread(
            retrieve,
            body.question,
            organization_id
        )
    except Exception:
        logger.exception("Document retrieval failed")
        raise HTTPException(
            503,
            "Document search is temporarily unavailable. Please try again."
        )

    retrieval_seconds = time.perf_counter() - retrieval_started

    generation_started = time.perf_counter()
    try:
        response = await answer_question(body.question, contexts)
    except AIProviderError as exc:
        logger.warning(
            "AI response unavailable (HTTP %s): %s",
            exc.status_code,
            exc
        )
        raise HTTPException(
            status_code=exc.status_code,
            detail={
                "message": str(exc),
                "conversation_id": conversation_id
            }
        ) from exc
    except Exception:
        logger.exception("Unexpected AI response generation failure")
        raise HTTPException(
            502,
            "NexusAI encountered an unexpected AI generation error. Please retry."
        )

    generation_seconds = time.perf_counter() - generation_started

    assistant_message = Message(
        id=str(uuid.uuid4()),
        conversation_id=conversation_id,
        role="assistant",
        content=response
    )

    persistence_warning = None
    try:
        db.add(assistant_message)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Could not save assistant response")
        persistence_warning = (
            "The answer was generated but could not be saved "
            "to conversation history."
        )

    logger.info(
        "Chat completed: retrieval=%.2fs generation=%.2fs total=%.2fs sources=%s",
        retrieval_seconds,
        generation_seconds,
        time.perf_counter() - started_at,
        len(contexts)
    )

    return {
        "conversation_id": conversation_id,
        "message_id": assistant_message.id,
        "answer": response,
        "sources": contexts,
        "persistence_warning": persistence_warning
    }


# ---------------- CHAT HISTORY ----------------

@app.get("/api/v1/chat/history")
def chat_history(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    # Sidebar only needs conversation metadata. Loading every message for
    # every conversation here made login and post-chat refreshes grow over time.
    convs = db.scalars(
        select(Conversation)
        .where(
            Conversation.user_id == user.id,
            Conversation.organization_id == user.organization_id
        )
        .order_by(Conversation.created_at.desc())
        .limit(50)
    ).all()

    return [
        {
            "id": conversation.id,
            "title": conversation.title,
            "created_at": conversation.created_at
        }
        for conversation in convs
    ]


@app.get("/api/v1/chat/history/{conversation_id}")
def get_conversation(
    conversation_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    conversation = db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user.id,
            Conversation.organization_id == user.organization_id
        )
    )

    if not conversation:
        raise HTTPException(404, "Conversation not found")

    messages = db.scalars(
        select(Message)
        .where(Message.conversation_id == conversation.id)
        .order_by(Message.created_at)
    ).all()

    return {
        "id": conversation.id,
        "title": conversation.title,
        "messages": [
            {
                "id": message.id,
                "role": message.role,
                "content": message.content
            }
            for message in messages
        ]
    }


# ---------------- DELETE CHAT HISTORY ----------------

@app.delete("/api/v1/chat/history/{conversation_id}")
def delete_chat_history(
    conversation_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    conversation = db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user.id,
            Conversation.organization_id == user.organization_id
        )
    )

    if not conversation:
        raise HTTPException(404, "Conversation not found")

    try:
        db.query(Message).filter(
            Message.conversation_id == conversation_id
        ).delete(synchronize_session=False)

        db.delete(conversation)
        db.commit()

        return {
            "deleted": True,
            "conversation_id": conversation_id
        }

    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to delete conversation")

        raise HTTPException(
            503,
            "Could not delete conversation. Please try again."
        )
