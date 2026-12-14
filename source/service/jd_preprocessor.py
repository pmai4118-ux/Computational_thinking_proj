"""Non-destructive LinkedIn JD preprocessor preserving exact `raw_text` character offsets."""

from __future__ import annotations

from dataclasses import dataclass
import re

from source.Model.job_posting import JDDetectedMetadata, JDSectionKind, JDSectionSpan

_ZERO_WIDTH_CHARS: frozenset[str] = frozenset({"\u200b", "\u200c", "\u200d", "\ufeff"})
_UNICODE_SPACE_CHARS: frozenset[str] = frozenset(
    {
        "\u00a0",
        "\u1680",
        "\u2000",
        "\u2001",
        "\u2002",
        "\u2003",
        "\u2004",
        "\u2005",
        "\u2006",
        "\u2007",
        "\u2008",
        "\u2009",
        "\u200a",
        "\u202f",
        "\u205f",
        "\u3000",
    }
)
_TRIM_CHARS: frozenset[str] = _ZERO_WIDTH_CHARS | _UNICODE_SPACE_CHARS | frozenset({" ", "\t", "\r", "\n"})

_LEADING_BULLET_RE = re.compile(
    r"^\s*(?:[•▪◦‣➤➢✓✔☑❖✦►\-*–—+]+|\(?[0-9]{1,2}[.)]|[IVX]{1,4}[.)])\s*"
)
_HEADING_ROMAN_RE = re.compile(r"^\s*(?:[#*_]+\s*)?(?:[IVX]{1,4}[.)]\s+)", re.I)
_HEADING_DECORATION_RE = re.compile(
    r"^\s*(?:[IVX]{1,4}[.)]\s+)|^[\s#*_\-–—•▪◦0-9.()]+|[\s:*_\-–—]+$",
    re.I,
)
_NUMBERED_OR_HASH_HEADING_START_RE = re.compile(
    r"^\s*(?:#{1,4}\s+|\(?[0-9]{1,2}[.)]\s+|[IVX]{1,4}[.)]\s+)",
    re.I,
)

# LinkedIn chrome & HR footer noise (matched on cleaned single lines).
_LINKEDIN_CHROME_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^(?:easy\s+apply|ứng\s+tuyển\s+nhanh|apply\s+now|ứng\s+tuyển\s+ngay|save|lưu|share|chia\s+sẻ)$", re.I),
    re.compile(r"^(?:promoted|được\s+tài\s+trợ|reposted|đăng\s+lại|actively\s+recruiting|đang\s+tuyển\s+dụng(?:\s+tích\s+cực)?)$", re.I),
    re.compile(r"^(?:show\s+more|show\s+less|xem\s+thêm|thu\s+gọn|see\s+how\s+you\s+compare|matches\s+your\s+job\s+preferences.*)$", re.I),
    re.compile(r"(?:over\s+\d+\s+applicants|\b\d+\s+applicants\b|hơn\s+\d+\s+ứng\s+viên|\b\d+\s+(?:người\s+đã\s+)?ứng\s+tuyển)", re.I),
    re.compile(r"^(?:posted\s+|đăng\s+)?\d+\s+(?:minutes?|hours?|days?|weeks?|months?|phút|giờ|ngày|tuần|tháng)\s+(?:ago|trước)\b.*$", re.I),
    re.compile(r"^(?:full[- ]time|part[- ]time|on[- ]site|hybrid|remote|toàn\s+thời\s+gian|bán\s+thời\s+gian)(?:\s*[·•|-]\s*(?:associate|entry\s+level|internship|mid[- ]senior\s+level|intern|fresher|on[- ]site|hybrid|remote))*$", re.I),
    re.compile(r"^(?:equal\s+opportunity\s+employer|we\s+are\s+an\s+equal\s+opportunity|cách\s+thức\s+ứng\s+tuyển|gửi\s+cv\s+về|how\s+to\s+apply\b).*$", re.I),
)

# Standalone benefit/perk lines when HR perks appear without an explicit heading.
_STANDALONE_BENEFITS_RE = re.compile(
    r"\b(?:bhxh|bhyt|bhtn|bảo\s+hiểm\s+xã\s+hội|lương\s+tháng\s+13|13th[- ]month\s+salary|"
    r"khám\s+sức\s+khỏe\s+định\s+kỳ|du\s+lịch\s+hàng\s+năm|team\s+building|happy\s+hour|"
    r"trà\s+chiều|pantry\s+miễn\s+phí|annual\s+leave|paid\s+time\s+off)\b",
    re.I,
)

