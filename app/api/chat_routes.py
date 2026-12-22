"""Chat streaming and LLM usage endpoints."""

from __future__ import annotations

import json
import logging
import time
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.database.connection import get_db
from app.database.models import LLMCall
from app.services.retrieval_service import (
    format_evidence,
    retrieve_evidence,
)
from controlmap.llm.gateway import LLMGateway

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1", tags=["Chat"])

# Estimated standard paid-tier pricing in USD per million tokens.
# These rates are estimates and should be reviewed when provider pricing changes.
MODEL_PRICING_USD_PER_MILLION: dict[str, tuple[float, float]] = {
    "gemini-3.8-flash": (0.75, 3.75),
    "openai/gpt-oss-20b": (0.075, 0.30),
}


def estimate_cost_inr(
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
) -> float:
    """Estimate request cost in INR from token counts and configured rates."""
    input_rate, output_rate = MODEL_PRICING_USD_PER_MILLION.get(model, (0.0, 0.0))

    cost_usd = (
        max(0, prompt_tokens) * input_rate + max(0, completion_tokens) * output_rate
    ) / 1_000_000

    return round(cost_usd * settings.usd_inr, 6)


class ChatMessage(BaseModel):
    """A message supplied to the LLM gateway."""

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class ChatRequest(BaseModel):
    """Validated chat request."""

    messages: list[ChatMessage] = Field(min_length=1, max_length=20)


class UsageSummary(BaseModel):
    """Aggregated LLM usage statistics."""

    total_requests: int
    successful_requests: int
    failed_requests: int
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost_inr: float
    fallback_requests: int


async def record_call(
    session: AsyncSession,
    *,
    request_id: str,
    provider: str,
    model: str,
    latency_ms: int,
    success: bool,
    error_type: str | None = None,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    fallback_used: bool = False,
    prompt_version: str = "chat_system_v1",
) -> None:
    """Persist usage metadata without storing prompt or response text."""
    cost_inr = estimate_cost_inr(
        model,
        prompt_tokens,
        completion_tokens,
    )

    session.add(
        LLMCall(
            request_id=request_id,
            provider=provider,
            model=model,
            latency_ms=max(0, latency_ms),
            success=success,
            error_type=error_type,
            prompt_tokens=max(0, prompt_tokens),
            completion_tokens=max(0, completion_tokens),
            cost_inr=cost_inr,
            fallback_used=fallback_used,
            prompt_version=prompt_version,
        )
    )
    await session.commit()


@router.post("/chat")
async def chat(
    payload: ChatRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
):
    """Stream a chat response as Server-Sent Events."""
    request_id = request.state.request_id
    messages = [message.model_dump() for message in payload.messages]

    async def event_stream():
        gateway = LLMGateway()
        started = time.perf_counter()
        output_started = False
        request_succeeded = False
        error_type = None

        yield f"event: metadata\ndata: {json.dumps({'request_id': request_id})}\n\n"

        try:
            # Retrieve source passages for the latest user question.
            latest_user_index = next(
                (
                    index
                    for index in range(len(messages) - 1, -1, -1)
                    if messages[index]["role"] == "user"
                ),
                None,
            )

            if latest_user_index is not None:
                question = messages[latest_user_index]["content"]

                try:
                    evidence = await retrieve_evidence(session, question)
                    evidence_context = format_evidence(evidence)

                except Exception:
                    logger.exception(
                        "Source retrieval failed",
                        extra={"request_id": request_id},
                    )
                    evidence_context = (
                        "SOURCE RETRIEVAL UNAVAILABLE: The source database "
                        "could not be searched for this request. Do not "
                        "claim that retrieved documents support your answer. "
                        "Be transparent about uncertainty."
                    )

                messages[latest_user_index]["content"] = (
                    f"{question}\n\n"
                    "--- BEGIN REFERENCE EVIDENCE ---\n"
                    f"{evidence_context}\n"
                    "--- END REFERENCE EVIDENCE ---\n\n"
                    "Answer the original question using the reference "
                    "evidence where relevant. Distinguish supported facts "
                    "from uncertainty. Never invent source citations."
                )

            async for chunk in gateway.stream(messages):
                output_started = True
                yield f"data: {json.dumps({'content': chunk})}\n\n"

            if not output_started:
                raise RuntimeError("The LLM providers returned an empty response.")

            request_succeeded = True
            yield "event: done\ndata: {}\n\n"

        except Exception:
            error_type = "StreamError"
            logger.exception(
                "Chat streaming failed",
                extra={"request_id": request_id},
            )

            yield (
                "event: error\n"
                + "data: "
                + json.dumps(
                    {
                        "request_id": request_id,
                        "detail": "The AI response could not be completed.",
                    }
                )
                + "\n\n"
            )

        finally:
            elapsed_ms = int((time.perf_counter() - started) * 1000)

            try:
                await record_call(
                    session,
                    request_id=request_id,
                    provider=gateway.last_provider,
                    model=gateway.last_model,
                    latency_ms=elapsed_ms,
                    success=request_succeeded,
                    error_type=error_type,
                    prompt_tokens=gateway.last_prompt_tokens,
                    completion_tokens=gateway.last_completion_tokens,
                    fallback_used=gateway.last_fallback_used,
                    prompt_version=gateway.prompt_version,
                )
            except Exception:
                logger.exception(
                    "Failed to record LLM usage",
                    extra={"request_id": request_id},
                )

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "X-Request-ID": request_id,
        },
    )


@router.get("/usage", response_model=UsageSummary)
async def usage(
    session: AsyncSession = Depends(get_db),
) -> UsageSummary:
    """Return aggregate LLM usage statistics."""
    statement = select(
        func.count(LLMCall.id),
        func.count(LLMCall.id).filter(LLMCall.success.is_(True)),
        func.count(LLMCall.id).filter(LLMCall.success.is_(False)),
        func.coalesce(func.sum(LLMCall.prompt_tokens), 0),
        func.coalesce(func.sum(LLMCall.completion_tokens), 0),
        func.coalesce(func.sum(LLMCall.cost_inr), 0.0),
        func.count(LLMCall.id).filter(LLMCall.fallback_used.is_(True)),
    )

    try:
        result = await session.execute(statement)
        row = result.one()
    except Exception as exc:
        logger.exception("Unable to retrieve LLM usage")
        raise HTTPException(
            status_code=503,
            detail="Usage statistics are temporarily unavailable.",
        ) from exc

    prompt_tokens = int(row[3])
    completion_tokens = int(row[4])

    return UsageSummary(
        total_requests=int(row[0]),
        successful_requests=int(row[1]),
        failed_requests=int(row[2]),
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=prompt_tokens + completion_tokens,
        estimated_cost_inr=round(float(row[5]), 6),
        fallback_requests=int(row[6]),
    )
