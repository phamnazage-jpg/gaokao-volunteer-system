"""JSON API surface used by the React Sprint 3 frontend.

These routes intentionally do not replace the existing HTML public portal
routes. They provide typed JSON contracts so the React hooks can be generated
from FastAPI OpenAPI instead of drifting as hand-written client code.
"""

from __future__ import annotations

import base64
import os
import secrets
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from typing import Literal, Any, cast
from uuid import uuid4

import secrets as _secrets
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from admin.rate_limit import request_api_write_limit

from admin.auth import require_role
from admin.config import Settings, get_settings_dep
from admin.db import AdminUser
from data.majors_catalog.loader import MajorsCatalogLoader
from data.share.short_link import ShortLinkService, build_url


_STORE_MAX_ENTRIES = int(os.environ.get("GAOKAO_REACT_STORE_MAX_ENTRIES", "2000"))


class _BoundedStore(dict):
    """容量受限的内存 store，防止匿名写入导致进程内存无限增长。

    超过上限时按插入顺序淘汰最早条目（FIFO）。

    注意：这是匿名 MVP 的 DoS 缓解；按用户/会话的数据隔离仍是后续设计项。
    """

    def __init__(self, max_size: int | None = None) -> None:
        super().__init__()
        self._max_size = max_size if max_size is not None else _STORE_MAX_ENTRIES

    def __setitem__(self, key: object, value: object) -> None:
        if key not in self and len(self) >= self._max_size:
            oldest = next(iter(self), None)
            if oldest is not None:
                super().__delitem__(oldest)
        super().__setitem__(key, value)


_SESSION_COOKIE = "gaokao_session"
_SESSION_MAX_AGE = 86400 * 30  # 30 days


def _get_session_id(
    request: Request,
    response: Response,
    gaokao_session: str | None = Cookie(default=None),
) -> str:
    """从 cookie 读取 session ID；无则生成新 ID 并写入 cookie。"""
    sid = gaokao_session
    if not sid or len(sid) < 16:
        sid = _secrets.token_urlsafe(24)
        response.set_cookie(
            _SESSION_COOKIE,
            sid,
            max_age=_SESSION_MAX_AGE,
            httponly=True,
            samesite="lax",
        )
    return sid


def _session_store(request: Request, name: str) -> dict[str, _BoundedStore]:
    """按 session_id 隔离的嵌套 store：store[sid][item_id] = item。"""
    root = getattr(request.app.state, name, None)
    if not isinstance(root, dict):
        root = {}
        setattr(request.app.state, name, root)
    return root


def _scoped_store(request: Request, name: str, sid: str) -> _BoundedStore:
    root = _session_store(request, name)
    if sid not in root:
        root[sid] = _BoundedStore()
    return root[sid]


router = APIRouter(
    prefix="/api",
    tags=["react-sprint3"],
    # T0-2 方案 A：匿名可用架构下的写端点 per-IP 速率限制（防匿名滥用）。
    dependencies=[Depends(request_api_write_limit())],
)

ScoreType = Literal["physics", "history"]
ReviewStatus = Literal[
    "pending",
    "in_progress",
    "approved",
    "rejected",
    "changes_requested",
]
ReviewAction = Literal["approve", "reject", "request_changes"]
ProviderId = Literal["claude", "gpt", "gemini", "deepseek"]
PosterTemplate = Literal["classic", "modern", "minimal"]


class ScoreLineItem(BaseModel):
    batch: str
    score: float
    rank: int


class ScoreLineResponse(BaseModel):
    province: str
    year: int
    scoreType: ScoreType
    lines: list[ScoreLineItem]


class RankEstimatorResponse(BaseModel):
    province: str
    year: int
    scoreType: ScoreType
    rank: int
    equivalentScore: float


class MajorItem(BaseModel):
    id: str
    name: str
    category: str
    discipline: str = ""
    training: str = ""
    core_courses: list[str] = []
    employment: list[str] = []


class DataProvenance(BaseModel):
    """数据来源证据（D3-P1 证据化）。"""

    evidence_level: str = ""  # official_release / official_derived / seed_estimated
    publisher: str | None = None
    source_url: str | None = None
    fetched_at: str | None = None
    verified_by: str | None = None
    note: str = ""


class MajorScoreItem(BaseModel):
    school: str
    province: str
    min_score: int | None = None
    min_rank: int | None = None
    batch: str = ""


class MajorScoreResponse(BaseModel):
    major_name: str
    year: int
    province_count: int
    scores: list[MajorScoreItem]
    provenance: DataProvenance | None = None


class MajorRankingItem(BaseModel):
    school: str
    rank: int
    prev_rank: int | None = None
    tier: str = ""
    score: float | None = None
    # 校友会分榜字段（软科条目为空）
    track: str = ""
    star: str = ""
    is_key_discipline: bool = False
    is_double_first_class: bool = False


class MajorRankingResponse(BaseModel):
    major_name: str
    year: int
    source: str
    ranking_system: str = ""
    discipline_code: str | None = None
    rankings: list[MajorRankingItem]
    provenance: DataProvenance | None = None
    # 旁路口径：金平果本科专业排名（与主榜软科 BCSR 学科口径不同，不混排）
    alternate_rankings: list[MajorRankingItem] = []
    alternate_source: str = ""


class DisciplineEvalItem(BaseModel):
    """学科评估维度：某学科下某高校的评估等级（第五轮官宣汇总）。"""

    school: str
    grade_raw: str = ""  # 原话（可能模糊，如"取得突破"）
    grade_inferred: str = ""  # 推测等级 或 第四轮等级（参考）
    time: str = ""
    source: str = ""
    channel: str = ""
    url: str = ""
    archive: str = ""
    note: str = ""


class DisciplineEvalResponse(BaseModel):
    """第五轮学科评估·单学科查询响应。"""

    discipline: str
    count: int
    schools: list[DisciplineEvalItem]
    provenance: DataProvenance | None = None


class MajorEmploymentMetrics(BaseModel):
    employment_rate: float | None = None
    avg_salary: int | None = None
    salary_p25: int | None = None
    salary_p50: int | None = None
    salary_p75: int | None = None
    salary_p90: int | None = None
    unemployment_rate: float | None = None
    job_match_rate: float | None = None
    satisfaction: float | None = None
    further_study_rate: float | None = None