# Section heading classifiers (applied only to short non-bullet or heading-like lines).
_SECTION_HEADING_RULES: tuple[tuple[JDSectionKind, re.Pattern[str]], ...] = (
    (
        JDSectionKind.BOILERPLATE_OR_BENEFITS,
        re.compile(
            r"^(?:benefits?(?:\s*&\s*perks?)?|perks?|what\s+we\s+offer|compensation(?:\s*&\s*benefits?)?|"
            r"why\s+join\s+us|why\s+work\s+with\s+us|quyền\s+lợi(?:\s+ứng\s+viên|\s+được\s+hưởng)?|"
            r"phúc\s+lợi|chế\s+độ(?:\s+đãi\s+ngộ|\s+phúc\s+lợi)?|đãi\s+ngộ|lương\s+thưởng(?:\s+và\s+phúc\s+lợi)?|"
            r"tại\s+sao\s+(?:bạn\s+nên\s+)?chọn\s+chúng\s+tôi)$",
            re.I,
        ),
    ),
    (
        JDSectionKind.NICE_TO_HAVE,
        re.compile(
            r"^(?:nice[- ]to[- ]have(?:s)?|preferred(?:\s+qualifications?|\s+skills?|\s+requirements?)?|"
            r"bonus(?:\s+points?|\s+skills?)?|good\s+to\s+have|plus(?:es)?|desirable(?:\s+skills?)?|"
            r"điểm\s+cộng|ưu\s+tiên(?:\s+ứng\s+viên)?|lợi\s+thế|kỹ\s+năng\s+ưu\s+tiên|yêu\s+cầu\s+ưu\s+tiên)$",
            re.I,
        ),
    ),
    (
        JDSectionKind.MUST_HAVE,
        re.compile(
            r"^(?:requirements?|job\s+requirements?|qualifications?|minimum\s+qualifications?|"
            r"basic\s+qualifications?|must[- ]have(?:s)?|what\s+we(?:'re|\s+are)\s+looking\s+for|"
            r"what\s+you(?:'ll)?\s+need|what\s+you\s+bring|skills?(?:\s*&\s*experience)?|"
            r"technical\s+skills?|required\s+skills?|who\s+you\s+are|"
            r"yêu\s+cầu(?:\s+ứng\s+viên|\s+công\s+việc|\s+bắt\s+buộc|\s+chuyên\s+môn|\s+kỹ\s+thuật)?|"
            r"kỹ\s+năng\s+(?:yêu\s+cầu|cần\s+có|bắt\s+buộc)|tiêu\s+chuẩn\s+ứng\s+viên)$",
            re.I,
        ),
    ),
    (
        JDSectionKind.RESPONSIBILITIES,
        re.compile(
            r"^(?:responsibilities|key\s+responsibilities|main\s+responsibilities|what\s+you(?:'ll|\s+will)\s+do|"
            r"your\s+role|your\s+responsibilities|the\s+role|day[- ]to[- ]day|job\s+description|scope\s+of\s+work|"
            r"mô\s+tả\s+công\s+việc|trách\s+nhiệm(?:\s+chính|\s+công\s+việc)?|nhiệm\s+vụ(?:\s+chính)?|"
            r"công\s+việc\s+(?:hàng\s+ngày|chính)|bạn\s+sẽ\s+làm\s+gì)$",
            re.I,
        ),
    ),
    (
        JDSectionKind.ABOUT_COMPANY,
        re.compile(
            r"^(?:about\s+us|about\s+the\s+company|who\s+we\s+are|company\s+overview|our\s+company|"
            r"about\s+[a-z0-9_.\- ]{2,30}|về\s+chúng\s+tôi|về\s+công\s+ty|giới\s+thiệu(?:\s+công\s+ty|\s+chung)?)$",
            re.I,
        ),
    ),
)

