from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(default="student", pattern="^student$")
    course: str | None = Field(default=None, max_length=120)
    year_level: str | None = Field(default=None, max_length=40)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    role: str
    course: str | None = None
    year_level: str | None = None
    is_active: bool = True
    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class ProfileUpdateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    course: str | None = Field(default=None, max_length=120)
    year_level: str | None = Field(default=None, max_length=40)


class ResetRequest(BaseModel):
    email: EmailStr


class PasswordResetRequest(BaseModel):
    token: str = Field(min_length=20)
    password: str = Field(min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class UploadedFileResponse(BaseModel):
    id: int
    title: str
    original_name: str
    mime_type: str
    size_bytes: int
    created_at: datetime
    group_id: int | None = None
    model_config = {"from_attributes": True}


class RenameFileRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)


class MessageResponse(BaseModel):
    message: str


class CourseWriteRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    code: str = Field(min_length=2, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    description: str = Field(default="", max_length=4000)
    is_active: bool = True


class CourseResponse(BaseModel):
    id: int
    name: str
    code: str
    description: str
    is_active: bool
    enrolled: bool = False
    has_syllabus: bool = False


class SyllabusResponse(BaseModel):
    course_id: int
    original_name: str
    mime_type: str
    size_bytes: int
    extracted_text: str
    created_at: datetime


class LearningGroupWriteRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class LearningGroupResponse(BaseModel):
    id: int
    name: str
    created_at: datetime

    model_config = {"from_attributes": True}


class MoveFileGroupRequest(BaseModel):
    group_id: int | None = None


class QuizCreateRequest(BaseModel):
    file_id: int
    topic: str = Field(min_length=1, max_length=160)
    difficulty: str = Field(pattern="^(easy|medium|hard)$")
    question_count: int = Field(ge=1, le=20)


class GeneratedQuizOption(BaseModel):
    id: str = Field(min_length=1, max_length=20)
    text: str = Field(min_length=1, max_length=500)


class GeneratedQuizQuestion(BaseModel):
    prompt: str = Field(min_length=1, max_length=2000)
    options: list[GeneratedQuizOption] = Field(min_length=2, max_length=6)
    correct_option_id: str = Field(min_length=1, max_length=20)
    explanation: str = Field(min_length=1, max_length=2000)


class GeneratedQuiz(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    questions: list[GeneratedQuizQuestion] = Field(min_length=1, max_length=20)


class QuizQuestionOptionResponse(BaseModel):
    id: str
    text: str


class QuizQuestionResponse(BaseModel):
    id: int
    prompt: str
    options: list[QuizQuestionOptionResponse]


class QuizResponse(BaseModel):
    id: int
    title: str
    topic: str
    difficulty: str
    questions: list[QuizQuestionResponse]


class QuizSubmitRequest(BaseModel):
    answers: dict[str, str] = Field(min_length=1, max_length=20)


class QuizQuestionResult(BaseModel):
    question_id: int
    prompt: str
    selected_option_id: str
    correct_option_id: str
    correct_answer: str
    explanation: str
    is_correct: bool


class QuizSubmitResponse(BaseModel):
    id: int
    score: float
    correct_count: int
    total: int
    results: list[QuizQuestionResult]


class QuizAttemptSummary(BaseModel):
    id: int
    title: str
    topic: str
    difficulty: str
    score: float | None
    correct_count: int | None
    total: int
    submitted: bool
    created_at: datetime


class ExplainMistakeResponse(BaseModel):
    explanation: str


class FlashcardCreateRequest(BaseModel):
    file_id: int
    topic: str | None = Field(default=None, min_length=1, max_length=160)
    card_count: int = Field(ge=1, le=50)


class GeneratedFlashcard(BaseModel):
    front: str = Field(min_length=1, max_length=1000)
    back: str = Field(min_length=1, max_length=2000)


class GeneratedFlashcardDeck(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    cards: list[GeneratedFlashcard] = Field(min_length=1, max_length=50)


class FlashcardResponse(BaseModel):
    id: int
    front: str
    back: str


class FlashcardDeckResponse(BaseModel):
    id: int
    title: str
    source_file_id: int
    cards: list[FlashcardResponse]


class ChatConversationCreateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)


class ChatConversationRenameRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)


class ChatConversationResponse(BaseModel):
    id: int
    title: str
    updated_at: datetime


class ChatMessageCreateRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class ChatSourceCitation(BaseModel):
    source_type: Literal["file", "syllabus"]
    source_id: str
    title: str
    page_number: int = Field(ge=1)


class ChatMessageResponse(BaseModel):
    id: int
    role: Literal["user", "assistant"]
    content: str
    sources: list[ChatSourceCitation]
    created_at: datetime


class ChatTurnResponse(BaseModel):
    user_message: ChatMessageResponse
    assistant_message: ChatMessageResponse


class ChatMessageGenerationResponse(BaseModel):
    response: str = Field(min_length=1, max_length=8000)
    citations: list[ChatSourceCitation] = Field(max_length=12)


class TopicAnalysis(BaseModel):
    topic: str
    attempts: int
    question_count: int
    correct_count: int
    accuracy: float
    classification: Literal["strength", "developing", "weak"]


class PersonalAnalysisResponse(BaseModel):
    total_attempts: int
    overall_accuracy: float | None
    topics: list[TopicAnalysis]


class PersonalRecommendation(BaseModel):
    topic: str
    title: str
    url: str
    provider: str


class RoadmapItem(BaseModel):
    id: str
    topic: str
    priority: Literal["high", "medium"]
    accuracy: float
    suggestion: str
    source_attempt_ids: list[int]


class TimetableEntryWriteRequest(BaseModel):
    day_of_week: int = Field(ge=0, le=6)
    start_time: str = Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    duration_minutes: int = Field(ge=15, le=360)
    topic: str = Field(min_length=1, max_length=160)


class TimetableEntryResponse(BaseModel):
    id: int
    day_of_week: int
    start_time: str
    duration_minutes: int
    topic: str


class PersonalExamWriteRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    exam_date: date


class PersonalExamResponse(BaseModel):
    id: int
    title: str
    exam_date: date


class RevisionReminderResponse(BaseModel):
    id: int
    attempt_id: int
    topic: str
    interval_days: int
    due_at: datetime
    completed_at: datetime | None
    is_due: bool


class QuizProgressScore(BaseModel):
    attempt_id: int
    topic: str
    score: float
    submitted_at: datetime


class DailyActivity(BaseModel):
    date: date
    count: int


class ProgressBadge(BaseModel):
    id: str
    title: str
    description: str


class ProgressResponse(BaseModel):
    total_attempts: int
    overall_accuracy: float | None
    current_streak: int
    quiz_scores: list[QuizProgressScore]
    daily_activity: list[DailyActivity]
    badges: list[ProgressBadge]


class ProgressActivityResponse(BaseModel):
    id: int
    event_type: str
    detail: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AdminAnalyticsResponse(BaseModel):
    total_students: int
    active_students: int
    total_courses: int
    enrollments: int
    total_files: int
    submitted_quizzes: int
    average_score: float | None