class OccupationDirection(BaseModel):
    name: str
    ratio: str | None = None  # 人数占比(%)，字符串保留原始精度


class PostgraduateMajor(BaseModel):
    code: str | None = None
    name: str | None = None


class OfficialEmploymentMetrics(BaseModel):
    """学职平台（教育部/学信网）官方「毕业发展」维度。"""

    employment_satisfaction: dict | None = (
        None  # {weighted_avg, sample_count, school_with_data}
    )
    occupation_directions: list[OccupationDirection] = []
    expected_directions: list[OccupationDirection] = []
    entrepreneurship_industries: list[str] = []
    postgraduate_majors: list[PostgraduateMajor] = []
    direction_scope: str = ""  # 空=本专业；非空=回退的专业类名
    school_count: int = 0
    # basicVo 学生评价维度（平台发布的结构化评分+样本量，非就业率/薪资）
    rating: dict | None = None
    source: str = ""
    provenance: DataProvenance | None = None


class MajorEmploymentResponse(BaseModel):
    major_name: str
    year: int
    source: str
    metrics: MajorEmploymentMetrics
    top_industries: list[dict] = []
    top_employers: list[str] = []
    top_cities: list[dict] = []
    career_paths: list[dict] = []
    provenance: DataProvenance | None = None
    official: OfficialEmploymentMetrics | None = (
        None  # 官方维度（学职平台）；与估算 metrics 严格分离
    )


class MajorsResponse(BaseModel):
    majors: list[MajorItem]
    total: int


class SchoolItem(BaseModel):
    id: str
    name: str
    province: str
    is985: bool
    is211: bool


class SchoolsResponse(BaseModel):
    schools: list[SchoolItem]
    total: int


class ReviewStartInput(BaseModel):
    planId: str = Field(min_length=1)
    reviewerId: str | None = None


class ReviewStatusResponse(BaseModel):
    id: str
    planId: str
    status: ReviewStatus
    reviewerId: str | None = None
    comment: str | None = None
    updatedAt: str


class ReviewActionInput(BaseModel):
    action: ReviewAction
    reviewId: str = Field(min_length=1)
    comment: str | None = None


class PosterGenerateInput(BaseModel):
    planId: str = Field(min_length=1)
    template: PosterTemplate = "classic"


class PosterGenerateResponse(BaseModel):
    jobId: str
    status: Literal["queued", "processing", "completed", "failed"] = "completed"
    progress: int = Field(default=100, ge=0, le=100)
    posterUrl: str | None = None
    qrCode: str | None = None
    expiresAt: str | None = None


class PosterStatusResponse(BaseModel):
    jobId: str
    status: Literal["queued", "processing", "completed", "failed"]
    progress: int = Field(ge=0, le=100)
    posterUrl: str | None = None
    qrCode: str | None = None
    expiresAt: str | None = None
    updatedAt: str


class LLMConfigResponse(BaseModel):
    currentProvider: ProviderId
    fallbackOrder: list[ProviderId]
    availableProviders: list[ProviderId]


class AuditEnhanceInput(BaseModel):
    planId: str
    enhancementType: Literal["detail", "risk", "suggestion"] = "detail"
    baseAudit: dict | None = None


class Recommendation(BaseModel):
    title: str
    detail: str
    priority: Literal["low", "medium", "high"]


class AuditEnhancementResponse(BaseModel):
    summary: str
    recommendations: list[Recommendation]
    provider: ProviderId


class LLMEnhanceStatusResponse(BaseModel):
    planId: str
    status: Literal["queued", "processing", "completed", "failed"]
    progress: int = Field(ge=0, le=100)
    currentStep: str
    updatedAt: str


class ShareLinkStatsResponse(BaseModel):
    views: int
    uniqueVisitors: int
    lastAccessedAt: str | None = None


class ChatProfile(BaseModel):
    province: str | None = None
    score: int | None = Field(default=None, ge=0, le=750)
    rank: int | None = Field(default=None, ge=1)
    subjects: list[str] | None = None