# Composite heading classifiers for short non-bullet section headings (<= 80 chars) ending with ':'
# or explicitly numbered/Roman-numeral section headers, e.g. "3. Điểm cộng & Công cụ hạ tầng (Nice to have):".
_COMPOSITE_HEADING_RULES: tuple[tuple[JDSectionKind, re.Pattern[str]], ...] = (
    (
        JDSectionKind.BOILERPLATE_OR_BENEFITS,
        re.compile(
            r"(?:^(?:benefits?|perks?|what\s+we\s+offer|compensation|why\s+(?:join|work\s+with)\s+us|"
            r"quyền\s+lợi|phúc\s+lợi|chế\s+độ(?:\s+đãi\s+ngộ|\s+phúc\s+lợi)?|đãi\s+ngộ|lương\s+thưởng)\b|"
            r"\b(?:benefits?\s*(?:&|and|/)\s*perks?|quyền\s+lợi\s*(?:&|và|/)\s*(?:phúc\s+lợi|đãi\s+ngộ))\b)",
            re.I,
        ),
    ),
    (
        JDSectionKind.NICE_TO_HAVE,
        re.compile(
            r"(?:^(?:điểm\s+cộng|nice[- ]to[- ]have(?:s)?|preferred(?:\s+qualifications?|\s+skills?|\s+requirements?)?|"
            r"bonus(?:\s+points?|\s+skills?)?|good\s+to\s+have|plus(?:es)?|desirable(?:\s+skills?)?|"
            r"optional(?:\s+skills?|\s+requirements?)?|ưu\s+tiên(?:\s+ứng\s+viên)?|lợi\s+thế|"
            r"kỹ\s+năng\s+ưu\s+tiên|yêu\s+cầu\s+ưu\s+tiên)\b|"
            r"\(\s*(?:nice[- ]to[- ]have|optional|bonus|preferred|good\s+to\s+have|điểm\s+cộng|ưu\s+tiên|không\s+bắt\s+buộc)\s*\)|"
            r"(?:/|&|\bvà\b|\band\b)\s*(?:điểm\s+cộng|nice[- ]to[- ]have(?:s)?|bonus(?:\s+skills?)?|kỹ\s+năng\s+ưu\s+tiên)\b)",
            re.I,
        ),
    ),
    (
        JDSectionKind.MUST_HAVE,
        re.compile(
            r"^(?:yêu\s+cầu(?:\s+ứng\s+viên|\s+công\s+việc|\s+bắt\s+buộc|\s+chuyên\s+môn|\s+kỹ\s+thuật|\s+cốt\s+lõi|\s+chung)?|"
            r"kỹ\s+năng\s+(?:yêu\s+cầu|cần\s+có|bắt\s+buộc|chuyên\s+môn|chính)|tiêu\s+chuẩn\s+ứng\s+viên|"
            r"(?:core|technical|key|job|minimum|basic|mandatory|essential)\s+(?:requirements?|qualifications?|skills?)|"
            r"requirements?\s*(?:&|and|/)\s*(?:qualifications?|skills?|experience)|"
            r"qualifications?\s*(?:&|and|/)\s*(?:skills?|requirements?)|"
            r"must[- ]have(?:s|\s+skills?|\s+requirements?)?)\b",
            re.I,
        ),
    ),
    (
        JDSectionKind.RESPONSIBILITIES,
        re.compile(
            r"^(?:mô\s+tả\s+công\s+việc|trách\s+nhiệm(?:\s+chính|\s+công\s+việc)?|nhiệm\s+vụ(?:\s+chính)?|"
            r"công\s+việc\s+(?:hàng\s+ngày|chính)|(?:key|main|core|day[- ]to[- ]day)\s+responsibilities|"
            r"responsibilities\s*(?:&|and|/)|what\s+you(?:'ll|\s+will)\s+do|scope\s+of\s+work)\b",
            re.I,
        ),
    ),
    (
        JDSectionKind.ABOUT_COMPANY,
        re.compile(
            r"^(?:về\s+chúng\s+tôi|về\s+công\s+ty|giới\s+thiệu(?:\s+công\s+ty|\s+chung)?|"
            r"about\s+(?:us|the\s+company|the\s+team)|company\s+overview)\b",
            re.I,
        ),
    ),
)

# Inline bonus markers at the start of a bullet/sentence.
_INLINE_NICE_TO_HAVE_START_RE = re.compile(
    r"^(?:điểm\s+cộng|ưu\s+tiên(?:\s+ứng\s+viên)?(?:\s+biết|\s+có|\s+nắm)?|"
    r"lợi\s+thế\s+(?:nếu|khi|cho)|nice[- ]to[- ]have|bonus(?:\s+points?)?|"
    r"plus\s*[:\-–]|preferred\s*[:\-–]|good\s+to\s+have\s*[:\-–])",
    re.I,
)

# Inline bonus markers at the tail of a single-clause bullet (e.g. "Familiarity with Docker is a plus").
_INLINE_NICE_TO_HAVE_TAIL_RE = re.compile(
    r"(?:\b(?:is|are)\s+(?:a\s+)?(?:big\s+|strong\s+)?(?:plus|bonus|advantage|nice[- ]to[- ]have)\b|"
    r"\blà\s+(?:một\s+)?(?:điểm\s+cộng|lợi\s+thế)(?:\s+lớn)?\b|"
    r"^\s*familiarity\s+with\b)",
    re.I,
)