class ChatSendInput(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    sessionId: str | None = None
    userName: str | None = None
    profile: ChatProfile | None = None


class ChatMessageResponse(BaseModel):
    id: str
    role: Literal["user", "assistant", "system"]
    content: str
    data: dict[str, Any] | None = None
    timestamp: str


class ChatSendResponse(BaseModel):
    sessionId: str
    userMessageId: str
    assistantMessageId: str
    assistantMessage: ChatMessageResponse


class ChatStreamResponse(BaseModel):
    content: str
    status: Literal["idle", "thinking", "paused", "stopped"] = "idle"
    done: bool = True


class ChatHistoryResponse(BaseModel):
    sessionId: str
    messages: list[ChatMessageResponse]


class ConsultationItem(BaseModel):
    id: str
    title: str
    messageCount: int
    createdAt: str
    updatedAt: str


class ConsultationListResponse(BaseModel):
    consultations: list[ConsultationItem]
    total: int


class ConsultationDetailResponse(BaseModel):
    id: str
    title: str
    messages: list[ChatMessageResponse]
    createdAt: str
    updatedAt: str


class PlanChoice(BaseModel):
    university: str
    major: str
    estScore: float
    probability: float
    risk: str
    riskType: str
    reason: str


class PlanResponse(BaseModel):
    id: str
    name: str
    rush: list[PlanChoice]
    stable: list[PlanChoice]
    safe: list[PlanChoice]
    createdAt: str


class PlanListResponse(BaseModel):
    plans: list[PlanResponse]
    total: int


class SuccessResponse(BaseModel):
    success: bool = True


class ConsultationCreateInput(BaseModel):
    title: str | None = Field(default=None, max_length=100)


class ConsultationUpdateInput(BaseModel):
    title: str | None = Field(default=None, max_length=100)
    messages: list[ChatMessageResponse] | None = None


class PlanProfile(BaseModel):
    province: str
    score: int = Field(ge=0, le=750)
    rank: int = Field(ge=1)
    subjects: list[str]


class PlanCreateInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    profile: PlanProfile | None = None
    rush: list[PlanChoice] = Field(default_factory=list)
    stable: list[PlanChoice] = Field(default_factory=list)
    safe: list[PlanChoice] = Field(default_factory=list)


class PlanUpdateInput(BaseModel):
    name: str | None = Field(default=None, max_length=100)
    profile: PlanProfile | None = None
    rush: list[PlanChoice] | None = None
    stable: list[PlanChoice] | None = None
    safe: list[PlanChoice] | None = None


class AssessmentInput(BaseModel):
    province: str
    score: int = Field(ge=0, le=750)
    rank: int = Field(ge=1)
    subjects: list[str]


class AssessmentResponse(BaseModel):
    assessmentId: str
    estimatedRank: int
    recommendedPlans: list[PlanResponse]


class AuditSubmitInput(BaseModel):
    planId: str
    planContent: str = Field(min_length=1)


class AuditRisk(BaseModel):
    index: int
    level: Literal["低", "中", "高"]
    title: str
    description: str


class AuditResponse(BaseModel):
    auditId: str
    status: Literal["pending", "processing", "completed", "failed"]
    risks: list[AuditRisk]
    score: float = Field(ge=0, le=100)


class AuditStatusResponse(BaseModel):
    auditId: str
    status: Literal["pending", "processing", "completed", "failed"]
    progress: int = Field(ge=0, le=100)


class AdminShareLinkItem(BaseModel):
    code: str
    share_url: str
    result_type: Literal["review_result", "report"] = "report"
    target_id: str
    created_at: str | None = None
    expires_at_iso: str | None = None
    revoked: bool = False
    access_count: int = 0
    unique_visitors: int = 0
    last_access_at_iso: str | None = None


class AdminShareLinksResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[AdminShareLinkItem]


class AdminShareLinkTrendPoint(BaseModel):
    date: str
    views: int


class AdminShareLinkAuditLog(BaseModel):
    id: str
    action: str
    actor: str | None = None
    createdAt: str | None = None
    note: str | None = None


class AdminShareLinkDetailResponse(BaseModel):
    link: AdminShareLinkItem
    stats: ShareLinkStatsResponse
    trend: list[AdminShareLinkTrendPoint]
    auditLogs: list[AdminShareLinkAuditLog]


class AdminPostersResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[PosterStatusResponse]


class PortalCWBResponse(BaseModel):
    token: str
    province: str
    year: int
    scoreType: ScoreType
    score: float
    rank: int
    equivalentScore: float


class PortalSchool(BaseModel):
    id: str
    name: str
    majors: list[str]
    admissionProbability: Literal["冲", "稳", "保"]


class PortalPlanPayload(BaseModel):
    id: str
    title: str
    schools: list[PortalSchool]


class PortalFullPlanResponse(BaseModel):
    token: str
    plan: PortalPlanPayload
    createdAt: str


_CATALOG_ROOT = Path(__file__).resolve().parents[2] / "data" / "majors_catalog"
_FALLBACK_PROVINCE = "湖南"
_SCHOOLS = [
    SchoolItem(id="10001", name="北京大学", province="北京", is985=True, is211=True),
    SchoolItem(id="10532", name="湖南大学", province="湖南", is985=True, is211=True),
    SchoolItem(id="10533", name="中南大学", province="湖南", is985=True, is211=True),
    SchoolItem(
        id="10536", name="长沙理工大学", province="湖南", is985=False, is211=False
    ),
]
_ONE_PIXEL_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p9sAAAAASUVORK5CYII="
)


def _consultation_store(request: Request, sid: str) -> _BoundedStore:
    return _scoped_store(request, "react_consultations", sid)


def _sample_plan(plan_id: str = "plan-001") -> PlanResponse:
    return PlanResponse(
        id=plan_id,
        name="广东物理 620 冲稳保方案",
        rush=[
            PlanChoice(
                university="中山大学",
                major="计算机类",
                estScore=625,
                probability=42,
                risk="冲刺",
                riskType="rush",
                reason="学校层次高，适合作为冲刺选项，需结合当年位次复核。",
            )
        ],
        stable=[
            PlanChoice(
                university="华南师范大学",
                major="软件工程",
                estScore=612,
                probability=72,
                risk="稳妥",
                riskType="stable",
                reason="分数与往年录取区间接近，适合作为主体稳妥选择。",
            )
        ],
        safe=[
            PlanChoice(
                university="广东工业大学",
                major="自动化",
                estScore=595,
                probability=88,
                risk="保底",
                riskType="safe",
                reason="录取余量相对充足，可降低整体滑档风险。",
            )
        ],
        createdAt="2026-07-06T00:00:00+00:00",
    )


def _audit_store(request: Request, sid: str) -> _BoundedStore:
    return _scoped_store(request, "react_audits", sid)


def _share_result_type(note: str | None) -> Literal["review_result", "report"]:
    prefix = str(note or "").partition(":")[0]
    return "review_result" if prefix == "review_result" else "report"


def _share_item(
    link: Any,
    request: Request,
    result_type: Literal["review_result", "report"] | None = None,
) -> AdminShareLinkItem:
    data = link.to_dict()
    stats = (
        ShortLinkService(
            db_path=getattr(request.app.state.settings, "share_db_path")
        ).get_stats(link.code)
        or {}
    )
    resolved_type = result_type or _share_result_type(link.note)
    return AdminShareLinkItem(
        code=link.code,
        share_url=build_url(link.code, base=str(request.base_url).rstrip("/")),
        result_type=resolved_type,
        target_id=link.report_id,
        created_at=data.get("created_at_iso"),
        expires_at_iso=data.get("expires_at_iso"),
        revoked=bool(link.revoked),
        access_count=int(stats.get("access_count") or link.access_count or 0),
        unique_visitors=int(stats.get("unique_visitors") or 0),
        last_access_at_iso=stats.get("last_access_at_iso")
        or data.get("last_access_at_iso"),
    )


def _share_stats(stats: dict[str, Any] | None) -> ShareLinkStatsResponse:
    stats = stats or {}
    return ShareLinkStatsResponse(
        views=int(stats.get("access_count") or 0),
        uniqueVisitors=int(stats.get("unique_visitors") or 0),
        lastAccessedAt=stats.get("last_access_at_iso"),
    )


def _share_trend(stats: dict[str, Any] | None) -> list[AdminShareLinkTrendPoint]:
    return [
        AdminShareLinkTrendPoint(
            date=str(item.get("date") or ""), views=int(item.get("access_count") or 0)
        )
        for item in list((stats or {}).get("daily_accesses") or [])
        if isinstance(item, dict)
    ]


def _plan_store(request: Request, sid: str) -> _BoundedStore:
    return _scoped_store(request, "react_plans", sid)


def _chat_reply(payload: ChatSendInput) -> str:
    profile = payload.profile
    facts = []
    if profile and profile.province:
        facts.append(f"省份：{profile.province}")
    if profile and profile.score is not None:
        facts.append(f"分数：{profile.score}")
    if profile and profile.rank is not None:
        facts.append(f"位次：{profile.rank}")
    if profile and profile.subjects:
        facts.append(f"选科：{'/'.join(profile.subjects)}")
    fact_text = "；".join(facts) if facts else "暂未提供完整分数、位次和选科"
    return (
        f"我已收到你的问题：{payload.message}。\n\n"
        f"当前资料：{fact_text}。\n\n"
        "你可以继续补充分数、位次、选科和目标城市；资料完整后，我会按冲刺、稳妥、保底三档给出建议。"
    )


def _chat_response(
    payload: ChatSendInput, request: Request, sid: str = ""
) -> ChatSendResponse:
    session_id = payload.sessionId or str(uuid4())
    now = _now_iso()
    user_message = ChatMessageResponse(
        id=f"user-{secrets.token_hex(4)}",
        role="user",
        content=payload.message,
        timestamp=now,
    )
    assistant_message = ChatMessageResponse(
        id=f"assistant-{secrets.token_hex(4)}",
        role="assistant",
        content=_chat_reply(payload),
        timestamp=now,
    )
    title = payload.message.strip()[:32] or "新咨询"
    _consultation_store(request, sid)[session_id] = ConsultationDetailResponse(
        id=session_id,
        title=title,
        messages=[user_message, assistant_message],
        createdAt=now,
        updatedAt=now,
    )
    return ChatSendResponse(
        sessionId=session_id,
        userMessageId=user_message.id,
        assistantMessageId=assistant_message.id,
        assistantMessage=assistant_message,
    )


@router.post("/chat/send", response_model=ChatSendResponse)
def send_chat_message(
    payload: ChatSendInput, request: Request, sid: str = Depends(_get_session_id)
) -> ChatSendResponse:
    return _chat_response(payload, request, sid)


@router.post("/chat/stream", response_model=ChatStreamResponse)
def stream_chat_message(
    payload: ChatSendInput, request: Request, sid: str = Depends(_get_session_id)
) -> ChatStreamResponse:
    response = _chat_response(payload, request, sid)
    return ChatStreamResponse(content=response.assistantMessage.content)


@router.get("/chat/history", response_model=ChatHistoryResponse)
def get_chat_history(
    sessionId: str, request: Request, sid: str = Depends(_get_session_id)
) -> ChatHistoryResponse:
    consultation = _consultation_store(request, sid).get(sessionId)
    if consultation is None:
        raise HTTPException(status_code=404, detail="chat history not found")
    return ChatHistoryResponse(sessionId=sessionId, messages=consultation.messages)


@router.get("/consultations", response_model=ConsultationListResponse)
def list_consultations(
    request: Request, sid: str = Depends(_get_session_id)
) -> ConsultationListResponse:
    items = [
        ConsultationItem(
            id=item.id,
            title=item.title,
            messageCount=len(item.messages),
            createdAt=item.createdAt,
            updatedAt=item.updatedAt,
        )
        for item in _consultation_store(request, sid).values()
    ]
    return ConsultationListResponse(consultations=items, total=len(items))


@router.post("/consultations", response_model=ConsultationItem)
def create_consultation(
    payload: ConsultationCreateInput,
    request: Request,
    sid: str = Depends(_get_session_id),
) -> ConsultationItem:
    now = _now_iso()
    consultation_id = str(uuid4())
    title = (payload.title or "新咨询").strip() or "新咨询"
    _consultation_store(request, sid)[consultation_id] = ConsultationDetailResponse(
        id=consultation_id,
        title=title,
        messages=[],
        createdAt=now,
        updatedAt=now,
    )
    return ConsultationItem(
        id=consultation_id, title=title, messageCount=0, createdAt=now, updatedAt=now
    )


@router.get(
    "/consultations/{consultation_id}", response_model=ConsultationDetailResponse
)
def get_consultation(
    consultation_id: str, request: Request, sid: str = Depends(_get_session_id)
) -> ConsultationDetailResponse:
    consultation = _consultation_store(request, sid).get(consultation_id)
    if consultation is None:
        raise HTTPException(status_code=404, detail="consultation not found")
    return consultation


@router.patch("/consultations/{consultation_id}", response_model=SuccessResponse)
def update_consultation(
    consultation_id: str,
    payload: ConsultationUpdateInput,
    request: Request,
    sid: str = Depends(_get_session_id),
) -> SuccessResponse:
    store = _consultation_store(request, sid)
    consultation = store.get(consultation_id)
    if consultation is None:
        raise HTTPException(status_code=404, detail="consultation not found")
    store[consultation_id] = consultation.model_copy(
        update={
            "title": payload.title or consultation.title,
            "messages": payload.messages
            if payload.messages is not None
            else consultation.messages,
            "updatedAt": _now_iso(),
        }
    )
    return SuccessResponse()


@router.delete("/consultations/{consultation_id}", response_model=SuccessResponse)
def delete_consultation(
    consultation_id: str, request: Request, sid: str = Depends(_get_session_id)
) -> SuccessResponse:
    if _consultation_store(request, sid).pop(consultation_id, None) is None:
        raise HTTPException(status_code=404, detail="consultation not found")
    return SuccessResponse()


@router.get("/plans", response_model=PlanListResponse)
def list_plans(
    request: Request, sid: str = Depends(_get_session_id)
) -> PlanListResponse:
    plans = list(_plan_store(request, sid).values())
    return PlanListResponse(plans=plans, total=len(plans))


@router.post("/plans", response_model=PlanResponse)
def create_plan(
    payload: PlanCreateInput, request: Request, sid: str = Depends(_get_session_id)
) -> PlanResponse:
    plan_id = f"plan_{secrets.token_hex(4)}"
    plan = PlanResponse(
        id=plan_id,
        name=payload.name,
        rush=payload.rush,
        stable=payload.stable,
        safe=payload.safe,
        createdAt=_now_iso(),
    )
    _plan_store(request, sid)[plan_id] = plan
    return plan


@router.get("/plans/{plan_id}", response_model=PlanResponse)
def get_plan(
    plan_id: str, request: Request, sid: str = Depends(_get_session_id)
) -> PlanResponse:
    plan = _plan_store(request, sid).get(plan_id)
    if plan is None and plan_id == "plan-001":
        plan = _sample_plan(plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="plan not found")
    return plan