# Mid-line parenthetical or semicolon bonus clause, e.g. "(Điểm cộng: Docker, Kafka)" or "; Bonus: Redis".
_MIDLINE_NICE_TO_HAVE_SPLIT_RE = re.compile(
    r"(?:[\(;]\s*)(?=(?:điểm\s+cộng|ưu\s+tiên|lợi\s+thế|nice[- ]to[- ]have|bonus|plus\s*:))",
    re.I,
)

_ROLE_TITLE_HINT_RE = re.compile(
    r"\b(?:backend|back[- ]end|software|developer|engineer|intern|internship|fresher|junior|senior|"
    r"python|java|golang|node\.?js|fullstack|full[- ]stack|lập\s+trình\s+viên|kỹ\s+sư|thực\s+tập(?:\s+sinh)?|"
    r"chuyên\s+viên|phát\s+triển|hệ\s+thống|cntt|công\s+nghệ\s+thông\s+tin|architect|devops|data|cloud|api|web|dev|programmer)\b",
    re.I,
)

_EXPLICIT_TITLE_RE = re.compile(
    r"^(?:vị\s*trí(?:\s+tuyển\s+dụng)?|tuyển\s*dụng(?:\s+vị\s+trí)?|chức\s*danh|job\s*title|position|role)\s*[:\-–]\s*(.+)$",
    re.I,
)

_EXPLICIT_COMPANY_RE = re.compile(
    r"^(?:company|employer|công\s+ty|đơn\s+vị\s+tuyển\s+dụng)\s*[:\-–]\s*(.+)$",
    re.I,
)

_SENIORITY_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "intern_fresher",
        re.compile(
            r"\b(?:intern\s*(?:/|&|-|or|hoặc|và)\s*fresher|fresher\s*(?:/|&|-|or|hoặc|và)\s*intern|"
            r"thực\s+tập\s+sinh\s*(?:/|-|hoặc|và)\s*fresher|0\s*[-–~]\s*1\s*(?:năm|years?)(?:\s+kinh\s+nghiệm|\s+experience)?)\b",
            re.I,
        ),
    ),
    (
        "intern",
        re.compile(
            r"\b(?:internship|intern\b|thực\s+tập\s+sinh|sinh\s+viên\s+thực\s+tập)",
            re.I,
        ),
    ),
    (
        "fresher",
        re.compile(
            r"\b(?:fresher|entry[- ]level|new\s+grad(?:uate)?|sinh\s+viên\s+(?:năm\s+cuối|mới\s+tốt\s+nghiệp)|"
            r"mới\s+ra\s+trường|dưới\s+1\s+năm\s+kinh\s+nghiệm)",
            re.I,
        ),
    ),
    (
        "junior",
        re.compile(
            r"\b(?:junior|1\s*[-–~]\s*2\s*(?:năm|years?)|1\+\s*(?:năm|years?))\b",
            re.I,
        ),
    ),
    (
        "mid_senior",
        re.compile(
            r"\b(?:senior|mid[- ]senior|tech\s+lead|[3-9]\+?\s*(?:năm|years?)\s+(?:kinh\s+nghiệm|experience))\b",
            re.I,
        ),
    ),
)

_VIETNAMESE_DIACRITIC_RE = re.compile(
    r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]",
    re.I,
)
_ENGLISH_PROSE_RE = re.compile(
    r"\b(?:requirements?|responsibilities|experience|knowledge|strong|familiarity|building|develop|design|working\s+with)\b",
    re.I,
)
_PYTHON_STACK_RE = re.compile(
    r"(?<![A-Za-z0-9_#+])(?:python|fastapi|django|flask|sqlalchemy|pydantic|pytest|asyncio|celery|uvicorn)(?![A-Za-z0-9_#+])",
    re.I,
)
_JAVA_STACK_RE = re.compile(
    r"(?<![A-Za-z0-9_#+])(?:java(?!\s*script)|spring\s+boot|spring\s+mvc|spring\s+security|spring\s+data|hibernate|jpa|jdbc|maven|gradle|junit|jvm)(?![A-Za-z0-9_#+])",
    re.I,
)
_OTHER_BACKEND_STACK_RE = re.compile(
    r"(?<![A-Za-z0-9_#+])(?:golang|node\.?js|nestjs|express\.?js|c#|asp\.net|\.net\s+core|php|laravel|ruby\s+on\s+rails)(?![A-Za-z0-9_#+])",
    re.I,
)