@router.put("/plans/{plan_id}", response_model=PlanResponse)
def update_plan(
    plan_id: str,
    payload: PlanUpdateInput,
    request: Request,
    sid: str = Depends(_get_session_id),
) -> PlanResponse:
    store = _plan_store(request, sid)
    plan = store.get(plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="plan not found")
    updated = plan.model_copy(
        update={
            "name": payload.name if payload.name is not None else plan.name,
            "rush": payload.rush if payload.rush is not None else plan.rush,
            "stable": payload.stable if payload.stable is not None else plan.stable,
            "safe": payload.safe if payload.safe is not None else plan.safe,
        }
    )
    store[plan_id] = updated
    return updated


@router.delete("/plans/{plan_id}", response_model=SuccessResponse)
def delete_plan(
    plan_id: str, request: Request, sid: str = Depends(_get_session_id)
) -> SuccessResponse:
    if _plan_store(request, sid).pop(plan_id, None) is None:
        raise HTTPException(status_code=404, detail="plan not found")
    return SuccessResponse()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _review_store(request: Request, sid: str) -> _BoundedStore:
    return _scoped_store(request, "react_sprint3_reviews", sid)


def _poster_store(request: Request, sid: str) -> _BoundedStore:
    return _scoped_store(request, "react_sprint4_posters", sid)


def _catalog_loader() -> MajorsCatalogLoader:
    return MajorsCatalogLoader.from_catalog_root(_CATALOG_ROOT)


@router.get("/data-query/score-line", response_model=ScoreLineResponse)
def get_score_line(
    province: str,
    year: int,
    scoreType: ScoreType,
) -> ScoreLineResponse:
    base_score = 422 if scoreType == "physics" else 438
    return ScoreLineResponse(
        province=province or _FALLBACK_PROVINCE,
        year=year,
        scoreType=scoreType,
        lines=[
            ScoreLineItem(batch="本科批", score=base_score, rank=102000),
            ScoreLineItem(
                batch="特殊类型招生控制线", score=base_score + 55, rank=42000
            ),
        ],
    )


@router.get("/data-query/rank-estimator", response_model=RankEstimatorResponse)
def get_rank_estimator(
    province: str,
    year: int,
    scoreType: ScoreType,
    rank: int,
) -> RankEstimatorResponse:
    if rank < 0:
        raise HTTPException(status_code=422, detail="rank must be non-negative")
    equivalent = max(150, 680 - rank / 350)
    if scoreType == "history":
        equivalent -= 12
    return RankEstimatorResponse(
        province=province or _FALLBACK_PROVINCE,
        year=year,
        scoreType=scoreType,
        rank=rank,
        equivalentScore=round(equivalent, 1),
    )


@router.get("/data-query/majors", response_model=MajorsResponse)
def list_majors(keyword: str | None = None) -> MajorsResponse:
    needle = (keyword or "").strip()
    majors = []
    for major in _catalog_loader()._majors:  # existing loader has no public list method
        if needle and needle not in major.name and needle not in major.code:
            continue
        majors.append(
            MajorItem(
                id=major.code,
                name=major.name,
                category=major.category,
                discipline=getattr(major, "discipline", ""),
                training=getattr(major, "training", ""),
                core_courses=getattr(major, "core_courses", []),
                employment=getattr(major, "employment", []),
            )
        )
        if len(majors) >= 20:
            break
    return MajorsResponse(majors=majors, total=len(majors))


@router.get("/data-query/majors/{major_code}/scores", response_model=MajorScoreResponse)
def get_major_scores(major_code: str, year: int = 2026) -> MajorScoreResponse:
    """专业分数数据——各省投档分数/位次。"""
    import hashlib

    scores_dir = _CATALOG_ROOT / "scores" / str(year)
    # scores 数据文件按 md5(major_name) 命名（生成侧约定），
    # 因此需先把 major_code 解析为专业名；无法解析时直接 404。
    major = _catalog_loader().lookup(major_code)
    major_name = major.name if major is not None else major_code
    fname = hashlib.md5(major_name.encode("utf-8")).hexdigest()[:8] + ".json"
    fpath = scores_dir / fname
    if not fpath.exists():
        raise HTTPException(status_code=404, detail="score data not found")
    data = json.loads(fpath.read_text(encoding="utf-8"))
    scores = []
    for prov in data.get("provinces", []):
        for sc in prov.get("schools", []):
            scores.append(
                MajorScoreItem(
                    school=sc.get("school", ""),
                    province=prov.get("province", ""),
                    min_score=sc.get("min_score"),
                    min_rank=sc.get("min_rank"),
                    batch=sc.get("batch", ""),
                )
            )
    return MajorScoreResponse(
        major_name=data.get("major_name", ""),
        year=data.get("year", year),
        province_count=data.get("province_count", 0),
        scores=scores,
        provenance=DataProvenance(**(data.get("provenance") or {})) or None,
    )


def _resolve_catalog_file(kind: str, year: int, major_code: str) -> Path | None:
    """在 <kind>/<year>/ 下按专业码取文件，支持旧码/新码双向回退。

    衍生数据按年归档：旧年份文件沿用当年目录代码，新年份用当前代码。
    因此两种查询都要能命中：
      - 新码查旧年（2026 目录 140007T 查 2024 数据）
      - 旧码查新年（外部仍用 101011T 查 2026 数据）
    """
    base_dir = _CATALOG_ROOT / kind / str(year)
    if not base_dir.is_dir():
        return None
    loader = _catalog_loader()
    for candidate in loader.code_candidates(major_code):
        fpath = base_dir / f"{candidate}.json"
        if fpath.exists():
            return fpath
    return None


@router.get(
    "/data-query/majors/{major_code}/rankings", response_model=MajorRankingResponse
)
def get_major_rankings(major_code: str, year: int = 2024) -> MajorRankingResponse:
    """专业排行数据——学科评估/软科排名。"""
    fpath = _resolve_catalog_file("rankings", year, major_code)
    data = json.loads(fpath.read_text(encoding="utf-8")) if fpath else None
    rankings = [MajorRankingItem(**r) for r in (data or {}).get("rankings", [])]
    # 官方 BCSR 文件用 ranking_system 而非 source；此处归一化，
    # 避免 687+ 份官方数据的来源在 API 层退化为空串。
    source = (data or {}).get("source") or (data or {}).get("ranking_system") or ""

    # 旁路：金平果本科专业排名（独立目录，保留原始口径，不覆盖 BCSR 主榜）
    alternate: list[MajorRankingItem] = []
    alternate_system = ""
    npath = _resolve_catalog_file("rankings_nseac", year, major_code)
    nd: dict | None = None
    if npath is not None:
        nd = json.loads(npath.read_text(encoding="utf-8"))
        alternate = [MajorRankingItem(**r) for r in nd.get("rankings", [])]
        alternate_system = nd.get("ranking_system", "")

    if data is None and nd is None:
        raise HTTPException(status_code=404, detail="ranking data not found")

    # 仅旁路数据时：主榜留空，名称/来源/证据取自旁路榜单
    if data is None:
        assert nd is not None  # 上方已排除 data 与 nd 同时为 None
        return MajorRankingResponse(
            major_name=nd.get("major_name", ""),
            year=nd.get("year", year),
            source=alternate_system,
            ranking_system=alternate_system,
            discipline_code=None,
            rankings=[],
            provenance=DataProvenance(**(nd.get("provenance") or {})) or None,
            alternate_rankings=alternate,
            alternate_source=alternate_system,
        )

    return MajorRankingResponse(
        major_name=data.get("major_name", ""),
        year=data.get("year", year),
        source=source,
        ranking_system=data.get("ranking_system", ""),
        discipline_code=data.get("discipline_code"),
        rankings=rankings,
        provenance=DataProvenance(**(data.get("provenance") or {})) or None,
        alternate_rankings=alternate,
        alternate_source=alternate_system,
    )


# ========== 第五轮学科评估（学科×高校×等级，官宣汇总维度） ==========
_DISCIPLINE_EVAL_ROOT = _CATALOG_ROOT / "discipline_eval_5th"


@router.get("/data-query/disciplines", response_model=list[str])
def list_disciplines() -> list[str]:
    """列出所有收录了第五轮学科评估的学科名（供前端下拉）。数据为各校官宣汇总，非官方完整榜单。"""
    fpath = _DISCIPLINE_EVAL_ROOT / "discipline_index.json"
    if not fpath.exists():
        return []
    data = json.loads(fpath.read_text(encoding="utf-8"))
    return sorted((data.get("disciplines") or {}).keys())


@router.get(
    "/data-query/disciplines/{discipline}/evaluation",
    response_model=DisciplineEvalResponse,
)
def get_discipline_evaluation(discipline: str) -> DisciplineEvalResponse:
    """查询某学科下各高校的第五轮学科评估等级（官宣汇总，带逐条出处）。

    数据性质：教育部官方不公开第五轮结果，本数据为各校官方渠道自宣汇总，
    evidence_level=seed_estimated，仅供参考，不作为录取依据。
    """
    fpath = _DISCIPLINE_EVAL_ROOT / "discipline_index.json"
    if not fpath.exists():
        raise HTTPException(status_code=404, detail="discipline_eval data not found")
    data = json.loads(fpath.read_text(encoding="utf-8"))
    entry = (data.get("disciplines") or {}).get(discipline)
    if not entry:
        raise HTTPException(
            status_code=404, detail=f"discipline '{discipline}' not found"
        )
    items = [DisciplineEvalItem(**s) for s in entry.get("schools", [])]
    prov_raw = (data.get("meta") or {}).get("provenance") or {}
    # DataProvenance 只接受固定字段，过滤掉扩展键(source_repo/declared_source等)
    prov = DataProvenance(
        evidence_level=prov_raw.get("evidence_level", ""),
        publisher=prov_raw.get("publisher"),
        source_url=prov_raw.get("source_url") or prov_raw.get("source_repo"),
        fetched_at=prov_raw.get("fetched_at"),
        verified_by=prov_raw.get("verified_by"),
        note=prov_raw.get("note", ""),
    )
    return DisciplineEvalResponse(
        discipline=discipline,
        count=entry.get("count", len(items)),
        schools=items,
        provenance=prov,
    )


@router.get(
    "/data-query/majors/{major_code}/employment", response_model=MajorEmploymentResponse
)
def get_major_employment(major_code: str, year: int = 2024) -> MajorEmploymentResponse:
    """专业就业数据——双证据：估算指标（metrics）+ 官方维度（official，学职平台）。

    两者严格分离：metrics 为估算（seed_estimated + 强警示），official 为
    教育部/学信网学职平台官方「毕业发展」数据（official_release）。
    """
    fpath = _resolve_catalog_file("employment", year, major_code)
    data = json.loads(fpath.read_text(encoding="utf-8")) if fpath else None

    # 官方维度（可独立存在：2026-11 批量扩展后多数专业只有官方数据，无估算指标）
    official: OfficialEmploymentMetrics | None = None
    official_doc: dict | None = None
    ofpath = _resolve_catalog_file("employment_official", year, major_code)
    if ofpath is not None:
        od = json.loads(ofpath.read_text(encoding="utf-8"))
        og = od.get("official") or {}
        official_doc = od
        official = OfficialEmploymentMetrics(
            employment_satisfaction=og.get("employment_satisfaction"),
            occupation_directions=[
                OccupationDirection(**d) for d in og.get("occupation_directions", [])
            ],
            expected_directions=[
                OccupationDirection(**d) for d in og.get("expected_directions", [])
            ],
            entrepreneurship_industries=og.get("entrepreneurship_industries", []),
            postgraduate_majors=[
                PostgraduateMajor(**m) for m in og.get("postgraduate_majors", [])
            ],
            direction_scope=og.get("direction_scope", ""),
            school_count=og.get("school_count", 0),
            rating=og.get("rating"),
            source=od.get("source", ""),
            provenance=DataProvenance(**(od.get("provenance") or {})) or None,
        )

    if data is None and official_doc is None:
        raise HTTPException(status_code=404, detail="employment data not found")

    # 仅官方数据时：估算指标区全部留空（不编造），顶层 provenance 亦为空；
    # 官方证据保留在 official.provenance，与估算区严格分离，避免误读。
    if data is None:
        assert official_doc is not None  # 上方已排除 data 与 official_doc 同时为 None
        return MajorEmploymentResponse(
            major_name=official_doc.get("major_name", ""),
            year=official_doc.get("year", year),
            source=official_doc.get("source", ""),
            metrics=MajorEmploymentMetrics(),
            provenance=None,
            official=official,
        )

    metrics = MajorEmploymentMetrics(**(data.get("metrics") or {}))
    return MajorEmploymentResponse(
        major_name=data.get("major_name", ""),
        year=data.get("year", year),
        source=data.get("source", ""),
        metrics=metrics,
        top_industries=data.get("top_industries", []),
        top_employers=data.get("top_employers", []),
        top_cities=data.get("top_cities", []),
        career_paths=data.get("career_paths", []),
        provenance=DataProvenance(**(data.get("provenance") or {})) or None,
        official=official,
    )