@dataclass(frozen=True, slots=True)
class NormalizedTextIndex:
    """Normalized search text paired with exact character-offset mapping back to `raw_text`."""

    raw_text: str
    clean_text: str
    clean_to_raw: tuple[int, ...]

    def resolve_raw_span(self, clean_start: int, clean_end: int) -> tuple[int, int]:
        """Map `[clean_start, clean_end)` on `clean_text` back to exact `raw_text` slice bounds."""
        if clean_start < 0 or clean_end <= clean_start or clean_end > len(self.clean_to_raw):
            raise ValueError("Invalid clean_text span bounds.")
        raw_start = self.clean_to_raw[clean_start]
        raw_end = self.clean_to_raw[clean_end - 1] + 1
        while raw_start < raw_end and self.raw_text[raw_start] in _TRIM_CHARS:
            raw_start += 1
        while raw_end > raw_start and self.raw_text[raw_end - 1] in _TRIM_CHARS:
            raw_end -= 1
        return raw_start, raw_end


@dataclass(frozen=True, slots=True)
class PreprocessedJD:
    """Complete non-destructive preprocessing result over an immutable `raw_text`."""

    raw_text: str
    text_index: NormalizedTextIndex
    line_spans: tuple[JDSectionSpan, ...]
    metadata: JDDetectedMetadata

    def section_for_offset(self, offset: int) -> JDSectionKind:
        """Return the `JDSectionKind` covering `offset` in `raw_text`."""
        for span in self.line_spans:
            if span.start_offset <= offset < span.end_offset:
                return span.kind
        return JDSectionKind.MUST_HAVE


def build_normalized_text_index(raw_text: str) -> NormalizedTextIndex:
    """Normalize NBSP and zero-width characters while keeping exact raw index mapping."""
    clean_chars: list[str] = []
    index_map: list[int] = []
    for raw_idx, ch in enumerate(raw_text):
        if ch in _ZERO_WIDTH_CHARS:
            continue
        if ch in _UNICODE_SPACE_CHARS:
            clean_chars.append(" ")
        else:
            clean_chars.append(ch)
        index_map.append(raw_idx)
    return NormalizedTextIndex(
        raw_text=raw_text,
        clean_text="".join(clean_chars),
        clean_to_raw=tuple(index_map),
    )


def _normalize_line_for_inspection(raw_line: str) -> str:
    chars: list[str] = []
    for ch in raw_line:
        if ch in _ZERO_WIDTH_CHARS:
            continue
        if ch in _UNICODE_SPACE_CHARS:
            chars.append(" ")
        else:
            chars.append(ch)
    return re.sub(r"\s+", " ", "".join(chars)).strip()


def _strip_heading_decorations(clean_line: str) -> str:
    without_roman = _HEADING_ROMAN_RE.sub("", clean_line)
    cleaned = _HEADING_DECORATION_RE.sub("", without_roman).strip()
    cleaned = _HEADING_ROMAN_RE.sub("", cleaned).strip()
    return _HEADING_DECORATION_RE.sub("", cleaned).strip()


def detect_heading_kind(clean_line: str) -> JDSectionKind | None:
    """Resolve the section heading independently of inline preference markers."""
    clean_line = _normalize_line_for_inspection(clean_line)
    if len(clean_line) > 95:
        return None
    # Bullet items with technical content are list items, not section headings, unless short & colon-ended.
    starts_with_bullet = bool(re.match(r"^\s*[•▪◦‣➤➢✓✔☑❖✦►\-*–—+]\s+", clean_line))
    if starts_with_bullet and not clean_line.endswith(":") and len(clean_line) > 40:
        return None
    candidate = _strip_heading_decorations(clean_line)
    if not candidate or len(candidate) > 75:
        return None
    for kind, pattern in _SECTION_HEADING_RULES:
        if pattern.fullmatch(candidate):
            return kind
    # Composite heading fallback for short non-bullet section headings (<= 80 chars).
    is_colon_heading = clean_line.endswith(":") and ":" not in clean_line[:-1]
    is_numbered_heading = (
        ":" not in clean_line
        and not clean_line.endswith((".", ";"))
        and bool(_NUMBERED_OR_HASH_HEADING_START_RE.match(clean_line))
    )
    if not starts_with_bullet and len(clean_line) <= 80 and (is_colon_heading or is_numbered_heading):
        for kind, pattern in _COMPOSITE_HEADING_RULES:
            if pattern.search(candidate):
                return kind
    return None


def _is_linkedin_noise_line(clean_line: str) -> bool:
    stripped_bullet = _LEADING_BULLET_RE.sub("", clean_line).strip()
    target = stripped_bullet or clean_line
    for pattern in _LINKEDIN_CHROME_PATTERNS:
        if pattern.search(target):
            return True
    return False


def _merge_contiguous_sections(line_spans: list[JDSectionSpan]) -> tuple[JDSectionSpan, ...]:
    if not line_spans:
        return ()
    merged: list[JDSectionSpan] = [line_spans[0]]
    for span in line_spans[1:]:
        prev = merged[-1]
        if prev.kind is span.kind:
            merged[-1] = JDSectionSpan(
                kind=prev.kind,
                start_offset=prev.start_offset,
                end_offset=span.end_offset,
                heading_quote=prev.heading_quote,
            )
        else:
            merged.append(span)
    return tuple(merged)