@router.get("/data-query/schools", response_model=SchoolsResponse)
def list_schools(keyword: str | None = None) -> SchoolsResponse:
    needle = (keyword or "").strip()
    schools = [
        school
        for school in _SCHOOLS
        if not needle
        or needle in school.name
        or needle in school.province
        or needle in school.id
    ]
    return SchoolsResponse(schools=schools, total=len(schools))


@router.post("/review/start", response_model=ReviewStatusResponse)
def start_review(
    payload: ReviewStartInput, request: Request, sid: str = Depends(_get_session_id)
) -> ReviewStatusResponse:
    review = ReviewStatusResponse(
        id=f"rvw_{secrets.token_hex(4)}",
        planId=payload.planId,
        status="in_progress",
        reviewerId=payload.reviewerId,
        comment=None,
        updatedAt=_now_iso(),
    )
    _review_store(request, sid)[review.id] = review
    return review


@router.get("/review/{review_id}/status", response_model=ReviewStatusResponse)
def get_review_status(
    review_id: str, request: Request, sid: str = Depends(_get_session_id)
) -> ReviewStatusResponse:
    review = _review_store(request, sid).get(review_id)
    if review is None:
        raise HTTPException(status_code=404, detail="review not found")
    return review


@router.post("/review/action", response_model=ReviewStatusResponse)
def apply_review_action(
    payload: ReviewActionInput, request: Request, sid: str = Depends(_get_session_id)
) -> ReviewStatusResponse:
    review = _review_store(request, sid).get(payload.reviewId)
    if review is None:
        raise HTTPException(status_code=404, detail="review not found")
    next_status: ReviewStatus = cast(
        ReviewStatus,
        {
            "approve": "approved",
            "reject": "rejected",
            "request_changes": "changes_requested",
        }[payload.action],
    )
    updated = review.model_copy(
        update={
            "status": next_status,
            "comment": payload.comment,
            "updatedAt": _now_iso(),
        }
    )
    _review_store(request, sid)[updated.id] = updated
    return updated


@router.post("/poster/generate", response_model=PosterGenerateResponse)
def generate_poster(
    payload: PosterGenerateInput, request: Request, sid: str = Depends(_get_session_id)
) -> PosterGenerateResponse:
    poster_dir = Path(__file__).resolve().parent.parent / "static" / "posters"
    poster_dir.mkdir(parents=True, exist_ok=True)
    import re as _re

    safe_plan_id = _re.sub(r"[^A-Za-z0-9_-]", "_", payload.planId)[:64]
    filename = f"{safe_plan_id}-{payload.template}-{secrets.token_hex(3)}.png"
    resolved = (poster_dir / filename).resolve()
    if not str(resolved).startswith(str(poster_dir.resolve())):
        raise HTTPException(status_code=400, detail="invalid planId")
    (poster_dir / filename).write_bytes(_ONE_PIXEL_PNG)
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)
    base = str(request.base_url).rstrip("/")
    url = f"{base}/static/posters/{filename}"
    job_id = f"poster_{secrets.token_hex(4)}"
    status_payload = PosterStatusResponse(
        jobId=job_id,
        status="completed",
        progress=100,
        posterUrl=url,
        qrCode=url,
        expiresAt=expires_at.isoformat(),
        updatedAt=_now_iso(),
    )
    _poster_store(request, sid)[job_id] = status_payload
    return PosterGenerateResponse(
        jobId=job_id,
        status=status_payload.status,
        progress=status_payload.progress,
        posterUrl=url,
        qrCode=url,
        expiresAt=expires_at.isoformat(),
    )


@router.get("/poster/{job_id}/status", response_model=PosterStatusResponse)
def get_poster_status(
    job_id: str, request: Request, sid: str = Depends(_get_session_id)
) -> PosterStatusResponse:
    poster = _poster_store(request, sid).get(job_id)
    if poster is None:
        raise HTTPException(status_code=404, detail="poster job not found")
    return poster


@router.get("/admin/posters", response_model=AdminPostersResponse)
def list_admin_posters(
    request: Request,
    limit: int = 20,
    offset: int = 0,
    status: str | None = None,
    template: str | None = None,
    _: AdminUser = Depends(require_role("admin")),
) -> AdminPostersResponse:
    posters = [
        item
        for store in _session_store(request, "react_sprint4_posters").values()
        for item in store.values()
    ]
    if status:
        posters = [poster for poster in posters if poster.status == status]
    items = posters[offset : offset + limit]
    return AdminPostersResponse(
        total=len(posters), limit=limit, offset=offset, items=items
    )


@router.get("/llm/config", response_model=LLMConfigResponse)
def get_llm_config() -> LLMConfigResponse:
    order: list[ProviderId] = ["claude", "gpt", "gemini", "deepseek"]
    return LLMConfigResponse(
        currentProvider="claude",
        fallbackOrder=order,
        availableProviders=order,
    )


@router.post("/llm/{provider}/enhance", response_model=AuditEnhancementResponse)
def enhance_audit(
    provider: ProviderId, payload: AuditEnhanceInput
) -> AuditEnhancementResponse:
    return AuditEnhancementResponse(
        summary=f"{provider} enhancement for {payload.planId}",
        provider=provider,
        recommendations=[
            Recommendation(
                title="Review plan assumptions",
                detail="Verify province, score type, rank, and batch before final submission.",
                priority="medium",
            )
        ],
    )


@router.get("/llm/enhance/{plan_id}/status", response_model=LLMEnhanceStatusResponse)
def get_llm_enhance_status(plan_id: str) -> LLMEnhanceStatusResponse:
    return LLMEnhanceStatusResponse(
        planId=plan_id,
        status="completed",
        progress=100,
        currentStep="增强建议已生成",
        updatedAt=_now_iso(),
    )