def preprocess_linkedin_jd(raw_text: str) -> PreprocessedJD:
    """Classify LinkedIn copy-paste sections & metadata without mutating `raw_text`."""
    text_index = build_normalized_text_index(raw_text)
    line_spans: list[JDSectionSpan] = []
    ignored_noise_count = 0

    current_section: JDSectionKind | None = None
    current_heading_quote: str | None = None
    seen_any_section_heading = False
    header_non_noise_index = 0

    inferred_title: str | None = None
    inferred_company: str | None = None

    for match in re.finditer(r"[^\r\n]+", raw_text):
        l_start, l_end = match.span()
        raw_line = raw_text[l_start:l_end]
        clean_line = _normalize_line_for_inspection(raw_line)
        if not clean_line:
            continue

        # 1. Check LinkedIn chrome/UI noise first.
        if _is_linkedin_noise_line(clean_line):
            ignored_noise_count += 1
            line_spans.append(
                JDSectionSpan(
                    kind=JDSectionKind.BOILERPLATE_OR_BENEFITS,
                    start_offset=l_start,
                    end_offset=l_end,
                )
            )
            continue

        # 2. Check explicit company metadata line in header.
        if not seen_any_section_heading and inferred_company is None:
            comp_match = _EXPLICIT_COMPANY_RE.match(clean_line)
            if comp_match:
                comp_val = comp_match.group(1).strip()
                if 1 < len(comp_val) <= 120:
                    inferred_company = comp_val
                line_spans.append(
                    JDSectionSpan(
                        kind=JDSectionKind.HEADER_META,
                        start_offset=l_start,
                        end_offset=l_end,
                    )
                )
                continue

        # 3. Check section heading transitions.
        heading_kind = detect_heading_kind(clean_line)
        if heading_kind is not None:
            seen_any_section_heading = True
            current_section = heading_kind
            current_heading_quote = raw_line.strip()
            if heading_kind is JDSectionKind.BOILERPLATE_OR_BENEFITS:
                ignored_noise_count += 1
            line_spans.append(
                JDSectionSpan(
                    kind=heading_kind,
                    start_offset=l_start,
                    end_offset=l_end,
                    heading_quote=current_heading_quote,
                )
            )
            continue

        # 4. If currently inside a Benefits/Perks section, keep ignoring until next heading.
        if current_section is JDSectionKind.BOILERPLATE_OR_BENEFITS:
            ignored_noise_count += 1
            line_spans.append(
                JDSectionSpan(
                    kind=JDSectionKind.BOILERPLATE_OR_BENEFITS,
                    start_offset=l_start,
                    end_offset=l_end,
                    heading_quote=current_heading_quote,
                )
            )
            continue

        stripped_item = _LEADING_BULLET_RE.sub("", clean_line).strip()
        starts_as_bullet = bool(re.match(r"^\s*(?:[•▪◦‣➤➢✓✔☑\-*–—+]|\(?[0-9]{1,2}[.)])\s+", clean_line))

        # 5. Header metadata detection before the first section heading (non-bullet lines).
        explicit_title_m = _EXPLICIT_TITLE_RE.match(clean_line) if not starts_as_bullet else None
        if explicit_title_m is not None and inferred_title is None:
            candidate_title = explicit_title_m.group(1).strip()
            if 2 <= len(candidate_title) <= 140:
                inferred_title = candidate_title
                header_non_noise_index += 1
                line_spans.append(
                    JDSectionSpan(
                        kind=JDSectionKind.HEADER_META,
                        start_offset=l_start,
                        end_offset=l_end,
                    )
                )
                continue

        if not seen_any_section_heading and not starts_as_bullet and header_non_noise_index < 3:
            has_bullet_sep = " · " in clean_line or " • " in clean_line
            if (
                inferred_title is None
                and not has_bullet_sep
                and len(clean_line) <= 120
                and _ROLE_TITLE_HINT_RE.search(clean_line)
            ):
                inferred_title = clean_line
                header_non_noise_index += 1
                line_spans.append(
                    JDSectionSpan(
                        kind=JDSectionKind.HEADER_META,
                        start_offset=l_start,
                        end_offset=l_end,
                    )
                )
                continue
            if (
                header_non_noise_index == 0
                and inferred_title is None
                and inferred_company is None
                and 2 <= len(clean_line) <= 100
                and not clean_line.endswith((".", ";", ":"))
                and (has_bullet_sep or len(clean_line.split()) <= 10)
            ):
                # Short company-first header line before the actual role title on line 1
                first_seg = (
                    clean_line.split(" · ", 1)[0].strip()
                    if " · " in clean_line
                    else clean_line.split(" • ", 1)[0].strip()
                    if " • " in clean_line
                    else clean_line
                )
                if (
                    1 < len(first_seg) <= 80
                    and not _is_linkedin_noise_line(first_seg)
                    and not re.search(r"\b(?:full[- ]time|remote|hybrid|on[- ]site)\b", first_seg, re.I)
                ):
                    inferred_company = first_seg
                    header_non_noise_index += 1
                    line_spans.append(
                        JDSectionSpan(
                            kind=JDSectionKind.HEADER_META,
                            start_offset=l_start,
                            end_offset=l_end,
                        )
                    )
                    continue
            if (
                header_non_noise_index == 1
                and inferred_title is not None
                and inferred_company is None
                and (" · " in clean_line or " • " in clean_line)
                and len(clean_line) <= 140
            ):
                sep = " · " if " · " in clean_line else " • "
                first_seg = clean_line.split(sep, 1)[0].strip()
                if (
                    1 < len(first_seg) <= 80
                    and not _is_linkedin_noise_line(first_seg)
                    and not re.search(r"\b(?:full[- ]time|remote|hybrid|on[- ]site)\b", first_seg, re.I)
                ):
                    inferred_company = first_seg
                header_non_noise_index += 1
                line_spans.append(
                    JDSectionSpan(
                        kind=JDSectionKind.HEADER_META,
                        start_offset=l_start,
                        end_offset=l_end,
                    )
                )
                continue

        # 6. Standalone pure-perk lines when JD omitted a Benefits heading.
        if (
            _STANDALONE_BENEFITS_RE.search(stripped_item)
            and current_section not in {JDSectionKind.RESPONSIBILITIES, JDSectionKind.MUST_HAVE}
        ):
            ignored_noise_count += 1
            line_spans.append(
                JDSectionSpan(
                    kind=JDSectionKind.BOILERPLATE_OR_BENEFITS,
                    start_offset=l_start,
                    end_offset=l_end,
                )
            )
            continue

        # 7. Inline Nice-to-Have markers (whole line or mid-line clause split).
        if _INLINE_NICE_TO_HAVE_START_RE.search(stripped_item) or _INLINE_NICE_TO_HAVE_TAIL_RE.search(stripped_item):
            line_spans.append(
                JDSectionSpan(
                    kind=JDSectionKind.NICE_TO_HAVE,
                    start_offset=l_start,
                    end_offset=l_end,
                    heading_quote=current_heading_quote,
                )
            )
            continue

        mid_split = _MIDLINE_NICE_TO_HAVE_SPLIT_RE.search(raw_line)
        base_kind = current_section if current_section is not None else JDSectionKind.MUST_HAVE
        if mid_split is not None and l_start < l_start + mid_split.start() < l_end:
            split_pos = l_start + mid_split.start()
            line_spans.append(
                JDSectionSpan(
                    kind=base_kind,
                    start_offset=l_start,
                    end_offset=split_pos,
                    heading_quote=current_heading_quote,
                )
            )
            line_spans.append(
                JDSectionSpan(
                    kind=JDSectionKind.NICE_TO_HAVE,
                    start_offset=split_pos,
                    end_offset=l_end,
                    heading_quote=current_heading_quote,
                )
            )
            continue

        line_spans.append(
            JDSectionSpan(
                kind=base_kind,
                start_offset=l_start,
                end_offset=l_end,
                heading_quote=current_heading_quote,
            )
        )

    # Detect seniority on non-boilerplate spans while preserving exact raw_text quote & offsets.
    # Prefer an explicit seniority keyword in the JD title/heading before scanning body text
    # (so e.g. "Python Developer Fresher" mentioning "intern" in body still resolves to "fresher").
    detected_seniority = "unspecified"
    seniority_quote: str | None = None
    seniority_start: int | None = None
    seniority_end: int | None = None

    title_raw_span: tuple[int, int] | None = None
    if inferred_title:
        t_pos = raw_text.find(inferred_title)
        if t_pos >= 0:
            title_raw_span = (t_pos, t_pos + len(inferred_title))

    if title_raw_span is not None:
        title_slice = raw_text[title_raw_span[0] : title_raw_span[1]]
        for seniority_label, sen_pattern in _SENIORITY_RULES:
            m = sen_pattern.search(title_slice)
            if m is not None:
                detected_seniority = seniority_label
                seniority_start = title_raw_span[0] + m.start()
                seniority_end = title_raw_span[0] + m.end()
                seniority_quote = raw_text[seniority_start:seniority_end]
                break

    if detected_seniority == "unspecified":
        for seniority_label, sen_pattern in _SENIORITY_RULES:
            found_match: tuple[int, int] | None = None
            for m in sen_pattern.finditer(text_index.clean_text):
                r_start, r_end = text_index.resolve_raw_span(m.start(), m.end())
                if r_start >= r_end:
                    continue
                sec_kind = JDSectionKind.MUST_HAVE
                for sp in line_spans:
                    if sp.start_offset <= r_start < sp.end_offset:
                        sec_kind = sp.kind
                        break
                if sec_kind is JDSectionKind.BOILERPLATE_OR_BENEFITS:
                    continue
                found_match = (r_start, r_end)
                break
            if found_match is not None:
                detected_seniority = seniority_label
                seniority_start, seniority_end = found_match
                seniority_quote = raw_text[seniority_start:seniority_end]
                break

    # Detect language ("vi" | "en" | "mixed") and primary backend stack ("python" | "java" | "polyglot_backend" | "other").
    relevant_chunks = [
        raw_text[sp.start_offset : sp.end_offset]
        for sp in line_spans
        if sp.kind is not JDSectionKind.BOILERPLATE_OR_BENEFITS
    ]
    relevant_text = "\n".join(relevant_chunks) if relevant_chunks else raw_text

    has_vi = bool(_VIETNAMESE_DIACRITIC_RE.search(relevant_text))
    has_en = bool(_ENGLISH_PROSE_RE.search(relevant_text))
    if has_vi and has_en:
        detected_language = "mixed"
    elif has_vi:
        detected_language = "vi"
    else:
        detected_language = "en"

    py_score = 0.0
    java_score = 0.0
    other_score = 0.0
    section_weight = {
        JDSectionKind.HEADER_META: 2.5,
        JDSectionKind.MUST_HAVE: 2.0,
        JDSectionKind.RESPONSIBILITIES: 1.5,
        JDSectionKind.NICE_TO_HAVE: 0.6,
        JDSectionKind.ABOUT_COMPANY: 0.2,
        JDSectionKind.BOILERPLATE_OR_BENEFITS: 0.0,
    }
    for sp in line_spans:
        weight = section_weight.get(sp.kind, 1.0)
        if weight <= 0.0:
            continue
        segment = _normalize_line_for_inspection(raw_text[sp.start_offset : sp.end_offset])
        py_score += weight * len(_PYTHON_STACK_RE.findall(segment))
        java_score += weight * len(_JAVA_STACK_RE.findall(segment))
        other_score += weight * len(_OTHER_BACKEND_STACK_RE.findall(segment))

    if py_score > 0 and java_score == 0:
        primary_stack = "python"
    elif java_score > 0 and py_score == 0:
        primary_stack = "java"
    elif py_score > 0 and java_score > 0:
        if py_score >= java_score * 1.6:
            primary_stack = "python"
        elif java_score >= py_score * 1.6:
            primary_stack = "java"
        else:
            primary_stack = "polyglot_backend"
    elif other_score > 0:
        primary_stack = "other"
    else:
        primary_stack = "python"

    merged_sections = _merge_contiguous_sections(line_spans)
    metadata = JDDetectedMetadata(
        inferred_title=inferred_title,
        inferred_company=inferred_company,
        detected_seniority=detected_seniority,
        seniority_quote=seniority_quote,
        seniority_start_offset=seniority_start,
        seniority_end_offset=seniority_end,
        detected_language=detected_language,
        primary_stack=primary_stack,
        ignored_noise_line_count=ignored_noise_count,
        sections=merged_sections,
    )
    return PreprocessedJD(
        raw_text=raw_text,
        text_index=text_index,
        line_spans=tuple(line_spans),
        metadata=metadata,
    )


def has_explicit_requirement_tiers(raw_text: str) -> bool:
    """Return True only when the JD text contains explicit requirement or nice-to-have headings/markers."""
    if not raw_text or not raw_text.strip():
        return False
    preprocessed = preprocess_linkedin_jd(raw_text)
    return any(
        (
            sp.heading_quote is not None
            and sp.kind in {
                JDSectionKind.MUST_HAVE,
                JDSectionKind.RESPONSIBILITIES,
                JDSectionKind.NICE_TO_HAVE,
            }
        )
        or sp.kind is JDSectionKind.NICE_TO_HAVE
        for sp in preprocessed.line_spans
    )


__all__ = [
    "NormalizedTextIndex",
    "PreprocessedJD",
    "build_normalized_text_index",
    "has_explicit_requirement_tiers",
    "preprocess_linkedin_jd",
]