@router.post("/assessment", response_model=AssessmentResponse)
def create_assessment(payload: AssessmentInput) -> AssessmentResponse:
    plan = _sample_plan(f"assessment_{secrets.token_hex(4)}")
    return AssessmentResponse(
        assessmentId=f"assessment_{secrets.token_hex(4)}",
        estimatedRank=payload.rank,
        recommendedPlans=[plan],
    )


@router.post("/audit/submit", response_model=AuditResponse)
def submit_audit(
    payload: AuditSubmitInput, request: Request, sid: str = Depends(_get_session_id)
) -> AuditResponse:
    audit = AuditResponse(
        auditId=f"audit_{secrets.token_hex(4)}",
        status="completed",
        risks=[
            AuditRisk(
                index=1,
                level="中",
                title="冲稳保结构需复核",
                description="请确认冲刺、稳妥、保底三档数量和风险承受能力匹配。",
            )
        ],
        score=82,
    )
    _audit_store(request, sid)[audit.auditId] = audit
    return audit


@router.get("/audit/{audit_id}/status", response_model=AuditStatusResponse)
def get_audit_status(
    audit_id: str, request: Request, sid: str = Depends(_get_session_id)
) -> AuditStatusResponse:
    audit = _audit_store(request, sid).get(audit_id)
    if audit is None:
        raise HTTPException(status_code=404, detail="audit not found")
    return AuditStatusResponse(auditId=audit.auditId, status=audit.status, progress=100)


@router.get("/admin/share-links", response_model=AdminShareLinksResponse)
def list_admin_share_links(
    request: Request,
    limit: int = 20,
    offset: int = 0,
    status: str | None = None,
    result_type: str | None = None,
    current_user: AdminUser = Depends(require_role("admin")),
    settings: Settings = Depends(get_settings_dep),
) -> AdminShareLinksResponse:
    svc = ShortLinkService(db_path=settings.share_db_path)
    links = svc.list_by_owner(current_user.username, limit=max(limit + offset, 1))
    if result_type:
        links = [link for link in links if _share_result_type(link.note) == result_type]
    if status:
        if status == "revoked":
            links = [link for link in links if link.revoked]
        elif status == "expired":
            links = [link for link in links if link.is_expired()]
        elif status == "active":
            links = [link for link in links if link.is_active()]
    items = [_share_item(link, request) for link in links[offset : offset + limit]]
    return AdminShareLinksResponse(
        total=len(links), limit=limit, offset=offset, items=items
    )


@router.get("/admin/share-links/{code}", response_model=AdminShareLinkDetailResponse)
def get_admin_share_link(
    code: str,
    request: Request,
    current_user: AdminUser = Depends(require_role("admin")),
    settings: Settings = Depends(get_settings_dep),
) -> AdminShareLinkDetailResponse:
    svc = ShortLinkService(db_path=settings.share_db_path)
    link = svc.get(code)
    if link is None or link.owner_id != current_user.username:
        raise HTTPException(status_code=404, detail="share link not found")
    stats = svc.get_stats(code) or {}
    item = _share_item(link, request)
    return AdminShareLinkDetailResponse(
        link=item,
        stats=_share_stats(stats),
        trend=_share_trend(stats),
        auditLogs=[
            AdminShareLinkAuditLog(
                id=f"share-{link.code}",
                action="created",
                actor=link.owner_id,
                createdAt=item.created_at,
                note=link.note,
            )
        ],
    )


@router.get("/portal/{token}/cwb", response_model=PortalCWBResponse)
def get_portal_cwb_json(
    token: str, settings: Settings = Depends(get_settings_dep)
) -> PortalCWBResponse:
    from admin.routes.web_public import _build_portal_context, _resolve_order_from_token

    order = _resolve_order_from_token(token, settings)
    context = _build_portal_context(order, settings)
    intake = context.get("intake_summary") or {}
    subjects = "".join(intake.get("candidate_subjects") or [])
    score_type: ScoreType = "history" if "历史" in subjects else "physics"
    score = int(intake.get("candidate_score") or order.candidate_score or 0)
    rank = int(intake.get("candidate_rank") or order.candidate_rank or 1)
    return PortalCWBResponse(
        token=token,
        province=str(
            intake.get("candidate_province")
            or order.candidate_province
            or _FALLBACK_PROVINCE
        ),
        year=2026,
        scoreType=score_type,
        score=score,
        rank=rank,
        equivalentScore=max(150, round(680 - rank / 350, 1)),
    )


@router.get("/portal/{token}/full-plan", response_model=PortalFullPlanResponse)
def get_portal_full_plan_json(
    token: str, settings: Settings = Depends(get_settings_dep)
) -> PortalFullPlanResponse:
    from admin.routes.web_public import _resolve_order_from_token

    order = _resolve_order_from_token(token, settings)
    province = order.candidate_province or _FALLBACK_PROVINCE
    return PortalFullPlanResponse(
        token=token,
        plan=PortalPlanPayload(
            id=f"plan-{order.id}",
            title=f"{province} 志愿方案",
            schools=[
                PortalSchool(
                    id="rush-1",
                    name="中山大学",
                    majors=["计算机类", "软件工程"],
                    admissionProbability="冲",
                ),
                PortalSchool(
                    id="stable-1",
                    name="湖南大学",
                    majors=["自动化", "信息安全"],
                    admissionProbability="稳",
                ),
                PortalSchool(
                    id="safe-1",
                    name="长沙理工大学",
                    majors=["电气工程", "交通运输"],
                    admissionProbability="保",
                ),
            ],
        ),
        createdAt=_now_iso(),
    )


@router.get("/share-link/{code}/stats", response_model=ShareLinkStatsResponse)
def get_share_link_stats(code: str, request: Request) -> ShareLinkStatsResponse:
    settings = getattr(request.app.state, "settings", None)
    if settings is None:
        raise HTTPException(status_code=500, detail="settings unavailable")
    stats = ShortLinkService(db_path=settings.share_db_path).get_stats(code)
    if stats is None:
        raise HTTPException(status_code=404, detail="share link not found")
    return ShareLinkStatsResponse(
        views=int(stats.get("access_count") or 0),
        uniqueVisitors=int(stats.get("unique_visitors") or 0),
        lastAccessedAt=stats.get("last_access_at_iso"),
    )
